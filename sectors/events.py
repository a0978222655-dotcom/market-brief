"""Issuer disclosures only. Never substitute filing dates for causes of market moves."""
from collect import *
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

CO=Path(__file__).parent
SEC='https://www.sec.gov/Archives/edgar/data/'
FORMS={'10-Q':'季度財報','10-K':'年度財報','8-K':'重大訊息','6-K':'海外發行人申報','20-F':'海外發行人年報'}
START=str(TODAY-dt.timedelta(days=30))
def filings(sym,cik):
    data=get(f'https://data.sec.gov/submissions/CIK{cik:010}.json')
    if int(data['cik'])!=cik or sym not in data['tickers']:raise ValueError('SEC symbol mismatch')
    x=data['filings']['recent'];items=[]
    for i,d in enumerate(x['filingDate']):
        if not START<=d<=str(TODAY):continue
        doc,form,number=x['primaryDocument'][i],x['form'][i],x['accessionNumber'][i].replace('-','')
        if form not in FORMS or not number.isdigit() or not re.fullmatch('[A-Za-z0-9._-]+',doc):continue
        if x['acceptanceDateTime'][i] and dt.datetime.fromisoformat(x['acceptanceDateTime'][i]).astimezone(TZ)>NOW:continue
        typ=FORMS[form];report=x['reportDate'][i]
        if form=='8-K' and '2.02' in x['items'][i]:typ='營運結果與財務狀況'
        title=typ+' · '+form+(' · 報告日 '+report if report else '')
        items.append([d,title,SEC+str(cik)+'/'+number+'/'+doc,'SEC EDGAR'])
    return items
NEWS={'NVDA':'https://nvidianews.nvidia.com/releases.xml',
      'AAPL':'https://www.apple.com/newsroom/rss-feed.rss',
      'AMD':'https://ir.amd.com/news-events/press-releases/rss'}
def newsroom(sym):
    url=NEWS[sym]
    root=ET.fromstring(get(url,True))
    items=[]
    for row in root.findall('.//item')+root.findall('{*}entry'):
        stamp=row.findtext('pubDate') or row.findtext('{*}updated')
        if not stamp:continue
        pub=dt.datetime.fromisoformat(stamp) if re.match('[0-9]{4}-',stamp) else parsedate_to_datetime(stamp)
        if pub>NOW:continue
        d=pub.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        link=row.findtext('link') or row.find('{*}link').get('href','')
        title=' '.join(''.join(row.find('{*}title').itertext()).split())
        if START<=d and link.startswith('https://') and title:items.append([d,title[:200],link,sym+' 官方新聞室'])
    return items
def events(fetch):
    p=ARC/'events.json';record=load(p,{})
    ids=load(CO/'cik.json')
    stop=time.monotonic()+155
    if fetch:
        for source,items in [('news',NEWS),('sec',ids)]:
            fails=0
            for sym in sorted(items,key=lambda c:record.get(source+c,{}).get('at','')):
                key=source+sym;old=record.get(key,{})
                if old.get('at','')[:10]==str(TODAY):continue
                if time.monotonic()>stop or fails>=3:break
                try:
                    rows=filings(sym,ids[sym]) if source=='sec' else newsroom(sym)
                    by_link={e[2]:e for e in old.get('rows',[])+rows if e[0]>=START}
                    record[key]=dict(at=STAMP,rows=sorted(by_link.values(),reverse=True))
                    save(p,record);fails=0
                except Exception as exc:
                    warn(key,exc);fails+=1
    out={}
    for sym in ids:
        articles=[v for k in ['news','sec'] for v in record.get(k+sym,{}).get('rows',[]) if START<=v[0]<=str(TODAY)]
        if articles:out[sym]=sorted(articles,reverse=True)
    print('Verified disclosure symbols',len(out))
    return out
if __name__=='__main__':events(True)
