"""Point-in-time batch archive. No token needed and no per-security TW requests."""
import datetime as dt
import gzip, json, math, re, threading, time, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import subprocess

ROOT=Path(__file__).resolve().parents[1]
ARC=ROOT/'archive'/'sectors'
DATA=ROOT/'data'/'sectors'
TW='https://www.twse.com.tw/rwd/zh/'
TP='https://www.tpex.org.tw/'
OA='https://openapi.twse.com.tw/v1/'
OP=TP+'openapi/v1/'
TZ=ZoneInfo('Asia/Taipei')
NOW=dt.datetime.now(TZ)
TODAY=NOW.date()
STAMP=NOW.isoformat(timespec='minutes')
CODE=re.compile(r'[1-9][0-9]{3}')
errors=[]
locks={}
DEADLINE=time.monotonic()+455 if "build.py" in __import__("sys").argv[0] else float("inf")
def num(v):
    try:
        v=float(str(v).replace(',','').replace('−','-').strip())
        if math.isfinite(v):return int(v) if v.is_integer() else v
    except (TypeError,ValueError):pass
def date(v):
    s=re.sub('[^0-9]','',str(v))
    if len(s)==7:s=str(int(s[:3])+1911)+s[3:]
    return dt.date.fromisoformat(s).isoformat()
def load(p,default=None):
    if not p.exists():return default
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def save(p,x):
    if not x:raise ValueError('empty snapshot')
    p.parent.mkdir(parents=True,exist_ok=True)
    b=json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    if p.suffix=='.gz':b=gzip.compress(b,6,mtime=0)
    tmp=p.with_suffix('.tmp')
    tmp.write_bytes(b)
    tmp.replace(p)
def warn(key,e):
    why=key+' '+str(e)[:110]
    print('WARN',why,flush=True)
    errors.append(why)
def get(url,raw=False):
    host=url.split('/')[2]
    with locks.setdefault(host,threading.Lock()):
        for retry in range(2):
            if time.monotonic()>DEADLINE:raise TimeoutError("維持前次快照，等待下輪更新")
            time.sleep(.85 if not retry else 3)
            r=subprocess.run(['curl','-sSL','--max-time','52','--connect-timeout','7','--compressed','-A','MarketBriefResearch/2.0 (+https://github.com/a0978222655-dotcom/market-brief)','-w','%{http_code}',url],capture_output=True)
            body,status=r.stdout[:-3],r.stdout[-3:]
            if r.returncode==0 and status==b'200':
                try:return body.decode('utf-8-sig') if raw else json.loads(body.decode('utf-8-sig'))
                except ValueError:pass
            if status.startswith(b'4'):break
    raise ValueError('HTTP '+status.decode(errors='ignore')+' '+host+' '+str(r.returncode))
def addresses(d):
    s=d.replace('-','');slash=d.replace('-','/');roc=str(int(s[:4])-1911)+slash[4:]
    return {'L':TW+'afterTrading/MI_INDEX?date='+s+'&response=json&type=ALLBUT0999',
            'P':TP+'www/zh-tw/afterTrading/otc?date='+slash+'&type=EW&response=json',
            'O':TP+'www/zh-tw/afterTrading/dailyQuotes?date='+slash+'&type=EW&id=&response=json',
            'F':TW+'fund/T86?date='+s+'&response=json&selectType=ALLBUT0999',
            'G':TP+'web/stock/3insti/daily_trade/3itrade_hedge_result.php?l=zh-tw&o=json&se=EW&t=D&d='+roc,
            'M':TW+'marginTrading/MI_MARGN?date='+s+'&selectType=ALL&response=json',
            'N':TP+'www/zh-tw/margin/balance?date='+slash+'&response=json'}
def parse(a,k,d):
    if not isinstance(a,dict) or date(a.get('date') or a['tables'][0]['date'])!=d:raise ValueError('session mismatch')
    rows={}
    if k=='P':
        t=a['tables'][0]
        if date(t['date'])!=d or t['fields'][2].strip()!='收盤' or t['fields'][14].strip()!='發行股數':raise ValueError('OTC schema')
        for r in t['data']:
            c=r[0].strip()
            if CODE.fullmatch(c) and 'DR' not in r[1] and num(r[7]):
                rows[c]=[num(r[2]),num(r[3]),num(r[5]),num(r[6]),None,None,num(r[14]),None]
        if len(rows)<750:raise ValueError('OTC price fallback too small')
        return rows
    if k=='L':
        table=next(t for t in a['tables'] if '收盤價' in t.get('fields',[]) and '成交股數' in t['fields'])
        idx=next(num(r[1]) for t in a['tables'] for r in t.get('data',[]) if r[0]=='發行量加權股價指數')
        assert idx and idx>0
        rows['index']=idx
    else:table=a if k=='F' else a['tables'][int(k=='M')]
    fields=[s.strip() for s in table['fields']]
    column,expected={'O':(8,'成交股數'),'L':(8,'收盤價'),'F':(11,'自營商買賣超股數'),'G':(23,'三大法人買賣超股數合計'),'M':(6,'今日餘額'),'N':(6,'資餘額')}[k]
    if fields[column]!=expected:raise ValueError('schema change')
    if table.get('date') and date(table['date'])!=d:raise ValueError('wrong table date')
    for r in table['data']:
        c=str(r[0]).strip()
        if not CODE.fullmatch(c) or 'DR' in r[1]:continue
        if k in 'LO':
            if k=='L':
                p,h,l,v,a,diff=map(num,[r[8],r[6],r[7],r[2],r[4],r[10]])
                sign=re.sub('<.*?>','',r[9]).strip()
                diff=None if sign not in ('+','-','') or diff is None else (-diff if sign=='-' else diff)
                shares=nxt=None
            else:
                p,h,l,v,a,diff,shares,nxt=map(num,[r[2],r[5],r[6],r[8],r[9],r[3],r[15],r[16]])
            if p and (p<0 or (l and p<l) or (h and p>h)):continue
            rows[c]=[p,diff,h,l,v,a,shares,nxt]
        elif k in 'FG':
            f,i,j,total=map(num,[r[x] for x in ((4,10,11,18) if k=='F' else (4,13,22,23))])
            if None not in (f,i,j,total) and f+i+j==total:rows[c]=[f,i,j]
        else:
            v,w,y,z=map(num,[r[x] for x in ((5,6,11,12) if k=='M' else (2,6,10,14))])
            if None not in (v,w,y,z):rows[c]=[w-v,z-y]
    if len(rows)<{'L':950,'O':780,'F':650,'G':460,'M':450,'N':320}[k]:raise ValueError('row count '+str(len(rows)))
    return rows
def calendar(n=13):
    p=ARC/'sessions.json'
    days=load(p,{})
    end=TODAY if NOW.hour>=15 else TODAY-dt.timedelta(days=1)
    first=end.replace(day=1)
    for _ in range(n):
        if first.strftime('%Y-%m') not in days or _<2:
            try:
                a=get(TW+'TAIEX/MI_5MINS_HIST?date='+first.strftime('%Y%m%d')+'&response=json')
                val={date(r[0]):num(r[4]) for r in a['data'] if date(r[0])[:7]==str(first)[:7] and date(r[0])<=str(end) and num(r[4])}
                if val:days.setdefault(str(first)[:7],{}).update(val)
            except Exception as e:warn(str(first),e)
        first=(first-dt.timedelta(days=1)).replace(day=1)
    if days:save(p,days)
    return dict(sorted({d:v for m in days.values() for d,v in m.items() if d<=str(end)}.items(),reverse=True))
def archive(k,d):
    return ARC/d[:7]/(k+d+'.json.gz')
def batch(days,limit=600):
    until=time.monotonic()+limit
    def task(m):
        failures=0
        for n,(d,index) in enumerate(days.items()):
            for k in m:
                if time.monotonic()>until:return
                if (k in 'FG' and n>=64) or (k in 'MN' and n>1):continue
                p=archive(k,d)
                if p.exists():continue
                try:
                    val=parse(get(addresses(d)[k]),k,d)
                    if k=='L' and abs(index-val['index'])>.01:raise ValueError('index check')
                    save(p,val)
                    failures=0
                    if n<3 or n%10==0:print(k,d,len(val),flush=True)
                except Exception as e:
                    warn(k+d,e)
                    failures+=1
                    if k=='O' and n and not archive('P',d).exists():
                        try:save(archive('P',d),parse(get(addresses(d)['P']),'P',d))
                        except Exception as backup:warn('P'+d,backup)
                    if failures>=6:return
    with ThreadPoolExecutor(2) as ex:list(ex.map(task,['LFM','OGN']))
    print('sessions',len(days),'coverage',{k:sum(archive(k,d).exists() for d in days) for k in 'LOFGMN'})
if __name__=='__main__':
    days=calendar()
    if not days:raise RuntimeError('No verified market calendar')
    batch(days,int(os.getenv('RADAR_SECONDS','360')))
    save(ARC/'run.json',dict(at=STAMP,errors=errors[-25:]))
