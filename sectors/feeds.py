from collect import *
from catalog import BASE
from statistics import mean
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import html
SOURCES={}
for m in 'LO':
    for typ,key in zip(('list','income','balance','earn','sales','news'),('03','06','07','14','05','04')):
        SOURCES[m+typ]=(OA+'opendata/' if m=='L' else OP+'mopsfin_')+'t187ap'+key+'_'+m+('_ci' if typ in ('income','balance') else '')
SOURCES.update(Lpe=OA+'exchangeReport/BWIBBU_ALL',Ope=OP+'tpex_mainboard_peratio_analysis',Lstop=OA+'exchangeReport/TWTAWU',Ostop=OP+'tpex_cmode')
def ratio(a,b):
    if a is not None and b:return round(100*a/b,3)
def clean(rows,k):
    typ=k[1:]
    out={};dates=[]
    for raw in rows:
        r={u.strip():v for u,v in raw.items()}
        c=str(r.get('公司代號') or r.get('SecuritiesCompanyCode') or r.get('Code') or '').strip()
        if not CODE.fullmatch(c):continue
        stamp=r.get('Date') or r.get('出表日期') or r.get('TradingHaltDate')
        if not stamp or date(stamp)>str(TODAY):continue
        asof=date(stamp);dates.append(asof)
        if typ=='news':
            day=date(r['發言日期'])
            title=' '.join(r['主旨'].split())
            if day<=str(TODAY):out[c+day+str(r.get('發言時間'))]=[day,c,title,k]
            continue
        if typ=='stop':
            if k=='Lstop' and (not r.get('TradingResumptionDate') or date(r['TradingResumptionDate'])>str(TODAY)) or k=='Ostop' and r['SuspensionOfTrading'].strip() in ('Ｙ','Y'):out[c]=asof
            continue
        if typ=='pe':
            pe=num(r.get('PEratio',r.get('PriceEarningRatio')))
            out[c]=dict(pe=pe if pe and pe>0 else None,pb=num(r.get('PBratio',r.get('PriceBookRatio'))),peDay=asof)
        elif typ=='sales':
            mo=str(r['資料年月'])
            out[c]=dict(month=str(1911+int(mo[:-2]))+'-'+mo[-2:],sales=num(r['營業收入-當月營收']),yoy=num(r['營業收入-去年同月增減(%)']),mom=num(r['營業收入-上月比較增減(%)']),cum=num(r['累計營業收入-當月累計營收']))
        else:
            q=str(1911+int(r.get('年度') or r.get('Year')))+'Q'+str(r.get('季別') or r.get('Season'))
            if typ=='earn':out[c]=dict(q=q,eps=num(r.get('基本每股盈餘(元)',r.get('基本每股盈餘'))))
            if typ=='income':
                rev=num(r['營業收入'])
                out[c]=dict(iq=q,gm=ratio(num(r['營業毛利（毛損）']),rev),op=ratio(num(r['營業利益（損失）']),rev),profit=num(r.get('淨利（淨損）歸屬於母公司業主')))
            if typ=='balance':out[c]=dict(bq=q,equity=num(r.get('歸屬於母公司業主之權益合計')))
    if typ not in ('news','stop') and len(out)<700:raise ValueError('incomplete '+str(len(out)))
    return dict(day=max(dates,default=str(TODAY)),rows=out,at=STAMP)
def finance(m,local=None):
    for k,url in SOURCES.items():
        if not k.startswith(m) or k.endswith('list'):continue
        p=ARC/(k+'.json.gz');old=load(p,{})
        if not local and old and k[1:] in ('balance','income','sales','earn') and old['at'][:10]==str(TODAY):continue
        if local and k not in local:continue
        try:
            fresh=clean(load(Path('probes')/local[k]) if local else get(url),k)
            if fresh['day']<old.get('day','') and not k.endswith('stop'):raise ValueError('older than archive')
            if k.endswith('news'):
                fresh['rows']={i:v for i,v in {**old.get('rows',{}),**fresh['rows']}.items() if v[0]>=str(TODAY-dt.timedelta(days=30))}
                if not fresh['rows']:continue
            elif old and not k.endswith('stop') and len(fresh['rows'])<.94*len(old['rows']):raise ValueError('unexpected shrinkage')
            save(p,fresh)
        except Exception as e:warn(k,e)
def statements(stocks):
    status={};news=[]
    for k,url in SOURCES.items():
        feed=load(ARC/(k+'.json.gz'))
        if not feed:continue
        status[k]=[feed['day'],feed['at'],len(feed['rows']),url]
        for c,r in feed['rows'].items():
            if k.endswith('news'):
                if r[0]>=str(TODAY-dt.timedelta(days=30)):news.append(r)
                continue
            if c not in stocks or (stocks[c]['m']=='上櫃')!=(k[0]=='O'):continue
            if k.endswith('stop'):
                if r>=str(TODAY-dt.timedelta(days=5)):stocks[c]['halt']=r
            else:stocks[c].update(r)
    for s in stocks.values():
        if s.get('bq') and s.get('bq')==s.get('iq'):s['roe']=ratio(s.get('profit'),s.get('equity'))
        s.pop('profit',None);s.pop('equity',None)
    return status,sorted(news,reverse=True)
def actions(end,local=None):
    p=ARC/'actions.json.gz'
    old=load(p,{})
    try:
        start=(dt.date.fromisoformat(end)-dt.timedelta(days=35 if old else 398)).strftime('%Y%m%d')
        r=load(Path('probes/tr')) if local else get(TW+'exRight/TWT49U?startDate='+start+'&endDate='+end.replace('-','')+'&response=json')
        for row in r['data']:
            d=date(row[0])
            if d<=end and CODE.fullmatch(row[1]) and num(row[4]):old.setdefault(d,{})[row[1]]=num(row[4])
        save(p,old)
    except Exception as e:warn('TW ex rights',e)
def report_data():
    path=ROOT/'reports'
    dates=load(path/'index.json')['dates']
    current=load(path/(dates[0]+'.json'))['sections']
    quotes={}
    for d in sorted(dates):
        rep=load(path/(d+'.json'),{}).get('sections',{})
        for t in rep.get('us',{}).get('tables',[]):
            for r in t['rows']:
                if len(r)<6 or not re.fullmatch(r'20\d\d-\d\d-\d\d',str(r[-1])):continue
                pct=num(str(r[4]).strip('%'))
                if pct is not None and num(r[2]):quotes.setdefault(r[0],{})[r[-1]]=[num(r[2]),pct]
        for t in rep.get('market',{}).get('tables',[]):
            for r in t['rows']:
                if r[0] in ('台積電 ADR','TSM ADR') and len(r)>=5 and re.fullmatch(r'20\d\d-\d\d-\d\d',str(r[1])) and num(r[2]) and num(str(r[4]).strip('%')) is not None:
                    quotes.setdefault('TSM',{})[r[1]]=[num(r[2]),num(str(r[4]).strip('%'))]
    return quotes,dict(day=dates[0],themes=current.get('themes',{}),us=current.get('us',{}))
def symbols():
    out={}
    for line in (BASE/'us.txt').read_text().splitlines():
        c,n,sector,ids,logic=line.split('|')
        out[c]=dict(n=n,sector=sector,ids=list(map(int,ids.split())),logic=logic)
    return out
def usa(fetch=True):
    quotes,report=report_data()
    path=ARC/'us.json'
    archiveUS=load(path,{})
    universe=symbols()
    latest=max((max(v) for v in quotes.values()),default='')
    stop=time.monotonic()+142
    failures=0
    for c,row in universe.items():
        prior=archiveUS.setdefault(c,{})
        prior.update(quotes.get(c,{}))
        if fetch and failures<4 and time.monotonic()<stop and c not in ('ANT','SKHY') and (len(prior)<60 or max(prior,default='')<latest or max(prior,default='')<str(TODAY-dt.timedelta(days=1))):
            try:
                q=get('https://query1.finance.yahoo.com/v8/finance/chart/'+c+'?range=1y&interval=1d&includePrePost=false')['chart']['result'][0]
                meta=q['meta']
                if meta['symbol']!=c or meta['currency']!='USD' or meta['exchangeTimezoneName']!='America/New_York':raise ValueError('wrong symbol')
                vals=[(dt.datetime.fromtimestamp(t,ZoneInfo('America/New_York')).date().isoformat(),p) for t,p in zip(q['timestamp'],q['indicators']['quote'][0]['close']) if p]
                for (prev,a),(d,b) in zip(vals,vals[1:]):
                    if d<str(TODAY) and a>0 and b>0:prior.setdefault(d,[round(b,2),round((b/a-1)*100,3)])
                failures=0
            except Exception as e:warn(c,e);failures+=1
        if prior:
            archiveUS[c]=dict(sorted(prior.items())[-300:])
            day=max(prior)
            row.update(day=day,price=prior[day][0],pct=prior[day][1])
    if any(archiveUS.values()):save(path,archiveUS)
    return dict(us=universe,report=report)
