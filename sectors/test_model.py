import unittest
from model import *
from catalog import catalog
from collect import parse, save, load
from tempfile import TemporaryDirectory

class Safety(unittest.TestCase):
    def test_missing_is_not_zero(self):
        self.assertIsNone(total([None])); self.assertIsNone(ret([1,None,2],3))
        self.assertEqual(total([None,0]),0); self.assertIsNone(tail([0,None],2))
    def test_daily_returns(self):
        self.assertAlmostEqual(ret([10,-10],2),-1)
        self.assertEqual(limit(54.9,49.95),1);self.assertEqual(limit(90,100),-1)
        self.assertAlmostEqual(weighted([(2,300),(-2,100)]),1)
    def test_actions(self):
        days=['2026-04-01','2026-04-02']
        bars=[[100,0,100,100,1,100,10,50],[50,None,50,50,1,50,20,50]]
        x,_=stock('2330',bars,[None,None],None,days,{},20,[None]*6,None)
        self.assertEqual(x['r'][0],0)
        bars[0][-1]=None
        self.assertIsNone(stock('2330',bars,[None,None],None,days,{},20,[None]*6,None)[0]['r'][0])
    def test_technical(self):
        a=list(range(1,251))
        self.assertEqual(indicators(a,a,a)['ma5'],248)
        self.assertEqual(indicators(a,a,a)['rsi'],100)
        self.assertEqual(streak([None,-12,80,50]),2)
        self.assertEqual(streak([1,None,-2]),-1)
    def test_ranks(self):
        rows={i:dict(amt=1,rs=i,cnt=5,width=80) for i in range(1,4)}
        grade(rows)
        self.assertEqual(rows[1]['complete'],35)
        self.assertAlmostEqual(rows[3]['score'],3000/35)
        self.assertIsNone(rows[2]['parts'][1])
    def test_stale(self):
        with self.assertRaises(ValueError):parse({'date':'20261222'},'L','2026-12-24')
        with TemporaryDirectory() as t:
            p=Path(t)/'a.json.gz'
            save(p,{'valid':1})
            with self.assertRaises(ValueError):save(p,{})
            self.assertEqual(load(p),{'valid':1})
    def test_master(self):
        b=catalog()
        self.assertGreaterEqual(len(b['groups'])-1,30)
        self.assertGreater(len(b['stocks']),1800)
        for c,s in b['stocks'].items():
            self.assertNotIn('存託',s['o']);self.assertNotIn(s['g'],s['x'])
            self.assertIn(s['m'],['創新板','上市','上櫃'])
            self.assertLess(s['g'],len(b['groups']))
        self.assertEqual(b['stocks']['2330']['g'],1)
        self.assertEqual(b['stocks']['3363']['g'],13)
        self.assertEqual(b['stocks']['6669']['g'],7)
        self.assertNotIn('9103',b['stocks'])
if __name__=='__main__':unittest.main()
