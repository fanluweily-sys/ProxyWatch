from diagnostics import candidates, diagnose, node
import asyncio, json, sqlite3, time, secrets, re
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from engine import ROUTER, Monitor, AI_GROUPS, GROUPS, REGIONS, decide, aiohttp

def key(name): return Path('secrets',name).read_text().strip()
admin=key('admin')
if len(admin) < 8: raise ValueError("Admin password too short")
db=sqlite3.connect('data/watch.db',isolation_level=None)
db.executescript('''CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS history(t INTEGER,ms INTEGER,ok INTEGER);
CREATE TABLE IF NOT EXISTS events(t INTEGER,msg TEXT);''')
def get(k,default):
    row=db.execute('SELECT v FROM kv WHERE k=?',(k,)).fetchone()
    return json.loads(row[0]) if row else default
def put(k,v): db.execute('REPLACE INTO kv VALUES (?,?)',(k,json.dumps(v)))
settings=get('settings',dict(auto=False,enabled=list(GROUPS),interval=60,threshold=3,restore=False,qq='',orders=GROUPS.copy()))
# Migrate once without re-enabling groups the user later disabled.
for group in AI_GROUPS:
    if group not in settings['orders'] and '🤖 AI 服务' in settings['enabled']:
        settings['enabled'].append(group)
settings['orders']={g:settings['orders'].get(g,settings['orders'].get('🤖 AI 服务',default) if g in AI_GROUPS else default) for g,default in GROUPS.items()}
put('settings',settings)
state=get('state',{'times':[]})
latest=get('latest',{})
report=get('report',{})
scanning=False
lock=asyncio.Lock(); wake=asyncio.Event(); pending=[]
clock=lambda:int(time.time())
def log(msg,notify=True):
    db.execute('INSERT INTO events VALUES (?,?)',(clock(),msg))
    put('state',state)
    if notify and settings['qq']: pending.append((settings['qq'],msg))

async def notify(session,user,msg):
    try:
        async with asyncio.timeout(8), session.ws_connect('ws://127.0.0.1:3001',headers={'Authorization':'Bearer '+key('qq')}) as ws:
            echo=secrets.token_hex(6)
            await ws.send_json(dict(action='send_private_msg',params=dict(user_id=int(user),message='代理哨兵 · '+msg,auto_escape=True),echo=echo))
            while True:
                result=await ws.receive_json()
                if result.get('echo')==echo:
                    if result.get('retcode')!=0: raise ValueError()
                    break
    except Exception: log('QQ 通知发送失败，请检查 NapCat 和收件人',False)

async def run():
    async with aiohttp.ClientSession(max_field_size=65536,timeout=aiohttp.ClientTimeout(total=7),connector=aiohttp.TCPConnector(force_close=True)) as session:
        m=Monitor(session,key('mihomo'),key('proxy').splitlines())
        app.state.monitor=m
        log('巡检服务启动',False)
        while True:
            wake.clear()
            try:
                async with lock, asyncio.timeout(150):
                    checks,routes,delays,sites=await m.inspect()
                    t=clock()
                    for k,v in checks.items():
                        if latest.get('checks',{}).get(k,True)!=v: log(k+(' 已恢复' if v else ' 异常'))
                    await decide(m,settings,state,checks,routes,delays,log,t)
                    proxies=(await m.api())['proxies'] if routes else {}
                    rows=[]
                    for g in GROUPS:
                        r=proxies.get(g,{})
                        if r.get('now')!=routes.get(g,{}).get('now'): delays[g]=await m.line(g)
                        rows.append(dict(group=g,node=node(proxies,g) if r else '',now=r.get('now','未连接'),ms=delays.get(g),fails=state[g]['fails'],available=''.join(k for k,v in REGIONS.items() if v in r.get('all',[]))))
                    latest.update(t=t,checks=checks,sites=sites,rows=rows)
                    put('latest',latest); put('state',state)
                    db.execute('INSERT INTO history VALUES (?,?,?)',(t,rows[0]['ms'],int(checks['代理入口'])))
                    for table in ['events','history']: db.execute(f'DELETE FROM {table} WHERE t<?',(t-30*86400,))
                while pending: await notify(session,*pending.pop(0))
            except Exception as e: log('巡检异常 '+type(e).__name__,False)
            try: await asyncio.wait_for(wake.wait(),settings['interval'])
            except asyncio.TimeoutError: pass

@asynccontextmanager
async def lifespan(app):
    task=asyncio.create_task(run()); app.state.task=task
    yield
    if hasattr(app.state,"scan_task"): app.state.scan_task.cancel()
    task.cancel(); await asyncio.gather(task,return_exceptions=True)
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
import hmac
from fastapi.responses import JSONResponse, Response

COOKIE='__Host-proxywatch'
REMEMBER=30*86400
SESSION=12*3600
db.execute('CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,expires INTEGER)')

def digest(token):
    return hmac.digest(admin.encode(),token.encode(),'sha256').hex()

def current_session(req):
    return digest(req.headers.get('x-pw-session') or req.cookies.get(COOKIE,''))

@app.middleware('http')
async def guard(req:Request,call_next):
    path=req.url.path
    if path.startswith('/api/'):
        bearer=secrets.compare_digest(req.headers.get('authorization','').encode(),('Bearer '+admin).encode())
        if not bearer:
            if req.headers.get('x-proxywatch')!='1': return Response(status_code=401)
            if path not in ('/api/login','/api/logout'):
                if not db.execute('SELECT 1 FROM sessions WHERE digest=? AND expires>?',(current_session(req),clock())).fetchone():
                    return Response(status_code=401)
    result=await call_next(req)
    result.headers.update({'Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'})
    return result

@app.post('/api/login')
async def login(req:Request,body:dict):
    password=body.get('password')
    if not isinstance(password,str) or not secrets.compare_digest(password.encode(),admin.encode()):
        raise HTTPException(401,'管理口令不正确')
    secure=req.headers.get('origin','').startswith('https://')
    remember=secure and body.get('remember') is True
    token=secrets.token_urlsafe(32)
    db.execute('DELETE FROM sessions WHERE expires<=? OR digest=?',(clock(),current_session(req)))
    db.execute('INSERT INTO sessions VALUES (?,?)',(digest(token),clock()+(REMEMBER if remember else SESSION)))
    if not secure: return {'session':token}
    response=JSONResponse({'ok':True})
    response.set_cookie(COOKIE,token,secure=True,httponly=True,samesite='strict',path='/',max_age=REMEMBER if remember else None)
    return response

@app.post('/api/logout')
async def logout(req:Request):
    db.execute('DELETE FROM sessions WHERE digest=?',(current_session(req),))
    response=JSONResponse({'ok':True})
    response.delete_cookie(COOKIE,secure=True,httponly=True,samesite='strict',path='/')
    return response

@app.get('/health')
def health():
    if app.state.task.done() or clock()-latest.get('t',clock())>settings['interval']+180: raise HTTPException(503)
    return {'ok':True}
@app.get('/api/status')
async def status():
    avg,n=db.execute('SELECT avg(ok),count(*) FROM history WHERE t>?',(clock()-86400,)).fetchone()
    return dict(router=ROUTER,latest=latest,report=report,scanning=scanning,settings=settings,history=db.execute('SELECT t,ms,ok FROM history ORDER BY rowid DESC LIMIT 90').fetchall()[::-1],events=db.execute('SELECT * FROM events ORDER BY rowid DESC LIMIT 100').fetchall(),uptime=avg,n=n,busy=lock.locked(),changes=sum(t>clock()-3600 for t in state['times']))
@app.post('/api/check')
async def check():
    if not lock.locked(): wake.set()
    return True
@app.post('/api/settings')
async def save(body:dict):
    try:
        assert set(body)==set(settings) and all(type(body[k])==bool for k in ('auto','restore'))
        assert body['interval'] in [30,60,120,300] and body['threshold'] in [2,3,4,5]
        assert re.fullmatch(r'(?:[1-9]\d{4,11})?',body['qq'])
        assert isinstance(body['enabled'],list) and set(body['enabled'])<=GROUPS.keys()
        assert set(body['orders'])==GROUPS.keys()
        for g,s in body['orders'].items():
            assert type(s)==str and len(s)==len(set(s))>=2 and set(s)<=set(GROUPS[g])
        assert not body['auto'] or body['enabled']
    except Exception: raise HTTPException(422)
    async with lock:
        settings.update(body); put('settings',settings)
        for g in GROUPS: state.setdefault(g,{}).update(fails=0)
        log('配置已更新 · '+('自动切换' if settings['auto'] else '只监控'),False)
    wake.set(); return True
@app.get('/api/options')
async def options(group:str):
    if group not in GROUPS: raise HTTPException(400)
    try:
        proxies=(await app.state.monitor.api())['proxies']
        regions,leaves=candidates(proxies,group)
        return dict(regions=regions,leaves=leaves,now=proxies[group]['now'],node=node(proxies,group))
    except Exception: raise HTTPException(503,'无法获取旁路由线路')

@app.post('/api/switch')
async def switch(group:str,old:str,new:str):
    if group not in GROUPS or old==new: raise HTTPException(400,'请选择另一条线路')
    async with lock:
        m=app.state.monitor
        info=await options(group)
        if old!=info['now']: raise HTTPException(409,'线路已经改变，请重新选择')
        if new not in info['regions'] and new not in info['leaves']: raise HTTPException(400,'线路不属于当前策略组')
        def record(): log(f'手动切换 {group} · {old} → {new}',False)
        try: result=await m.change(group,old,new,record)
        except Exception: result='控制接口异常，请核对当前线路'
        if result=='跳过备用线路': result='目标线路探测失败，已保留原线路'
        if result=='切换成功':
            state[group]=dict(now=new,last=clock(),fails=0)
            for row in latest.get('rows',[]):
                if row['group']==group: row.update(now=new,node='',ms=None,fails=0)
        log(f'{group} · {result}',False); wake.set()
        if result!='切换成功': raise HTTPException(409,result)
        return {'message':result}

async def scan():
    global scanning
    scanning=True
    try:
        async with lock, asyncio.timeout(45):
            m=app.state.monitor
            keys=json.loads(key('probes'))
            async with m.s.get(f'http://{ROUTER}:9090/rules',headers=m.headers,allow_redirects=False) as resp:
                rules=(await resp.json(content_type=None))['rules']
            for i,g in enumerate(keys):
                for host in ('www.cloudflare.com','ip.guide'):
                    if not any(r.get('proxy')==g and f'pwprobe_{i}' in r['payload'] and host in r['payload'] for r in rules):
                        raise ValueError('probe rules missing')
            result=await diagnose(m,keys)
            for entry in result['reports']:
                for row in latest.get('rows',[]):
                    if not entry.get('changed') and row['group']==entry['group'] and row['now']==entry['route']:
                        row['node']=entry['node']
            report.clear(); report.update(result); put('report',report)
    except Exception as e:
        log('AI 诊断未完成 · '+type(e).__name__,False)
        report['error']='检测未完成，请检查旁路由探测规则。当前展示上次结果。'
    finally: scanning=False

@app.post('/api/diagnose')
async def request_scan():
    global scanning
    if not scanning and clock()-report.get('t',0)>=30:
        scanning=True
        app.state.scan_task=asyncio.create_task(scan())
    return {'scanning':scanning}

app.mount('/', StaticFiles(directory='static',html=True))
