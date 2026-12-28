from catalog import catalog,refresh
from feeds import statements,finance,usa,actions
from model import compute,links,tidy
from collect import *
from events import events

def run(fetch):
    if fetch:
        with ThreadPoolExecutor(4) as pool:
            inputs=pool.submit(usa)
            docs=pool.submit(events,True)
            jobs=[pool.submit(finance,m) for m in 'LO']
            refresh()
            for j in jobs:j.result()
            us=inputs.result();us['usNews']=docs.result()
    else:us=usa(False);us['usNews']=events(False)
    calendar_days={d:x for m in load(ARC/'sessions.json').values() for d,x in m.items()}
    order=sorted(calendar_days)
    def available(day,keys):return all(archive(k,day).exists() for k in keys)
    dates={k:next((d for d in order[::-1] if available(d,k)),None) for k in 'LOFGMN'}
    day=next(d for d in order[::-1] if available(d,'LO'))
    if fetch:actions(day)
    refs=load(ARC/'actions.json.gz',{})
    # Complete exchange calendar, never bridge a market holiday misidentified as missing.
    calendar_days={d:v for d,v in calendar_days.items() if d<=day}
    days=sorted(calendar_days)[-280:]
    while len(days)>1 and not archive('L',days[0]).exists() and not archive('O',days[0]).exists():days.pop(0)
    if any((dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days>20 for a,b in zip(days,days[1:])):raise ValueError('calendar gap')
    book=catalog();stocks=book['stocks']
    feeds,news=statements(stocks)
    def merged(d,key):
        a,b=key

        left=load(archive(a,d),{});right=load(archive(b,d),{})
        if key=='LO' and not right:right=load(archive('P',d),{})
        left.pop('index',None)
        return {**left,**right}
    prices=[merged(d,'LO') for d in days];flow=[merged(d,'FG') for d in days]
    # Never combine a single exchange with a previous day's other exchange.
    flow_day=next((d for d in days[::-1] if available(d,'FG')),None)
    incomplete=[d for d in days if not available(d,'FG')]
    if incomplete:
        for j,d in enumerate(days):
            if d in incomplete:flow[j]={}
    margin=merged(day,'MN')
    attempts=load(ARC/'run.json',{})
    prior=load(DATA/'status.json',{})
    if day<prior.get('day',''):raise ValueError('refuse stale day')
    if len(stocks)<1850 or len(prices[-1])<1800:raise ValueError('incomplete data')
    if prior and prior.get('day')==day and len(flow[-1])<prior['flow']*.96:raise ValueError('retain better flows')
    version=ARC/'constituents'/('asof-'+str(TODAY)+'.json.gz')
    members={c:s['g'] for c,s in stocks.items()}
    old=sorted(version.parent.glob('asof-*.json.gz'))
    previous=load(old[-1]) if old else {}
    if previous!=members:save(version,members)
    # Freeze each published history point. Earlier periods are a descriptive
    # reconstruction of today's basket, never relabelled as archived observations.
    stats=compute(book,days,[calendar_days[d] for d in days],prices,flow,margin,refs)
    frozen=load(ARC/'published.json.gz',{})
    for j,d in enumerate(days[:-1]):
        if d in frozen:
            for k,h in stats['history'].items():
                if str(k) in frozen[d]:h[j]=frozen[d][str(k)]
    if len(flow[-1])>1400:frozen[day]={str(k):v[-1] for k,v in stats['history'].items()}
    if frozen:save(ARC/'published.json.gz',tidy(frozen))
    links(stats,us['us'])
    weights=sum(s.get('net') is not None for s in stocks.values())
    status=dict(day=day,asOf=STAMP,flowDay=flow_day,attempt=attempts.get('at'),latest=order[-1],dates=dates,feeds=feeds,stocks=len(stocks),groups=len(book['groups'])-1,tags=len(book['tags']),pending=sum(not s['g'] for s in stocks.values()),flow=weights,
                tagUsed=len(set(t for s in stocks.values() for t in s['t'])),quoted=sum(bool(s['price']) for s in stocks.values()),roles=sum(bool(s['roles']) for s in stocks.values()),business=sum(bool(s.get('activity') or s['p']) for s in stocks.values()),observed=sorted(frozen),coverage={k:sum(archive(k,d).exists() for d in days) for k in 'LOFGP'},fallback=[d for d in days if archive('P',d).exists() and not archive('O',d).exists()],gaps=[d for d in days if not available(d,'LO')],errors=(errors[-15:]+attempts.get('errors',[])[:10]),urls=addresses(day))
    status['usDay']=max((x.get('day','') for x in us['us'].values()),default='')
    status['usSameDay']=sum(x.get('day')==status['usDay'] for x in us['us'].values())
    status['usEvents']=sum(len(v) for v in us['usNews'].values())
    status['usFilings']=sum(sum(r[3]=='SEC EDGAR' for r in v) for v in us['usNews'].values())
    status['news']=len(news)
    status['markets']={m:sum(s['m']==m for s in stocks.values()) for m in ['上市','上櫃','創新板']}
    status['technical']={k:sum(s.get(k) is not None for s in stocks.values()) for k in ['ma5','ma20','ma60','ma120','ma240','h52','vr','net5','net20','yoy','eps','pe','gm','roe']}
    status['rotation']=sum(bool(g) and r.get('mom') is not None for g,r in stats['ranks'].items())
    if status['quoted']<max(1800,prior.get('quoted',0)*.96):raise ValueError('quotes not usable')
    if not any(x.get('score') is not None for x in stats['ranks'].values()):raise ValueError('no rankings')
    print({k:v for k,v in status.items() if k not in ('feeds','urls','gaps','errors','observed')})
    print('history',len(days),'missing',len(status['gaps']),'rotation',sum(v.get('mom') is not None for v in stats['ranks'].values()))
    print('US',sum('price' in x for x in us['us'].values()))
    # Single atomic bundle so partial deploys cannot mix versions.
    save(DATA/'radar.json',tidy(dict(**book,**stats,**us,news=news,status=status)))
    save(DATA/'status.json',status)
if __name__=='__main__':run('--fetch' in __import__('sys').argv)
