import unittest, copy
from unittest.mock import patch
import generate_report as g

class ReportTests(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(g.dateparse('1151214'),'2026-12-14')
        self.assertEqual(g.dateparse('2026-12-14T00:00:00'),'2026-12-14')
        with patch.object(g,'records',return_value=[{'Date':'1151211'}]):
            with self.assertRaises(ValueError):g.checked('mock','2026-12-14')

    def test_no_loss(self):
        good=g.sec('verified',[g.table('old',['市場'],[['上市']])],status='ok')
        self.assertEqual(g.merge(good,g.sec('empty',status='missing'),'ranking'),good)
        self.assertEqual(g.merge(good,g.sec('bad',[g.table('a',['b'],[['c']])]),'ranking'),good)

    def test_incomplete_us(self):
        s=g.stocks({'MU':[('2026-12-11',100,5),('2026-12-14',98,2)]},'2026-12-14')
        self.assertEqual(s['movers'],{})
        self.assertEqual(s['tables'][0]['rows'][0][4],'-2.00%')

    def test_holdings(self):
        rows=[dict(FundCode='A',AssetCode='ST',DetailCode=str(1000+i),DetailName='test',Share=1000,TranDate='2026-12-14') for i in range(12)]
        data={'fund':{'sFundCode':'A'},'asset':[{'AssetCode':'ST','AssetName':'股票','Details':rows}],'pcf':[{'Share':999}]}
        self.assertEqual(len(g.equity_snapshot(data,'A','2026-12-14')),12)
        with self.assertRaises(ValueError):g.equity_snapshot(data,'A','2026-12-11')

    def test_current_and_previous_sessions(self):
        with patch.object(g,'futures',return_value=(['台指期日盤'],100,'202612')) as f:
            g.futures_data([('2026-12-14',{}),('2026-12-11',{})])
            self.assertEqual(f.call_args_list[0].args,(g.DATE,'2026-12-14',True))
            self.assertEqual(f.call_args_list[1].args,('2026-12-14','2026-12-11',True))
            self.assertEqual(f.call_args_list[2].args,('2026-12-14','2026-12-14',False))

    def test_comparison(self):
        self.assertEqual(g.volumes('vol',50,100)[3:],['-50.00','-50.00%'])
        self.assertEqual(g.volumes('vol',50,0)[4],'—')

