import os, ipaddress
import asyncio, time
from urllib.parse import quote
import aiohttp
import dns.asyncresolver

ROUTER=str(ipaddress.IPv4Address(os.environ.get('ROUTER_IP','192.0.2.1')))
API=f'http://{ROUTER}:9090/proxies'
REGIONS=dict(zip('港日新美台韩欧', '🇭🇰 香港节点|🇯🇵 日本节点|🇸🇬 新加坡节点|🇺🇸 美国节点|🇹🇼 台湾节点|🇰🇷 韩国节点|🇪🇺 欧洲节点'.split('|')))
AI_GROUPS=['🧠 GPT', '✨ Gemini', '🎨 Muse', '🚀 Grok', '🟠 Claude']
GROUPS={'🚀 节点选择':'港日新台美',**dict.fromkeys(AI_GROUPS,'日美新台'),'🤖 AI 服务':'日美新台','🔍 Google':'日美新港','📹 YouTube':'日港新美','📲 Telegram':'港新日美','🐙 GitHub':'港日新美','🎵 TikTok':'日新美台','🎥 Netflix':'新日美台'}
TARGETS=['https://www.gstatic.com/generate_204','https://cp.cloudflare.com/generate_204']
SITES={'GPT':'https://chatgpt.com/','Muse':'https://muse.ai/','Grok':'https://grok.com/','反重力':'https://antigravity.google/','Claude':'https://claude.ai/','Gemini':'https://gemini.google.com/','YouTube':'https://www.youtube.com/generate_204','GitHub':'https://github.com/','Telegram':'https://telegram.org/'}

class Monitor:
    def __init__(self,session,secret,auth):
        self.s=session
        self.headers={'Authorization':'Bearer '+secret}
        self.proxy=dict(proxy=f'http://{ROUTER}:7890')
        if auth:
            if len(auth)!=2: raise ValueError('Expected proxy username and password on separate lines')
            self.proxy['proxy_headers']={'Proxy-Authorization':aiohttp.encode_basic_auth(*auth)}

    async def api(self,path='',method='GET',**kwargs):
        async with self.s.request(method,API+path,headers=self.headers,allow_redirects=False,**kwargs) as r:
            r.raise_for_status()
            if method=='PUT':
                if r.status not in (200,204): raise ValueError()
                return
            return await r.json(content_type=None)

    async def line(self,name):
        async def ping(url):
            try:
                data=await self.api('/'+quote(name,safe='')+'/delay',params={'url':url,'timeout':'5000','expected':'204'})
                return data['delay'] or None
            except Exception: return None
        return min((n for n in await asyncio.gather(*(ping(u) for u in TARGETS)) if n),default=None)

    async def website(self,url,proxy=True):
        try:
            async with self.s.get(url,allow_redirects=False,**(self.proxy if proxy else {})) as r:
                return r.status
        except aiohttp.ClientHttpProxyError as e: return e.status
        except Exception: return 0

    async def dns(self):
        try:
            resolver=dns.asyncresolver.Resolver(configure=False)
            resolver.nameservers=[ROUTER]
            return bool(await resolver.resolve('www.baidu.com','A',lifetime=4))
        except Exception: return False

    async def inspect(self):
        async def groups():
            try: return (await self.api())['proxies']
            except Exception: return {}
        proxies,dns_ok,wan,entry,sites=await asyncio.gather(groups(),self.dns(),
            asyncio.gather(*(self.website(u,False) for u in ['https://www.baidu.com/','https://www.qq.com/'])),
            asyncio.gather(*(self.website(u) for u in TARGETS)),
            asyncio.gather(*(self.website(u) for u in SITES.values())))
        checks={'国内直连':any(200<=x<400 for x in wan),'AdGuard DNS':dns_ok,'Mihomo API':bool(proxies),'代理入口':204 in entry}
        routes={g:proxies[g] for g in GROUPS if proxies.get(g,{}).get('type')=='Selector'}
        delays=dict(zip(routes,await asyncio.gather(*(self.line(g) for g in routes))))
        return checks,routes,delays,dict(zip(SITES,sites))

    async def change(self,group,old,new,record):
        path='/'+quote(group,safe='')
        if not await self.line(new): return '跳过备用线路'
        current=await self.api(path)
        if current['now']!=old or new not in current['all']: return '选择已改变'
        record()
        try:
            await self.api(path,'PUT',json={'name':new})
            if (await self.api(path))['now']==new and await self.line(group): return '切换成功'
        except Exception: pass
        if (await self.api(path))['now']==new:
            await self.api(path,'PUT',json={'name':old})
            if (await self.api(path))['now']==old: return '验证失败，已回滚'
        return '选择异常，请检查'

async def decide(m,settings,state,checks,routes,delays,log,now):
    times=state['times']=[t for t in state['times'] if now-t<3600]
    safe=all(checks[k] for k in ('国内直连','AdGuard DNS','Mihomo API'))
    for group in GROUPS:
        item=state.setdefault(group,{})
        route=routes.get(group,{})
        old=route.get('now')
        if old!=item.get('now'):
            item.clear(); item['now']=old
        failed=safe and old and not delays.get(group)
        count=item['fails']=item.get('fails',0)+1 if failed else 0
        order=settings['orders'][group]
        options=[REGIONS[c] for c in order if REGIONS[c] in route.get('all',[])]
        if count==settings['threshold']: log(group+' 连续探测失败')
        if not safe or not settings['auto'] or group not in settings['enabled'] or old not in options: continue
        if len(times)>=5 or now-item.get('last',0)<300: continue
        retry=count>=settings['threshold']
        restore=settings['restore'] and item.get('origin') in options and not count
        if not restore: item.pop('since',None)
        if not (retry or restore): continue
        if retry and now-item.get('attempt',0)<300: continue
        if retry: item['attempt']=now
        for new in ([item['origin']] if restore else options):
            if new==old or now-item.get('ban',{}).get(new,0)<1800: continue
            if restore:
                if not await m.line(new): item.pop('since',None); break
                if now-item.setdefault('since',now)<900: break
            def record():
                times.append(now); item['last']=now
                log(f'{group} 尝试 {old} → {new}',False)
            try: result=await m.change(group,old,new,record)
            except Exception: result='控制接口异常，请检查当前线路'
            if result=='跳过备用线路': continue
            if result=='切换成功':
                if retry: item.setdefault('ban',{})[old]=now
                origin=item.get('origin') or old
                item.update(now=new,fails=0,origin=None if origin==new else origin)
                item.pop('since',None)
            log(f'{group} {old} → {new} · {result}')
            return
        else:
            if retry: log(group+' 无可用备用线路')
