import unittest
from diagnostics import summarize,classify,candidates,node
from engine import REGIONS
class Diagnostics(unittest.TestCase):
    def test_access(self):
        self.assertEqual(classify(403,'unsupported_country_region_territory'),'地区受限')
        self.assertEqual(classify(403,'<title>Just a moment...</title>'),'需要验证')
        self.assertEqual(classify(401,''),'需要凭据')
        self.assertEqual(classify(403,''),'拒绝访问')
        self.assertEqual(classify(429,''),'请求限流')
        self.assertEqual(classify(302,'','/login'),'跳转登录')
    def test_quality(self):
        d=summarize([({'ip':'192.0.2.5','loc':'JP'},100),({},None),({'ip':'192.0.2.5'},150)],{'ip':'192.0.2.6'})
        self.assertEqual((d['avg'],d['jitter'],d['success'],d['mismatch']),(125,50,2,True))
        self.assertEqual(summarize([], {})['success'],0)
    def test_scope(self):
        r=REGIONS['日'];p={'g':{'now':r,'all':[r,'DIRECT','a']},r:{'now':'a','all':['a','b']},'a':{},'b':{}}
        self.assertEqual(candidates(p,'g'),([r],{'a':r}));self.assertEqual(node(p,'g'),'a')
