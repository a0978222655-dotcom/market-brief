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
        with patch.object(g,'DATE','2026-12-15'),patch.object(g,'futures',return_value=(['台指期夜盤'],100,'202612')) as f:
            rows,vol=g.futures_data([('2026-12-14',{}),('2026-12-11',{})])
            self.assertEqual([c.args for c in f.call_args_list],[('2026-12-15','2026-12-14'),('2026-12-14','2026-12-11')])
            self.assertEqual(rows,[['台指期夜盤']])
            self.assertEqual(vol[0][0],'台指期夜盤近月（口）')

    def test_no_day_quote_when_night_missing(self):
        with patch.object(g,'DATE','2026-12-12'),patch.object(g,'futures',return_value=None) as f:
            rows,vol=g.futures_data([('2026-12-11',{}),('2026-12-10',{})])
            f.assert_called_once_with('2026-12-14','2026-12-11')
            self.assertEqual(rows[0][2],'待核')
            self.assertIn('12/12 05:00',rows[0][1])
            self.assertEqual(vol,[])
            q={'TSM':[('2026-12-10',100,20),('2026-12-11',101,30)]}
            market=g.market_full([],q,'2026-12-11',(rows,vol))
            old=copy.deepcopy(market)
            old['tables'][0]['rows'].append(['台指期日盤','2026-12-11','10','1','1%'])
            old['tables'][1]['rows'].append(['台指期日盤近月（口）','10','9','1','11%'])
            merged=g.merge(old,market,'market')
            self.assertNotIn('台指期日盤',str(merged))
            self.assertEqual(merged['status'],'partial')

    def test_comparison(self):
        self.assertEqual(g.volumes('vol',50,100)[3:],['-50.00','-50.00%'])
        self.assertEqual(g.volumes('vol',50,0)[4],'—')

    def test_two_fund_dates(self):
        self.assertEqual(g.dateparse('/Date(1797177600000)/'),'2026-12-14')
        self.assertEqual(g.dateparse('2026-12-14T00:00:00'),'2026-12-14')
    def test_complete_market_does_not_drop_tsm(self):
        original=g.market_full([],{'TSM':[('2026-12-11',100,25),('2026-12-14',99,20)]},'2026-12-14',([],[]))
        new=g.market_full([],{'^IXIC':[('2026-12-11',200,23),('2026-12-14',198,28)]},'2026-12-14',([],[]))
        report=g.merge(original,new,'market')
        self.assertEqual([r[0] for r in report['tables'][0]['rows']],['NASDAQ','TSM ADR'])
        self.assertEqual(report['status'],'partial')
    def test_watchlist_requires_both_boards(self):
        rows=[[1,'A','1,000'],[2,'B','900'],[3,'C','700']]
        t=dict(g.table('上市買超前三',['名次','股票','張數'],rows),group='三大法人合計')
        r=g.sec('rank',[t])
        self.assertIsNone(g.watchlist(r,'2026-12-14'))
        otc=copy.deepcopy(t);otc['title']='上櫃買超前三'
        otc['rows']=[[1,'D','1,200'],[2,'E','400'],[3,'F','300']]
        r['tables'].append(otc)
        watch=g.watchlist(r,'2026-12-14')['tables'][0]['rows']
        self.assertEqual([row[1] for row in watch],['D','A','B','C','E'])

