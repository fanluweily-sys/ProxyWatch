import unittest
from engine import decide,Monitor,GROUPS,REGIONS
G=next(iter(GROUPS)); A,B,C=list(REGIONS.values())[:3]
class Fake(Monitor):
    def __init__(self):
        self.current=A; self.writes=[]; self.dead=set()
    async def api(self,path,method='GET',**kwargs):
        if method=='PUT':
            self.current=kwargs['json']['name']; self.writes.append(self.current)
        return {'now':self.current,'all':[A,B,C]}
    async def line(self,name): return None if name in self.dead else 42
class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.m=Fake(); self.state={'times':[]}; self.now=100000
        self.cfg=dict(auto=True,enabled=[G],threshold=3,orders=GROUPS,restore=True)
    async def tick(self,n=1,ok=False,safe=True):
        for _ in range(n):
            self.now+=60
            await decide(self.m,self.cfg,self.state,{'国内直连':True,'AdGuard DNS':safe,'Mihomo API':True},{G:await self.m.api('')},{G:ok},lambda *args:None,self.now)
    async def test_threshold_cooldown(self):
        await self.tick(2); self.assertFalse(self.m.writes)
        await self.tick(5); self.assertEqual(self.m.writes,[B]);await self.tick();self.assertEqual(self.m.writes,[B,C])
    async def test_rollback(self):
        self.m.dead.add(G);await self.tick(3);self.assertEqual(self.m.writes,[B,A])
    async def test_monitor(self):
        self.cfg['auto']=False;await self.tick(7);self.assertFalse(self.m.writes)
    async def test_dns(self):
        await self.tick(6,safe=False);self.assertFalse(self.m.writes)
    async def test_fallback(self):
        self.m.dead.add(B);await self.tick(3);self.assertEqual(self.m.writes,[C])
    async def test_limit(self):
        self.state['times']=[self.now]*5;await self.tick(5);self.assertFalse(self.m.writes)
    async def test_restore(self):
        await self.tick(3);await self.tick(44,True);self.assertEqual(self.m.writes,[B]);await self.tick(1,True);self.assertEqual(self.m.writes,[B,A])
    async def test_manual(self):
        self.m.current='DIRECT';await self.tick(6);self.assertFalse(self.m.writes)
