import asyncio, ipaddress, json, time
from urllib.parse import urlsplit
import aiohttp
from engine import AI_GROUPS, SITES, Monitor, REGIONS

APIS = {
    'GPT':'https://api.openai.com/v1/models',
    'Gemini':'https://generativelanguage.googleapis.com/v1beta/models',
    'Claude':'https://api.anthropic.com/v1/models',
    'Grok':'https://api.x.ai/v1/models',
    'Muse':'https://muse.ai/api/session',
}

def classify(status, body, location=''):
    text=(body+' '+location).lower()
    if not status: return '未连接'
    if any(x in text for x in ('unsupported_country','unsupported-country','country, region, or territory not supported','not available in your country','not available in your region','user location is not supported','/unavailable-region','/region-not-supported')):
        return '地区受限'
    if any(x in text for x in ('just a moment...</title>', 'cf-chl-', 'verify you are human','checking your browser')): return '需要验证'
    if status==429: return '请求限流'
    if status==401 or status==403 and any(x in text for x in ('api key','api_key','unregistered callers','authentication required')): return '需要凭据'
    if status==403: return '拒绝访问'
    if 300<=status<400: return '跳转登录' if 'login' in location or 'accounts.google' in location else '发生跳转'
    return '可访问' if 200<=status<300 else '响应异常'

async def fetch(m,url):
    start=time.monotonic()
    try:
        async with m.s.get(url,allow_redirects=False,**m.proxy) as response:
            body=bytearray()
            async for chunk in response.content.iter_chunked(8192):
                body.extend(chunk)
                if len(body)>=32768: break
            return response.status,body.decode(errors='replace'),response.headers.get('Location',''),round(1000*(time.monotonic()-start))
    except (aiohttp.ClientError,TimeoutError,OSError): return 0,'','',None

async def access(m,url):
    status,body,location,ms=await fetch(m,url)
    return dict(status=status,label=classify(status,body,location),ms=ms,host=urlsplit(url).hostname)

def node(proxies,group):
    seen=set()
    while group in proxies and proxies[group].get('now') and group not in seen:
        seen.add(group);group=proxies[group]['now']
    return group

def candidates(proxies,group):
    # Only existing region selectors and their actual leaf nodes.
    allowed=proxies[group]['all']
    regions=[r for r in REGIONS.values() if r in allowed]
    leaves={n:r for r in regions for n in proxies.get(r,{}).get('all',[]) if n in allowed and n in proxies and not proxies[n].get('all')}
    return regions,leaves

def summarize(samples,info):
    valid=[(d,ms) for d,ms in samples if d.get('ip') and ms]
    out=dict(success=len(valid),total=len(samples),ips=[],country=None,asn=None,org=None,avg=None,jitter=None)
    if not valid: return out
    ips=sorted({str(ipaddress.ip_address(d['ip'])) for d,_ in valid})
    delays=[ms for d,ms in valid];out.update(ips=ips,country=valid[-1][0].get('loc'),avg=round(sum(delays)/len(delays)),jitter=max(delays)-min(delays))
    if info.get('ip') in ips:
        network=(info.get('network') or {}).get('autonomous_system') or {}
        out.update(asn=network.get('asn'),org=network.get('organization') or network.get('name'))
    elif info.get('ip'):out['mismatch']=True
    return out

async def quality(m):
    samples=[]
    for _ in range(3):
        status,text,_,ms=await fetch(m,'https://www.cloudflare.com/cdn-cgi/trace')
        data=dict(line.split('=',1) for line in text.splitlines() if '=' in line) if status==200 else {}
        samples.append((data,ms))
    status,text,_,_=await fetch(m,'https://ip.guide/')
    try: info=json.loads(text) if status==200 else {}
    except ValueError: info={}
    return summarize(samples,info if isinstance(info,dict) else {})

async def diagnose(m,keys):
    before=(await m.api())['proxies']
    async def one(i,group,token):
        name=group.split(' ',1)[1]
        probe=Monitor(m.s,'',[f'pwprobe_{i}',token])
        targets={'网页':SITES[name],'接口':APIS[name]} if group in AI_GROUPS else {}
        if name=='Gemini': targets['反重力']=SITES['反重力']
        if name=='AI 服务': targets['Cursor']='https://cursor.com/'
        # Avoid assigning a default-route IP if the probe rules disappeared.
        jobs=[access(m,url) for url in targets.values()]
        result=await asyncio.gather(quality(probe),*jobs,return_exceptions=True)
        return dict(group=group,route=before[group]['now'],node=node(before,group),quality=result[0] if isinstance(result[0],dict) else {},tests={k:v for k,v in zip(targets,result[1:]) if isinstance(v,dict)})
    reports=await asyncio.gather(*(one(i,g,k) for i,(g,k) in enumerate(keys.items())))
    after=(await m.api())['proxies']
    for item in reports:
        g=item['group']
        if item['node']!=node(after,g) or item['route']!=after[g]['now']:
            item.update(changed=True,quality={},tests={})
    return dict(t=int(time.time()),reports=reports)
