self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
 if(event.request.mode==='navigate')event.respondWith(fetch(event.request).catch(()=>new Response('<meta charset="utf-8"><meta name="viewport" content="width=device-width"><h2>无法连接代理哨兵</h2><p>请连接家庭网络或 Tailscale，然后刷新。</p><a href="/">重新连接</a>',{headers:{'Content-Type':'text/html; charset=utf-8'}})))
});
