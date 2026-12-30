"""Compute primary-sector snapshots. All amounts in NTD, net flows in shares until display."""
from collections import defaultdict
from statistics import median, fmean, correlation
import math
from collect import *
from feeds import ratio

WEIGHTS=[25,20,20,15,10,10]
WINDOWS=[1,5,10,20,60]
def avg(values):
    vs=[v for v in values if v is not None]
    return fmean(vs) if vs else None
def total(values):
    vs=[v for v in values if v is not None]
    return sum(vs) if vs else None
def full(v,n):
    return len(v)==n and None not in v
def tail(v,n):
    a=v[-n:]
    if full(a,n):return sum(a)
def delta(a,b):
    if a is not None and b is not None:return a-b
def change(a,b):
    if a is not None and b:return 100*(a/b-1)
def streak(values):
    t=0
    for v in reversed(values):
        if not v or t*v<0:break
        t+=1 if v>0 else -1
    return t
def ret(values,n):
    if n and full(values[-n:],n):
        return (math.prod(1+v/100 for v in values[-n:])-1)*100
def limit(p,b):
    if not b or not p:return None
    def tick(v):
        return .01 if v<10 else .05 if v<50 else .1 if v<100 else .5 if v<500 else 1 if v<1000 else 5
    u,l=b*1.1,b*.9
    return 1 if abs(p-math.floor(u/tick(u)+1e-7)*tick(u))<1e-6 else -1 if abs(p-math.ceil(l/tick(l)-1e-7)*tick(l))<1e-6 else 0

def indicators(prices,hi,lo):
    v=[]
    for p in reversed(prices):
        if not p:break
        v.append(p)
    v=v[::-1];n=len(v)
    if not n:return {}
    p=v[-1]
    out={'ma'+str(i):fmean(v[-i:]) for i in (5,10,20,60,120,240) if n>=i}
    if n>=20:
        a,b,c=out['ma5'],out['ma10'],out['ma20']
        out['maState']='多頭' if a>b>c else '空頭' if a<b<c else '交錯'
    if n>=21 and full(hi[-21:-1],20) and full(lo[-21:-1],20):
        out.update(hi20=max(hi[-21:-1]),lo20=min(lo[-21:-1]))
        out.update(high=p>out['hi20'],low=p<out['lo20'])
    if n>=15:
        diff=[b-a for a,b in zip(v,v[1:])]
        gain=fmean(max(0,x) for x in diff[:14]);loss=fmean(max(0,-x) for x in diff[:14])
        for x in diff[14:]:
            gain=(gain*13+max(0,x))/14;loss=(loss*13+max(0,-x))/14
        out['rsi']=ratio(gain,gain+loss)
    if n>=34:
        a=b=v[0];signal=0
        for x in v[1:]:
            a+=(x-a)*2/13;b+=(x-b)*2/27;signal+=((a-b)-signal)*.2
        out.update(dif=a-b,macd=signal,osc=a-b-signal)
    k=d=50;last=None
    h=hi[-n:];l=lo[-n:]
    for i in range(8,n):
        hs=h[i-8:i+1];ls=l[i-8:i+1]
        if None in hs or None in ls or max(hs)==min(ls):
            last=None;k=d=50;continue
        k=(2*k+100*(v[i]-min(ls))/(max(hs)-min(ls)))/3;d=(2*d+k)/3;last=(k,d)
    if last:out.update(k=k,d=d)
    return out

def periods(out,volume,amount,funds,counts):
    def sums(arr):return [tail(arr,n) for n in counts]
    out['turn']=sums(amount)
    out['vchange']=[]
    for n in counts:
        a,b=tail(volume,n),tail(volume[:-n],20)
        out['vchange'].append(change(a/n,b/20) if a is not None and b else None)
    for idx,key in enumerate(['flowF','flowI','flowNet']):
        out[key]=sums([None if not f else f[idx] if idx<2 else f[2] for f in funds])

def stock(c,bars,flows,margin,days,rights,shares,bench,listed):
    close=[];diff=[];vol=[];amount=[];hi=[];lo=[];adj=[];caps=[];ref=None;nextref=None
    for day,z in zip(days,bars):
        p,h,l,v,a,q,nxt=[None]*7;chg=None
        if z:
            p,chg,h,l,v,a,q,nxt=z
        if v==0 or not p:p=None
        ref=None
        if p:
            ref=rights.get(day,{}).get(c)
            if not ref and chg is not None:ref=round(p-chg,4)
            if not ref and nxt is not None:ref=nextref
            if ref and abs(p/ref-1)>.101:ref=None
        adj.append(ref)
        diff.append(change(p,ref))
        close.append(p);hi.append(h);lo.append(l);amount.append(a);vol.append(v)
        caps.append(p*q if p and q else None)
        nextref=nxt
    p=close[-1];a=amount[-1];v=vol[-1]
    if p and shares and not caps[-1]:caps[-1]=p*shares
    # Current shares are a disclosed proxy only for latest previous-session weighting.
    if len(close)>1 and close[-2] and shares and not caps[-2] and adj[-1] and abs(close[-2]-adj[-1])<.005:caps[-2]=close[-2]*shares
    ps=close[:];scale=1
    for i in range(len(days)-1,-1,-1):
        if ps[i]:ps[i]*=scale
        if hi[i]:hi[i]*=scale
        if lo[i]:lo[i]*=scale
        if i and close[i] and close[i-1]:
            if not adj[i]:
                ps[i-1]=hi[i-1]=lo[i-1]=None
            else:scale*=adj[i]/close[i-1]
    out=indicators(ps,hi,lo)
    # The watchlist needs a real prior close vs. its own moving average.
    # Work on the same adjusted price basis and do not bridge gaps.
    for window in (5,20):
        earlier=ps[-window-1:-1]
        if full(earlier,window) and out.get('ma'+str(window)) and p:
            out['cross'+str(window)]=earlier[-1]<=fmean(earlier) and p>out['ma'+str(window)]
    sizes=WINDOWS+[sum(t[:4]==days[-1][:4] for t in days)]
    rets=[ret(diff,n) for n in sizes]
    if days[0][:4]==days[-1][:4]:rets[-1]=None
    prev=tail(vol[-21:-1],20)
    out.update(price=p,chg=delta(p,ref),r=rets,rs=delta(rets[3],bench[3]),vol=v,amt=a,cap=caps[-1],w=caps[-2] if len(days)>1 else None,
               vr=v*20/prev if prev and v is not None else None,limit=limit(p,ref),last=next((t for t,x in reversed(list(zip(days,close))) if x),None))
    window=sum(t>str(dt.date.fromisoformat(days[-1])-dt.timedelta(days=364)) for t in days)
    if window<len(days) and full(ps[-window:],window) and full(hi[-window:],window) and full(lo[-window:],window) and p:
        out.update(h52=change(p,max(hi[-window:])),l52=change(p,min(lo[-window:])),new52=hi[-1]>max(hi[-window:-1]))
    if margin:out.update(margin=margin[0],short=margin[1])
    for j,key in enumerate(('f','i','dnet','net')):
        series=[(v[j] if j!=3 else sum(v)) if v else None for v in flows]
        if len(series)>1 and series[-1] is not None and series[-2] is not None:
            out[key+'Prev']=series[-2]
        out.update({key:series[-1],key+'5':tail(series,5),key+'20':tail(series,20),key+'Days':streak(series) if series[-1] is not None else None})
    periods(out,vol,amount,[[v[0],v[1],sum(v)] if v else None for v in flows],sizes)
    ma=[(1 if ps[i]>fmean(ps[i-19:i+1]) else 0) if i>=19 and full(ps[i-19:i+1],20) else None for i in range(len(days))]
    return out,(diff,vol,amount,ma,flows)

def rate(vals):
    return ratio(sum(v for v in vals if v is not None),sum(v is not None for v in vals))
def netfields(rows):
    vals=[(f,a,v) for f,a,v in rows if f is not None]
    out={'fn':len(vals)}
    for j,key in enumerate(('f','i','dnet','net')):
        def one(f):return f[j] if j<3 else sum(f)
        out[key]=total(one(f) for f,a,v in vals)
        out[key+'Amt']=total(one(f)*a/v for f,a,v in vals if v and a)
    return out
def weighted(values):
    v=[(x,w) for x,w in values if w and x is not None]
    if v:return sum(x*w for x,w in v)/sum(w for x,w in v)
def grade(rows):
    # Cross-sectional midpoint rank. Unobserved factors carry no weight.
    def factors(x):
        return [x.get('rs'),x.get('pp'),ratio(x.get('netAmt'),x['amt']),x.get('ma20'),x.get('width'),x.get('vr')]
    matrix={i:factors(r) for i,r in rows.items() if i!=0 and r.get('cnt')}
    for i,row in rows.items():
        if i not in matrix:continue
        scores=[]
        for j,v in enumerate(matrix[i]):
            a=[m[j] for m in matrix.values() if m[j] is not None]
            if v is None or len(a)<2:scores.append(None)
            else:scores.append(100*(sum(y<v for y in a)+(sum(y==v for y in a)-1)/2)/(len(a)-1))
        weight=sum(w for x,w in zip(scores,WEIGHTS) if x is not None)
        score=sum(x*w for x,w in zip(scores,WEIGHTS) if x is not None)/weight if weight else None
        row.update(parts=scores,complete=weight,score=score)
    for rank,i in enumerate(sorted((i for i in matrix if rows[i]['score'] is not None),key=lambda i:-rows[i]['score']),1):rows[i]['rank']=rank

def compute(book,days,index,history,flow,margin,rights,oldmaps=None):
    stocks=book['stocks'];last=len(days)-1;previous={}
    sizes=WINDOWS+[sum(t[:4]==days[-1][:4] for t in days)]
    bench=[change(index[-1],index[-n-1]) if n<len(days) else None for n in sizes]
    series={};members=defaultdict(list)
    for c,s in stocks.items():
        data,line=stock(c,[r.get(c) for r in history],[r.get(c) for r in flow],margin.get(c),days,rights,s['shares'],bench,s.get('listed'))
        s.update(data)
        if s['price']:s.pop('halt',None)
        series[c]=line;members[s['g']].append(c)
    for ids in [list(stocks),*members.values()]:
        good=sorted((c for c in ids if stocks[c]['cap']),key=lambda c:-stocks[c]['cap'])
        for n,c in enumerate(good):stocks[c]['capRank' if len(ids)==len(stocks) else 'groupRank']=n+1
    hist={g:[] for g in members};levels={g:100 for g in members};market=[]
    for j,day in enumerate(days):
        rowset={}
        ok=len(history[j])>=1750
        full_volume=ok and not any(z[0] and z[4] is None for z in history[j].values())
        roster=members
        if oldmaps and day in oldmaps:roster=oldmaps[day]
        for g,ids in roster.items():
            if g not in hist:continue
            values=[series[c] for c in ids if c in series] if ok else []
            moves=[v[0][j] for v in values if v[0][j] is not None]
            x={'amt':total(v[2][j] for v in values),'vol':total(v[1][j] for v in values),'cnt':len(moves),'pct':avg(moves),'up':sum(v>0 for v in moves) if moves else None,'down':sum(v<0 for v in moves) if moves else None,'ma20':rate([v[3][j] for v in values])}
            if not full_volume:x['amt']=x['vol']=None
            x['width']=ratio(x['up'],len(moves))
            if moves:levels[g]*=1+x['pct']/100
            x['idx']=levels[g] if moves else None
            x.update(netfields((v[4][j],v[2][j],v[1][j]) for v in values))
            if not full_volume:
                for key in ['fAmt','iAmt','dnetAmt','netAmt']:x[key]=None
            rowset[g]=x
        denom=total(x['amt'] for x in rowset.values())
        market.append(denom)
        for g,x in rowset.items():
            h=hist[g]
            x['share']=100*x['amt']/denom if denom and x['amt'] is not None else None
            x['pp']=delta(x['share'],h[-1]['share']) if h else None
            volumes=tail([v['vol'] for v in h[-20:]],20)
            x['vr']=20*x['vol']/volumes if volumes and x['vol'] is not None else None
            x['rs']=delta(ret([v['pct'] for v in h[-19:]]+[x['pct']],20),change(index[j],index[j-20])) if j>=20 else None
            x['mom']=delta(x['rs'],h[-5]['rs']) if j>=5 else None
            h.append(x)
        grade(rowset)
    ranks={}
    for g,ids in members.items():
        h=hist[g];x=h[-1].copy()
        ss=[stocks[c] for c in ids]
        v=[[s['r'][i] for s in ss if s['r'][i] is not None] for i in range(6)]
        x.update(n=len(ss),cap=total(s['cap'] for s in ss),r=[avg(a) for a in v],median=[median(a) if a else None for a in v],
                 weighted=[weighted((s['r'][i],s['w']) for s in ss) for i in range(6)],sample=[len(a) for a in v],
                 upL=sum(s.get('limit')==1 for s in ss) if x['cnt'] else None,downL=sum(s.get('limit')==-1 for s in ss) if x['cnt'] else None)
        for m in ('ma5','ma20','ma60'):x[m]=rate([s['price']>s[m] for s in ss if s.get(m)])
        for k in ('f','i','net'):x[k+'Days']=streak([r[k] for r in h]) if x[k] is not None else None
        if len(h)>1:
            x.update(yesterday=h[-2].get('score'),ds=delta(x.get('score'),h[-2].get('score')),dr=delta(h[-2].get('rank'),x.get('rank')))
            x['streak']=streak([delta(b.get('score'),a.get('score')) for a,b in zip(h,h[1:])]) if x['ds'] is not None else None
        periods(x,[r.get('vol') for r in h],[r.get('amt') for r in h],[[r.get('f'),r.get('i'),r.get('net')] for r in h],sizes)
        ranks[g]=x
    if not math.isclose(math.fsum(x['share'] for x in ranks.values() if x['share'] is not None),100,abs_tol=1e-8):raise ValueError('invalid market denominator')
    return dict(days=days,index=index,bench=bench,market=market,history=hist,ranks=ranks)
def links(stats,us):
    days=stats['days'];raw=load(ARC/'us.json',{})
    for c,item in us.items():
        dates=sorted(raw.get(c,{}))
        item['corr']={}
        for g in item['ids']:
            if g not in stats['history']:continue
            observations=[]
            for j,d in enumerate(days):
                if not j:continue
                a=[u for u in dates if days[j-1]<=u<d]
                v=stats['history'][g][j]['pct']
                if a and v is not None:observations.append((raw[c][a[-1]][1],v))
            if len(observations)>=30:
                try:item['corr'][g]=[len(observations[-60:]),correlation(*zip(*observations[-60:]))]
                except ValueError:pass
def tidy(obj):
    if isinstance(obj,float):return round(obj,5) if math.isfinite(obj) else None
    if isinstance(obj,list):return [tidy(a) for a in obj]
    if isinstance(obj,dict):return {k:tidy(v) for k,v in obj.items() if v is not None}
    return obj
