import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import generate_report as g


def sample_market(day, session=None):
    return g.sec('sample', [
        g.table('quotes', ['名稱','交易日','收盤','漲跌','漲跌幅'], [
            ['加權',day,'38,000','+12','+0.03%'],
            ['台指期夜盤',g.night_label(session or day),'37,988','-299','-0.78%']]),
        g.table('volume',['項目','數值'],[['台指期夜盤近月（口）','19,442']])])


def one_fund(code, dates=('2026-12-24','2026-12-23')):
    return g.sec(' 與 '.join(dates), [
        g.table(code+' 持股異動',['異動','股票','張數'],[['加碼','test','+7']])])


class HolidayTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        for key,value in [('REPORTS',self.path), ('DATE','2026-12-26')]:
            p=patch.object(g,key,value)
            p.start()
            self.addCleanup(p.stop)
        self.pair=[('2026-12-24',{}),('2026-12-23',{})]

    def save(self, market, etf=None):
        data={'date':'2026-12-25','sections':{'market':market,'etf':etf or {}}}
        (self.path/'2026-12-25.json').write_text(json.dumps(data))

    def test_weekend_skips_closed_pcf_dates(self):
        with patch.object(g,'snapshot',side_effect=[ValueError('holiday'),{'2330':('x',1)}]) as f:
            self.assertTrue(g.fund_asof(None,'49YTW','2026-12-24'))
            self.assertEqual([c.args[2:] for c in f.call_args_list],[
                ('2026-12-25','2026-12-24'),('2026-12-28','2026-12-24')])

    def test_wrong_date_never_substituted(self):
        with patch.object(g,'snapshot',side_effect=ValueError('wrong date')) as f:
            with self.assertRaises(ValueError):g.fund_asof(None,'49YTW','2026-12-24')
            self.assertEqual(f.call_count,4)

    def test_only_same_pair_fills_missing_fund(self):
        self.save(sample_market('2026-12-24'),one_fund('00403A'))
        with patch.object(g,'fund_table',side_effect=[one_fund('00981A')['tables'][0],None]):
            result=g.funds(self.pair)
        self.assertEqual(result['status'],'ok')
        self.assertEqual(len(result['tables']),2)
        with patch.object(g,'fund_table',return_value=None):
            self.assertEqual(g.funds([self.pair[0],('2026-12-22',{})])['status'],'missing')
        self.assertEqual(g.merge(one_fund('00403A'),one_fund('00981A'),'etf')['status'],'ok')
        self.assertEqual(g.merge(one_fund('00403A',('2026-12-23','2026-12-22')),one_fund('00981A'),'etf')['status'],'partial')

    def test_night_archive_requires_both_dates_and_volume(self):
        self.save(sample_market('2026-12-24'))
        self.assertEqual(g.archived_night('2026-12-24')[1],19442)
        self.assertIsNone(g.archived_night('2026-12-23'))
        self.save(sample_market('2026-12-24','2026-12-23'))
        self.assertIsNone(g.archived_night('2026-12-24'))
        bad=sample_market('2026-12-24')
        bad['tables'][1]['rows'][0][1]='待核'
        self.save(bad)
        self.assertIsNone(g.archived_night('2026-12-24'))

    def test_parse_night(self):
        cells=['TX','202701','38190','38746','37901','37988','▼-299','▼-0.78%','19442','-']
        page='日期：2026/12/28 2026/12/24 15:00~次日05:00 盤後交易時段行情表<table><tr>'
        page+=''.join('<td>'+v+'</td>' for v in cells)+'</tr></table>'
        q,v,contract=g.parse_night(page.encode(),'2026-12-24')
        self.assertEqual((q[2:],v,contract),(['37,988.00','-299.00','-0.78%'],19442,'202701'))
        for invalid in [page.replace('盤後','一般'),page.replace('12/24','12/23'),page.replace('-0.78','+0.78')]:
            with self.assertRaises(ValueError):g.parse_night(invalid.encode(),'2026-12-24')

    def test_stop_slow_retries_before_publication(self):
        with patch.object(g,'COLLECT_UNTIL',1000), patch.object(g.time,'monotonic',return_value=990):
            self.assertEqual(g.request_timeout(6,30),(6,4))
            self.assertEqual(g.request_timeout(5,2),(5,2))
        with patch.object(g,'COLLECT_UNTIL',1000), patch.object(g.time,'monotonic',return_value=999), patch.object(g.requests,'get') as network:
            with self.assertRaises(TimeoutError):g.fetch('https://example.org')
            network.assert_not_called()

    def test_otc_archive_preserves_whole_session_basis(self):
        day='2026-12-24'
        rows=[(i*1000+100,str(1000+i),'test') for i in range(401)]
        roster={code for _,code,_ in rows}
        raw=[{'SecuritiesCompanyCode':c,'TradingShares':v,'CompanyName':n} for v,c,n in rows]
        with patch.object(g,'roster',return_value=roster),patch.object(g,'checked',return_value=raw):
            full=g.most_active('上櫃',self.pair)
        self.assertEqual(full['rows'][0],[1,'1400','test','400.10'])
        archive={'market':sample_market(day),'breadth':g.sec(day,[full],status='ok')}
        with patch.object(g,'roster',return_value=roster),patch.object(g,'checked',side_effect=TimeoutError),patch.object(g,'archived_sections',return_value=[archive]),patch.object(g,'get') as request:
            self.assertEqual(g.most_active('上櫃',self.pair),full)
            request.assert_not_called()
