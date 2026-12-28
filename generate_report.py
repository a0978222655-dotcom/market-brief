"""Free public-data MVP. Fail closed on absent dates/fields; never fabricate prices."""
import datetime as dt, json, pathlib, re, time, html
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import requests
import functools, math, csv, io, threading
from urllib.parse import quote
ROOT=pathlib.Path(__file__).resolve().parent
REPORTS=ROOT/'reports'; REPORTS.mkdir(exist_ok=True)
NOW=dt.datetime.now(ZoneInfo('Asia/Taipei')); DATE=NOW.date().isoformat()
TW='https://www.twse.com.tw/rwd/zh'; OTC='https://www.tpex.org.tw/openapi/v1'; TA='https://openapi.taifex.com.tw/v1'
US={'MU':'美光','ANT':'Anthropic','SKHY':'SK hynix','SNDK':'SanDisk','NVDA':'NVIDIA','LITE':'Lumentum','META':'Meta','INTC':'Intel','GOOGL':'Alphabet','AVGO':'Broadcom','AMZN':'Amazon','AMD':'AMD','AAPL':'Apple'}
IDX={'^DJI':'道瓊','^IXIC':'NASDAQ','^GSPC':'S&P 500','^SOX':'費半','TSM':'台積電 ADR'}
LINKS={'tw':'https://www.twse.com.tw/zh/trading/historical/mi-index.html','otc':'https://www.tpex.org.tw/openapi/','ta':'https://www.taifex.com.tw/cht/3/futDailyMarketReport','etf':'https://www.ezmoney.com.tw/ETF/Transaction/PCF','fed':'https://www.federalreserve.gov/newsevents/pressreleases.htm','bls':'https://www.bls.gov/bls/newsrels.htm'}
OTC_LOCK=threading.Lock()
# Leave time for validating, saving and deploying the successful sources if another stalls.
COLLECT_UNTIL=None
def request_timeout(connect,read):
    if COLLECT_UNTIL is None:return (connect,read)
    left=COLLECT_UNTIL-time.monotonic()
    if left<connect+1:raise TimeoutError('collection deadline reached')
    return (connect,min(read,left-connect))

def get(url,params=None):
    if 'www.tpex.org.tw' in url:
        with OTC_LOCK:
            request_timeout(1,1)
            time.sleep(0.65)
            return fetch(url,params)
    return fetch(url,params)
def fetch(url,params=None):
    for attempt in range(2):
        try:
            r=requests.get(url,params=params,headers={'User-Agent':'MarketBriefResearch/1.0','Accept':'application/json, text/xml, */*'},timeout=request_timeout(6,30 if "tpex.org.tw" in url else 17));r.raise_for_status();return r
        except requests.RequestException as error:
            if error.response is not None and 400<=error.response.status_code<500:raise
            if attempt==1:raise
            time.sleep(2)
def num(v):
    v=re.sub(r'<[^>]+>','',html.unescape(str(v))).strip().replace(',','').replace('−','-').replace(' ','')
    if not re.fullmatch(r'[+-]?\d+(\.\d+)?',v):raise ValueError('invalid number '+v[:30])
    return float(v)
def signed(v):return f'{v:+,.2f}'
def fmt(v):return f'{v:,.2f}'
def dateparse(x):
    s=str(x).strip();m=re.search(r'(\d{3,4})[年/.-](\d{1,2})[月/.-](\d{1,2})',s)
    if m:y,mo,d=map(int,m.groups());y+=1911 if y<1911 else 0;return dt.date(y,mo,d).isoformat()
    if re.fullmatch(r'\d{7,8}',s):y=int(s[:-4]);y+=1911 if y<1911 else 0;return dt.date(y,int(s[-4:-2]),int(s[-2:])).isoformat()
    match=re.search(r'Date\((-?\d{12,13})',s)
    if match:return dt.datetime.fromtimestamp(int(match[1])/1000,ZoneInfo('Asia/Taipei')).date().isoformat()
    raise ValueError('missing date '+s[:30])
def table(title,cols,rows):return {'title':title,'columns':cols,'rows':rows}
def sec(summary,tables=(),notes=(),sources=(),status='partial'):
    return {'status':status,'summary':summary,'tables':list(tables),'notes':list(notes),'sources':[{'title':t,'url':u} for t,u in sources]}
def attempt(fn,*a):
    try:return fn(*a)
    except Exception as e:print(fn.__name__,type(e).__name__,str(e)[:140],flush=True);return None
def twreport(path,d,**params):
    p={'date':d.replace('-',''),'response':'json',**params}
    x=get(TW+path,p).json()
    if x.get('stat')!='OK':raise ValueError('no official report')
    if dateparse(x.get('date',x.get('title','')))!=d:raise ValueError('date mismatch')
    return x
@functools.lru_cache(None)
def twday(d):return twreport('/afterTrading/MI_INDEX',d,type='ALLBUT0999')
def daypair():
    found=[]
    for i in range(1,12):
        d=(NOW.date()-dt.timedelta(days=i))
        if d.weekday()>=5:continue
        x=attempt(twday,d.isoformat())
        if not x and not found and i>5:break
        if x:found.append((d.isoformat(),x))
        if len(found)==2:break
    return found
def tabs(x):return x.get('tables',[x])
def fields(t):return [str(f).replace(' ','') for f in t.get('fields',[])]
def findtable(x,required):
    for t in tabs(x):
        if all(any(k in f for f in fields(t)) for k in required):return t
    raise ValueError('table schema not matched: '+str(required))
def col(t,key):return next(i for i,f in enumerate(fields(t)) if key in f)
def byrow(t,k):return next(r for r in t['data'] if k in str(r[0]))
def dictget(r,*keys):
    for k in keys:
        if k in r and r[k] not in ('',None):return r[k]
    raise KeyError(keys)
@functools.lru_cache(None)
def records(url):
    x=get(url).json()
    if not isinstance(x,list) or not x:raise ValueError('empty records')
    return x
def twstock(x):
    t=findtable(x,['證券代號','收盤價','成交股數']);out={}
    for r in t['data']:
        try:
            c=str(r[col(t,'證券代號')]).strip();p=num(r[col(t,'收盤價')]);chg=num(r[col(t,'漲跌價差')]);sgn=re.sub('<[^>]+>','',html.unescape(str(r[col(t,'漲跌(+/-)')]))).strip();chg=abs(chg)*(-1 if '-' in sgn else 1) if chg else 0
            out[c]=(str(r[col(t,'證券名稱')]),p,chg,num(r[col(t,'成交股數')]))
        except (ValueError,KeyError,IndexError,StopIteration):continue
    return out
def exact_col(t,predicate):
    indices=[i for i,f in enumerate(fields(t)) if predicate(f)]
    if len(indices)!=1:raise ValueError('ambiguous official field')
    return indices[0]
def rank_tw(d,allowed):
    x=twreport('/fund/T86',d,selectType='ALLBUT0999');t=findtable(x,['證券代號','三大法人買賣超股數'])
    fi=exact_col(t,lambda f:'外陸資' in f and '買賣超股數' in f and '不含' in f)
    ti=exact_col(t,lambda f:'投信' in f and '買賣超股數' in f)
    ai=col(t,'三大法人買賣超股數');out=[]
    for r in t['data']:
        c=str(r[col(t,'證券代號')]).strip()
        if c in allowed:out.append((c,str(r[col(t,'證券名稱')]).strip(),num(r[ai]),num(r[fi]),num(r[ti])))
    if len(out)<300:raise ValueError('listed detail incomplete')
    return out
def ranking(pair):
    if not pair:return sec('無上市交易日',status='missing')
    d=pair[0][0];tables=[];notes=[]
    for m,fn in [('上市',rank_tw),('上櫃',rank_otc)]:
        allowed=attempt(company_codes,m)
        rows=(attempt(fn,d,allowed) or []) if allowed else []
        if not rows:notes.append(m+'原始資料讀取失敗，未以其他日期取代');continue
        for i,g in enumerate(['三大法人合計','外資','投信'],2):
            for direction in ['買超','賣超']:
                top=sorted((r for r in rows if (r[i]>0 if direction=='買超' else r[i]<0)),key=lambda r:(-r[i] if direction=='買超' else r[i],r[0]))[:3]
                t=table(m+direction+'前三',['名次','股票','淨買賣超（張）'],[[n+1,c+' '+name,f'{r[i]/1000:+,.3f}'.rstrip('0').rstrip('.')] for n,r in enumerate(top) for c,name in [r[:2]]]);t['group']=g;tables.append(t)
    complete=len(tables)==12 and all(len(t['rows'])==3 for t in tables)
    return sec(d+' 法人個股淨買賣超；外資不含外資自營商，1張=1000股。',tables,notes,[('TWSE T86','https://www.twse.com.tw/zh/trading/foreign/t86.html'),('TPEx 法人日報','https://www.tpex.org.tw/zh-tw/mainboard/trading/major-institutional/3itrade/day.html')],'ok' if complete else 'partial' if tables else 'missing')
def institution(pair):
    if not pair:return sec('無上市交易日',status='missing')
    d=pair[0][0]
    def fetch():
        x=get(TW+'/fund/BFI82U',{'dayDate':d.replace('-',''),'type':'day','response':'json'}).json()
        if x.get('stat')!='OK' or dateparse(x.get('date',x.get('title','')))!=d:raise ValueError('date mismatch')
        t=findtable(x,['買賣差額']);rows={str(r[0]):num(r[col(t,'買賣差額')]) for r in t['data']};f=next(v for k,v in rows.items() if '外資及陸資' in k and '不含' in k);tr=next(v for k,v in rows.items() if '投信' in k);dealer=sum(v for k,v in rows.items() if '自營商' in k and '外資' not in k);total=next(v for k,v in rows.items() if '合計' in k)
        if abs(f+tr+dealer-total)>1:raise ValueError('sum mismatch')
        return [[k,signed(v/1e8),'待取得','待取得',v] for k,v in [('外資',f),('投信',tr),('自營商',dealer),('合計',total)]]
    rows=attempt(fetch) or []
    return sec(d+' 法人買賣金額',[table('億元',['法人','上市','上櫃','合計'],rows)],[],[('TWSE BFI82U','https://www.twse.com.tw/fund/BFI82U?response=html'),('TPEx','https://www.tpex.org.tw/zh-tw/mainboard/trading/major-institutional/summary/day.html')], 'partial' if rows else 'missing')
def margin(pair):
    if not pair:return sec('無上市交易日',status='missing')
    d=pair[0][0]
    def fetch():
        x=twreport('/marginTrading/MI_MARGN',d,selectType='MS');t=findtable(x,['前日餘額','今日餘額']);r=byrow(t,'融資金額')
        if '仟元' not in str(r[0]) and '千元' not in str(r[0]):raise ValueError('unknown amount unit')
        a=num(r[col(t,'前日餘額')])/1e5;b=num(r[col(t,'今日餘額')])/1e5;return [['上市',fmt(a),fmt(b),signed(b-a)]]
    rows=attempt(fetch) or []
    return sec(d+' 融資金額',[table('億元',['市場','前日餘額','今日餘額','增減'],rows)],[],[('TWSE MI_MARGN','https://www.twse.com.tw/exchangeReport/MI_MARGN?response=html&selectType=MS'),('TPEx',LINKS['otc'])], 'partial' if rows else 'missing')
US_RELATED={
'MU':'2408 南亞科、2344 華邦電、8299 群聯、3260 威剛（記憶體產業）',
'ANT':'2382 廣達、6669 緯穎、3231 緯創（AI伺服器產業）',
'SNDK':'8299 群聯、3260 威剛、8271 宇瞻（NAND及SSD）',
'NVDA':'2330 台積電、2317 鴻海、2382 廣達、3231 緯創（AI晶片與伺服器）',
'LITE':'3081 聯亞、4979 華星光、3363 上詮（光通訊產業）',
'META':'2382 廣達、6669 緯穎、3231 緯創（雲端伺服器產業）',
'INTC':'2330 台積電、3037 欣興（晶圓代工及載板產業）',
'GOOGL':'2330 台積電、2345 智邦、6669 緯穎（雲端基礎建設）',
'AVGO':'2330 台積電、2345 智邦；3443 創意、3661 世芯-KY、2454 聯發科（ASIC同題材）',
'AMZN':'6669 緯穎、2382 廣達、3231 緯創（雲端伺服器產業）',
'AMD':'2330 台積電、2376 技嘉、3231 緯創（晶片及伺服器產業）',
'AAPL':'2317 鴻海、3008 大立光、4938 和碩（消費電子產業）',
'SKHY':'2408 南亞科、2344 華邦電、8299 群聯（記憶體產業）'}

def prior_workday(d):
    d-=dt.timedelta(days=1)
    while d.weekday()>4:d-=dt.timedelta(days=1)
    return d.isoformat()

def checked(url,d,minimum=1):
    rows=records(url)
    if len(rows)<minimum or any(dateparse(r['Date'])!=d for r in rows):
        raise ValueError('Incomplete or stale '+url.rsplit('/',1)[-1])
    return rows

@functools.lru_cache(None)
def roster(m):
    url='https://openapi.twse.com.tw/v1/opendata/t187ap03_L' if m=='上市' else OTC+'/mopsfin_t187ap03_O'
    out={}
    for r in records(url):
        c=str(dictget(r,'公司代號','SecuritiesCompanyCode','CompanyCode')).strip()
        cat=str(dictget(r,'產業別','Industry','IndustryCode','SecuritiesIndustryCode')).strip()
        if re.fullmatch(r'[1-9]\d{3}',c):out[c]=cat
    if len(out)<450:raise ValueError('incomplete stock list')
    return out

def company_codes(m):
    return {c for c,cat in roster(m).items() if cat not in ('17','金融保險業','金融業','證券期貨業','保險業') and not re.search('金融|保險|證券|期貨|銀行',cat)}

def rank_api(d,allowed):
    out=[]
    for r in checked(OTC+'/tpex_3insti_daily_trading',d,300):
        c=r['SecuritiesCompanyCode'].strip()
        if c not in allowed:continue
        f=next(num(v) for k,v in r.items() if 'Foreign Dealers excluded' in k and k.endswith('Difference'))
        trust=num(r['SecuritiesInvestmentTrustCompanies-Difference'])
        out.append((c,r['CompanyName'].strip(),num(r['TotalDifference']),f,trust))
    if len(out)<300:raise ValueError('OTC detail incomplete')
    return out

def rank_otc(d,allowed):
    try:
        return rank_api(d,allowed)
    except Exception as e:
        print('retrying OTC detail from dated report',type(e).__name__)
    day=dt.date.fromisoformat(d)
    x=get('https://www.tpex.org.tw/web/stock/3insti/daily_trade/3itrade_hedge_result.php',{'l':'zh-tw','o':'json','se':'EW','t':'D','d':f'{day.year-1911}/{day.month:02d}/{day.day:02d}'}).json()
    t=x['tables'][0]
    if dateparse(t.get('date') or x.get('date'))!=d:raise ValueError('wrong OTC detail date')
    out=[]
    for r in t['data']:
        if len(r)!=24:raise ValueError('OTC detail schema changed')
        c=r[0].strip()
        if c not in allowed:continue
        f,trust,dealer,total=map(num,(r[4],r[13],r[22],r[23]))
        if f+trust+dealer!=total:raise ValueError('OTC share arithmetic')
        out.append((c,r[1].strip(),total,f,trust))
    if len(out)<300:raise ValueError('OTC detail incomplete')
    return out

def otc_top_three(d,names):
    try:
        rows=checked(OTC+'/tpex_mainboard_daily_close_quotes',d,400)
        data=[(num(r['TradingShares']),r['SecuritiesCompanyCode'],r['CompanyName']) for r in rows if r['SecuritiesCompanyCode'] in names]
        return volume_table('上櫃',data)
    except Exception as e:
        print('checking same-session OTC totals before using the dated report',type(e).__name__)
        for sections in archived_sections(d):
            prior=sections.get('breadth',{})
            if prior.get('status')!='ok' or d not in prior.get('summary',''):continue
            for t in prior.get('tables',[]):
                if t.get('basis')!='dated' and t.get('title')=='上櫃成交量前三' and t.get('columns')==['名次','代號','名稱','張數'] and len(t['rows'])==3:
                    if all(r[1] in names and num(r[3])>0 for r in t['rows']):
                        # The fallback report has a different volume definition.
                        return t
    x=get('https://www.tpex.org.tw/www/zh-tw/afterTrading/otc',{'date':d.replace('-','/'),'type':'EW','response':'json'}).json()
    t=x['tables'][0]
    if dateparse(t.get('date') or x.get('date'))!=d:raise ValueError('wrong volume date')
    c,n,v=col(t,'代號'),col(t,'名稱'),col(t,'成交股數')
    rows=[(num(r[v]),r[c].strip(),r[n].strip()) for r in t['data'] if r[c].strip() in names]
    result=volume_table('上櫃',rows)
    result['basis']='dated'
    return result

def watchlist(rank,d):
    tabs=[t for t in rank['tables'] if t.get('group')=='三大法人合計' and '買超' in t['title']]
    if len(tabs)!=2 or any(len(t['rows'])!=3 for t in tabs):return None
    data=sorted([(num(r[2]),r[1],t['title'][:2]) for t in tabs for r in t['rows']],reverse=True)
    return sec(d+' 上市、上櫃三大法人各買超前三名中，依淨買超張數取前五名。僅供觀察。',
               [table('法人買超觀察',['市場','股票','淨買超（張）'],[[m,n,f'{v:,.3f}'.rstrip('0').rstrip('.')] for v,n,m in data[:5]])],status='ok')

def volumes(label,today,previous):
    return [label,fmt(today),fmt(previous),signed(today-previous),signed((today/previous-1)*100)+'%' if previous else '—']

def chart(sym):
    best=None
    for host in ('query1','query2'):
        try:
            url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+quote(sym,safe='')
            j=requests.get(url,params={'range':'10d' if host=='query1' else '1mo','interval':'1d','includePrePost':'false'},
                           headers={'User-Agent':'MarketBriefResearch/2.0'},timeout=request_timeout(4,10)).json()['chart']['result'][0]
            meta=j['meta']
            if meta['symbol']!=sym or meta['exchangeTimezoneName']!='America/New_York':raise ValueError('wrong instrument')
            if sym in US or sym=='TSM':
                if meta.get('currency')!='USD' or meta.get('instrumentType')!='EQUITY':raise ValueError('wrong listing')
            if sym in ('ANT','SKHY') and ('anthropic' if sym=='ANT' else 'hynix') not in (meta.get('longName','')+' '+meta.get('shortName','')).lower():
                raise ValueError('company mismatch')
            raw=j['indicators']['quote'][0]
            vals=[]
            for i,ts in enumerate(j['timestamp']):
                day=dt.datetime.fromtimestamp(ts,ZoneInfo('America/New_York')).date()
                if day>=NOW.date() or raw['close'][i] is None:continue
                price=round(float(raw['close'][i]),2)
                if not math.isfinite(price) or price<=0:raise ValueError('invalid close')
                vals.append((day.isoformat(),price,raw.get('volume',[None]*len(j['timestamp']))[i]))
            sessions={v[0]:v for v in vals}
            ts=meta.get('regularMarketTime')
            if ts and meta.get('regularMarketPrice'):
                last=dt.datetime.fromtimestamp(ts,ZoneInfo('America/New_York'))
                day=last.date().isoformat()
                if last.hour>=16 and day<DATE and day not in sessions:
                    sessions[day]=(day,round(float(meta['regularMarketPrice']),2),meta.get('regularMarketVolume'))
            vals=sorted(sessions.values())
            if len(vals)>=2:
                if not best or best[-1][0]<vals[-1][0]:best=vals[-2:]
                if best[-1][0]>=prior_workday(NOW.date()):return best
                print('waiting on newest quote',sym,host,best[-1][0])

        except Exception as e:print('quote',sym,host,type(e).__name__,str(e)[:50])
    return best

def fred_sox(d):
    src=get('https://fred.stlouisfed.org/graph/fredgraph.csv',{'id':'NASDAQSOX','cosd':(NOW.date()-dt.timedelta(days=20)).isoformat()})
    rows=[(r.get('observation_date') or r.get('DATE'),num(r['NASDAQSOX']),None) for r in csv.DictReader(io.StringIO(src.text)) if r.get('NASDAQSOX') not in ('',None,'.')]
    if len(rows)>1 and rows[-1][0]==d:return rows[-2:]

def us_data():
    symbols=[*IDX,*US]
    with ThreadPoolExecutor(4) as pool:
        q=dict(zip(symbols,pool.map(chart,symbols)))
    anchor=max((q[s][-1][0] for s in ('^DJI','^IXIC','^GSPC','TSM','AAPL','NVDA') if q.get(s)),default=None)
    if not anchor or (NOW.date()-dt.date.fromisoformat(anchor)).days>5:return {},None
    if not q.get('^SOX') or q['^SOX'][-1][0]!=anchor:q['^SOX']=attempt(fred_sox,anchor)
    return {s:v for s,v in q.items() if v and v[-1][0]==anchor and v[0][0]<anchor},anchor

def quote_values(pair):
    (_,prev,_),(_,price,_)=pair
    return [fmt(price),signed(price-prev),signed((price/prev-1)*100)+'%']

def stocks(q,day):
    rows=[];notes=[]
    for s,name in US.items():
        if s not in q:continue
        rows.append([s,name,*quote_values(q[s]),day])
    if not rows:return None
    absent=[s for s in US if s not in q]
    if absent:notes.append('未取得同日收盤：'+'、'.join(absent))
    notes.append('ANT 依既有追蹤代碼對應 Anthropic，與 Arista Networks（ANET）分開。SKHY 採美國掛牌標的。')
    result=sec(day+f' 美股正常盤收盤 {len(rows)}/{len(US)} 檔。',[table('美股收盤',['代號','名稱','收盤（USD）','漲跌','漲跌幅','交易日'],rows)],notes,[('Yahoo Finance','https://finance.yahoo.com/')])
    result['movers']={}
    if not absent:
        for key,fn,sign in [('gainer',max,1),('loser',min,-1)]:
            r=fn(rows,key=lambda r:num(r[4][:-1]))
            if sign*num(r[4][:-1])>0:
                result['movers'][key]={'symbol':r[0],'name':r[1],'date':day,'close':r[2],'pct':r[4],'reason':'個股當日消息待查核。','related':US_RELATED[r[0]]}
            else:notes.append('清單當日無'+('上漲' if sign>0 else '下跌')+'個股。')
    result['notes']=notes
    return result

def tw_quotes(pair):
    out=[];vol=[];stats=[];shares=[]
    for d,x in pair:
        t=findtable(x,['收盤指數','漲跌點數','漲跌百分比'])
        r=byrow(t,'發行量加權股價指數')
        sign=-1 if '-' in re.sub('<[^>]+>','',str(r[col(t,'漲跌(+/-)')])) else 1
        p=twstock(x)
        if not out:
            out.append(['加權',d,fmt(num(r[col(t,'收盤指數')])),signed(sign*abs(num(r[col(t,'漲跌點數')]))),signed(sign*abs(num(r[col(t,'漲跌百分比')])))+'%'])
            if '2330' in p:
                _,price,chg,_=p['2330']
                out.append(['台積電',d,fmt(price),signed(chg),signed(chg/(price-chg)*100)+'%'])
        if '2330' in p:shares.append(p['2330'][3]/1000)
        t=findtable(x,['成交統計','成交金額','成交股數'])
        r=byrow(t,'總計')
        stats.append((num(r[col(t,'成交金額')])/1e8,num(r[col(t,'成交股數')])/1000))
    if len(stats)==2:
        for i,name in enumerate(['上市成交金額（億元）','上市成交量（張）']):vol.append(volumes(name,stats[0][i],stats[1][i]))
    if len(shares)==2:vol.append(volumes('台積電成交量（張）',*shares))
    return out,vol


def archived_sections(day):
    # Match the underlying trading day, never just the report filename.
    for path in sorted(REPORTS.glob('????-??-??.json'),reverse=True):
        if path.stem>DATE:continue
        if path.stem<=day:break
        try:
            report=json.loads(path.read_text())
            sections=report['sections']
            if report['date']==path.stem and reference_day(sections.get('market',{}),['加權','台積電'])==day:
                yield sections
        except (OSError,ValueError,KeyError,TypeError):
            print('invalid archive',path.name,flush=True)

def archived_night(day):
    for sections in archived_sections(day):
        market=sections['market']
        q=next((r for t in market['tables'] if t['columns'][:5]==['名稱','交易日','收盤','漲跌','漲跌幅']
                for r in t['rows'] if r[:2]==['台指期夜盤',night_label(day)]),None)
        v=next((r for t in market['tables'] if t['columns'][1:2]==['數值']
                for r in t['rows'] if r[0]=='台指期夜盤近月（口）'),None)
        if q and v:
            try:
                check_night(num(q[2]),num(q[3]),num(q[4].rstrip('%')),num(v[1]))
                return q,num(v[1]),market.get('tx_contract','')
            except (ValueError,IndexError,TypeError,AttributeError):continue

def check_night(close,change,pct,volume):
    if close<=0 or close<=change or volume<=0 or not float(volume).is_integer():
        raise ValueError('invalid TX price or volume')
    if abs(change/(close-change)*100-pct)>.03:raise ValueError('TX change mismatch')

def parse_night(content,session_day):
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(content,'html.parser',from_encoding='utf-8')
    body=re.sub(r'\s+','',''.join(soup.stripped_strings))
    # The report date may be several days later than the actual trading session.
    if not re.search(session_day.replace('-','/')+r'.{0,32}盤後交易時段行情表',body):
        raise ValueError('TX night unavailable '+session_day)
    rows=[]
    for tr in soup.select('tr'):
        a=[t.get_text(strip=True).replace(',','').replace('−','-').strip('▲▼%△▽') for t in tr.find_all('td',recursive=False)]
        if len(a)>=10 and a[0]=='TX' and re.fullmatch(r'\d{6}',a[1]):
            rows.append(a)
    a=min(rows,key=lambda r:r[1])
    close,change,pct,volume=map(num,a[5:9])
    check_night(close,change,pct,volume)
    return ['台指期夜盤',night_label(session_day),fmt(close),signed(change),signed(pct)+'%'],volume,a[1]

def futures(report_date,session_day):
    saved=archived_night(session_day)
    if saved:
        print('TX verified archive',session_day,flush=True)
        return saved
    # The exchange front page lists the actual night start even over long weekends.
    if report_date>=DATE:
        latest=attempt(lambda:parse_night(get(LINKS['ta']).content,session_day))
        if latest:return latest
    params={'marketCode':1,'commodity_id':'TX','queryType':2,'queryDate':report_date.replace('-','/')}
    return parse_night(get(LINKS['ta'],params).content,session_day)

def night_label(session_day):
    end=dt.date.fromisoformat(session_day)+dt.timedelta(days=1)
    return session_day+' 夜盤至 '+end.strftime('%m/%d')+' 05:00'

def futures_data(pair):
    if not pair:return [],[]
    d=pair[0][0]
    # Friday night normally belongs to Monday's exchange report.
    report_date=dt.date.fromisoformat(DATE)
    while report_date.weekday()>=5:report_date+=dt.timedelta(days=1)
    a=attempt(futures,report_date.isoformat(),d)
    if not a:return [['台指期夜盤',night_label(d),'待核','待核','待核']],[]
    vol=[]
    if len(pair)==2:
        b=attempt(futures,d,pair[1][0])
        if b:vol.append(volumes('台指期夜盤近月（口）',a[1],b[1]))
    if not vol:vol.append(['台指期夜盤近月（口）',fmt(a[1]),'待核','待核','待核'])
    return [a[0]],vol

def amounts(d):
    try:
        data=checked(OTC+'/tpex_3insti_summary',d,6)
        byname={r['Investor'].strip():num(r['Net']) for r in data}
    except Exception:
        day=dt.date.fromisoformat(d)
        roc=f'{day.year-1911}/{day.month:02d}/{day.day:02d}'
        t=get('https://www.tpex.org.tw/web/stock/3insti/3insti_summary/3itrdsum_result.php',{'l':'zh-tw','o':'json','t':'D','d':roc}).json()['tables'][0]
        if dateparse(t['date'])!=d or '上櫃股票' not in t['subtitle']:raise ValueError('wrong OTC date')
        byname={r[0].strip():num(r[3]) for r in t['data']}
    values=[next(v for k,v in byname.items() if k.startswith('外資及陸資') and '不含' in k),
            byname['投信'],byname['自營商合計'],next(v for k,v in byname.items() if '三大法人合計' in k)]
    if abs(sum(values[:3])-values[3])>1:raise ValueError('OTC amounts mismatch')
    return values

def inst_full(pair):
    result=institution(pair)
    if not pair:return result
    otc=attempt(amounts,pair[0][0])
    if otc:
        rows=result['tables'][0]['rows']
        if not rows:
            rows.extend([[k,'待核','待核','待核'] for k in ('外資','投信','自營商','合計')])
            result['status']='partial'
        for row,v in zip(rows,otc):
            row[2]=signed(v/1e8)
            if row[1]!='待核':row[3]=signed((row[4]+v)/1e8)
        if all(r[1]!='待核' for r in rows):result['status']='ok'
    for t in result.get('tables',[]):
        for row in t['rows']:del row[4:]
    return result

def tw_limits(x):
    t=findtable(x,['類型','股票'])
    def read(label):
        val=str(byrow(t,label)[col(t,'股票')]).replace(',','')
        return int(re.search(r'\((\d+)\)',val)[1])
    return [read('上漲(漲停)'),read('下跌(跌停)')]

def previous_limits(d):
    for file in sorted(REPORTS.glob('????-??-??.json'),reverse=True)[:14]:
        r=json.loads(file.read_text())
        sections=r['sections']
        if not any(d in row and '台積電' in row for t in sections.get('market',{}).get('tables',[]) for row in t['rows']):continue
        for t in sections.get('breadth',{}).get('tables',[]):
            if '漲停' in t['columns'] and '跌停' in t['columns']:
                for row in t['rows']:
                    if row[0]=='上櫃' and str(row[1]).isdigit() and str(row[2]).isdigit():return list(map(int,row[1:3]))

def most_active(m,pair):
    names=roster(m)
    if m=='上櫃':return otc_top_three(pair[0][0],names)
    return volume_table(m,[(p[3],c,p[0]) for c,p in twstock(pair[0][1]).items() if c in names])

def volume_table(m,data):
    if len(data)<400:raise ValueError('volume list incomplete')
    return table(m+'成交量前三',['名次','代號','名稱','張數'],[[i,c,n,fmt(v/1000)] for i,(v,c,n) in enumerate(sorted(data,reverse=True)[:3],1)])

def breadth_full(pair):
    d=pair[0][0]
    tw=attempt(tw_limits,pair[0][1])
    otc=attempt(checked,OTC+'/tpex_mainborad_highlight',d)
    ot=[int(otc[0][k]) for k in ('LimitUpCompanyNumbers','LimitDownCompanyNumbers')] if otc else None
    pt=po=None
    if len(pair)>1:pt=attempt(tw_limits,pair[1][1]);po=attempt(previous_limits,pair[1][0])
    rows=[]
    for m,a,b in [('上市',tw,pt),('上櫃',ot,po),('合計',[sum(z) for z in zip(tw,ot)] if tw and ot else None,[sum(z) for z in zip(pt,po)] if pt and po else None)]:
        if a:rows.append([m,*a,*([f'{i-j:+d}' for i,j in zip(a,b)] if b else ['待核','待核'])])
    ts=[table('漲跌停家數',['市場','漲停','跌停','漲停較前日','跌停較前日'],rows)]
    for m in ['上市','上櫃']:
        t=attempt(most_active,m,pair)
        if t:ts.append(t)
    notes=['上櫃成交量採櫃買中心指定日期行情，與全日彙總的統計範圍可能不同。'] if any(t.get('basis')=='dated' for t in ts) else []
    return sec(d+' 漲跌停及普通股成交量。',ts,notes,[('TWSE',LINKS['tw']),('TPEx',LINKS['otc'])],
               'ok' if len(ts)==3 and len(rows)==3 and pt and po else 'partial' if rows or len(ts)>1 else 'missing')


def otc_margin(d):
    data=get('https://www.tpex.org.tw/www/zh-tw/margin/balance',{'date':d.replace('-','/'),'response':'json'}).json()
    t=data['tables'][0]
    if dateparse(t['date'])!=d:raise ValueError('stale margin')
    row=next(r for r in t['summary'] if r[1].strip() in ('融資金(仟元)','融資金額(仟元)'))
    a,b=num(row[col(t,'前資餘額')]),num(row[fields(t).index('資餘額')])
    if a+num(row[3])-num(row[4])-num(row[5])!=b:raise ValueError('OTC margin sum')
    return a/1e5,b/1e5

def margin_full(pair):
    result=margin(pair)
    if not pair:return result
    vals=attempt(otc_margin,pair[0][0])
    if vals:
        rows=result['tables'][0]['rows']
        a,b=vals
        rows.append(['上櫃',fmt(a),fmt(b),signed(b-a)])
        result['status']='partial'
        if len(rows)==2:
            a+=num(rows[0][1]);b+=num(rows[0][2])
            rows.append(['合計',fmt(a),fmt(b),signed(b-a)])
            result['status']='ok'
    return result

NAMES=['DJI','NASDAQ','S&P 500','SOX','TSM ADR','台指期夜盤','加權','台積電']
def market_full(pair,q,usday,tx):
    quotes,vol=attempt(tw_quotes,pair) or ([],[])
    quotes.extend(tx[0]);vol.extend(tx[1])
    for sym,label in zip(IDX,NAMES):
        if sym not in q:continue
        quotes.append([label,usday,*quote_values(q[sym])])
        p,v=q[sym]
        if p[2] and v[2]:vol.append(volumes(label+' 成交量（股）',v[2],p[2]))
    if not quotes:return None
    notes=['台指期取近月夜盤最後成交價，成交量與前一夜盤比較。美股成交量依資料源可取得欄位列示，指數本身不一定提供成交量。']
    tables=[table('指數與個股',['名稱','交易日','收盤','漲跌','漲跌幅'],sorted(quotes,key=lambda r:NAMES.index(r[0]))),
            table('各市場量額比較',['項目','數值','前一交易日','較前日','變化率'],vol)]
    return sec('台股 '+(pair[0][0] if pair else '待核')+' · 美股 '+(usday or '待核')+' 常規交易收盤。',tables,notes,
               [('TWSE',LINKS['tw']),('TAIFEX',LINKS['ta']),('Yahoo Finance','https://finance.yahoo.com/'),('FRED','https://fred.stlouisfed.org/series/NASDAQSOX')])

def real(v):
    return v is not None and str(v).strip() not in ('','—','-') and not re.search('待|未取得|尚無|缺漏|暫無',str(v))

def rows_count(s):
    return sum(len(t['rows']) for t in s.get('tables',[]))
def merge(old,new,key):
    if not new or not rows_count(new):return old
    if old and old['status']=='ok' and new['status']!='ok' and key!='market':return old
    if old and old['status']=='ok' and key in ('us','themes','watch','etf'):return old
    if key=='us' and old and rows_count(old)>=rows_count(new) and old.get('movers'):return old
    if old and key=='us' and rows_count(old)>rows_count(new):return old
    if old and key=='etf':
        # A retry may supply the *other* fund. Compare both holdings dates first.
        old_pair=re.findall(r'\d{4}-\d{2}-\d{2}',old.get('summary',''))[:2]
        new_pair=re.findall(r'\d{4}-\d{2}-\d{2}',new.get('summary',''))[:2]
        if len(old_pair)!=2 or old_pair!=new_pair:old=None
    if old and key in ('market','ranking','margin','institution','breadth','etf'):
        def tid(t):
            if key=='market' and '收盤' in t['columns']:return 'quotes'
            if key in ('institution','margin'):return key
            if key=='etf':return next((s for s in FUNDS if s in t['title']),t['title'])
            return (t.get('group'),t['title'])
        for ot in old.get('tables',[]):
            if key=='market':
                ot={**ot,'rows':[r for r in ot['rows'] if not str(r[0]).startswith(('台指期日','台指期一般')) and r[0] not in ('TX','台指期')]}
            if not ot['rows']:continue
            nt=next((t for t in new['tables'] if tid(t)==tid(ot)),None)
            if not nt:
                if key=='market' and any('成交' in str(r[0]) for r in ot['rows']) and len(new['tables'][1]['rows'])>=5:continue
                new['tables'].append(ot);continue
            if key=='etf':continue
            if key=='ranking':
                if len(ot['rows'])>len(nt['rows']):nt.update(ot)
                continue
            for r in ot['rows']:
                row=next((v for v in nt['rows'] if v[0]==r[0]),None)
                if row is None:
                    if ot['columns']==nt['columns']:nt['rows'].append(r)
                    continue
                if key=='market' and tid(ot)=='quotes' and row[1]!=r[1]:continue
                for j,c in enumerate(nt['columns']):
                    if not real(row[j]) and c in ot['columns']:
                        value=r[ot['columns'].index(c)]
                        if real(value):row[j]=value
        for link in old.get('sources',[]):
            if link not in new['sources']:new['sources'].append(link)
    if key=='market':
        got={r[0] for r in new['tables'][0]['rows'] if all(map(real,r[2:5]))}
        missing=[n for n in NAMES if n not in got]
        if missing:new['notes'].append('缺少收盤：'+'、'.join(missing))
        items={r[0] for r in new['tables'][1]['rows'] if all(map(real,r[1:]))}
        required={'上市成交金額（億元）','上市成交量（張）','台積電成交量（張）','台指期夜盤近月（口）','TSM ADR 成交量（股）'}
        new['status']='ok' if not missing and required<=items else 'partial'
    if key=='etf':
        if all(any(symbol in t['title'] and t['rows'] for t in new['tables']) for symbol in FUNDS):
            new['status']='ok'
    if key=='ranking' and len(new['tables'])==12 and all(len(t['rows'])==3 for t in new['tables']):
        new['status']='ok';new['notes']=[]
    if key=='market':new['tables'][0]['rows'].sort(key=lambda r:NAMES.index(r[0]) if r[0] in NAMES else 100)
    return new

def reference_day(section,names):
    for t in section.get('tables',[]):
        for r in t['rows']:
            if r[0] in names and '交易日' in t['columns']:
                v=r[t['columns'].index('交易日')]
                if re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(v)):return v
    return ''


def prior_us(path,day):
    try:
        u=json.loads(path.read_text())['sections']['us']
        rows=[r for t in u['tables'] for r in t['rows'] if t['columns'][-1]=='交易日']
        if {r[0] for r in rows}==set(US) and all(r[-1]==day for r in rows) and u.get('movers'):
            return u
    except (ValueError,TypeError,KeyError,IndexError,OSError):return None

def publish(new,twday,usday):
    path=REPORTS/(DATE+'.json')
    old=json.loads(path.read_text()) if path.exists() else {'sections':{}}
    sections=old['sections']
    old_tw=reference_day(sections.get('market',{}),['加權','台積電'])
    old_us=reference_day(sections.get('market',{}),['DJI','NASDAQ','S&P 500'])
    if (twday and old_tw>twday) or (usday and old_us>usday):
        raise ValueError('refusing to publish older session')
    if not any(x and rows_count(x) for x in new.values()):raise ValueError('no verified data')
    if not old_tw and not old_us and not twday and not usday:raise ValueError('no verified trading day')
    notes={'watch':'等待兩市法人買超榜單。','themes':'新聞、財報及事件待晨間查核。','etf':'等待投信公布可核對的兩日持股明細。'}
    for k in ('market','ranking','institution','margin','breadth','etf','us','themes','watch'):
        incoming=new.get(k)
        if k=='watch' and twday:incoming=attempt(watchlist,sections['ranking'],twday)
        prev=sections.get(k)
        # Reuse validated tables across consecutive reports for the SAME session only.
        if not prev and twday and k in ('ranking','institution','margin','breadth'):
            prev=next((v for archive in archived_sections(twday)
                       if (v:=archive.get(k)) and v.get('status')=='ok' and twday in v.get('summary','') and rows_count(v)),None)
        if not prev and usday and k=='us':
            prev=next((v for path in sorted(REPORTS.glob('????-??-??.json'),reverse=True)[:10]
                       if usday<path.stem<DATE and (v:=prior_us(path,usday))),None)
        if k=='market' and prev and incoming and ((twday and old_tw and old_tw!=twday) or (usday and old_us and old_us!=usday)):
            prev=None
        if k=='us' and usday and old_us and old_us!=usday:prev=None
        if k not in ('market','us','themes') and twday and old_tw and old_tw!=twday:prev=None
        if k=='market' and prev and incoming and prev.get('status')=='ok' and old_tw and old_us and (not twday or old_tw==twday) and (not usday or old_us==usday):
            # A same-session rerun must not undo a reviewed close, source or holiday note.
            incoming=None
        val=merge(prev,incoming,k) or sec(notes.get(k,'來源待核對，稍後再更新。'),status='missing')
        if val!=prev:val['updated_at']=NOW.isoformat(timespec='seconds')
        print(k,val['status'],rows_count(val),flush=True)
        if val['status']!='ok':print('::warning::'+k+' '+val['status'])
        sections[k]=val
    output={'date':DATE,'generated_at':dt.datetime.now(ZoneInfo('Asia/Taipei')).isoformat(timespec='seconds'),'sections':sections}
    for section in sections.values():
        for t in section['tables']:
            if not all(len(r)==len(t['columns']) for r in t['rows']):raise ValueError(t['title']+' shape')
    serialized=json.dumps(output,ensure_ascii=False,allow_nan=False,indent=2)
    if not path.exists() or json.loads(path.read_text())['sections']!=sections:
        path.write_text(serialized+'\n')
    dates=sorted([p.stem for p in REPORTS.glob('????-??-??.json')],reverse=True)
    (REPORTS/'index.json').write_text(json.dumps({'dates':dates},separators=(',',':'))+'\n')

def main():
    global COLLECT_UNTIL
    COLLECT_UNTIL=time.monotonic()+240
    with ThreadPoolExecutor(7) as pool:
        usa=pool.submit(attempt,us_data)
        pair=daypair()
        d=pair[0][0] if pair else None
        print('TW sessions',[v[0] for v in pair])
        jobs={k:pool.submit(attempt,f,pair) for k,f in [('ranking',ranking),('institution',inst_full),('margin',margin_full),('breadth',breadth_full),('tx',futures_data),('etf',funds)] if pair}
        q,ud=usa.result() or ({},None)
        print('US session',ud,'missing',[s for s in [*IDX,*US] if s not in q])
        values={k:job.result() for k,job in jobs.items()}
        values['market']=market_full(pair,q,ud,values.pop('tx',None) or ([],[]))
        values['us']=stocks(q,ud)
        publish(values,d,ud)

FUNDS={'00981A':'49YTW','00403A':'63YTW'}


def equity_snapshot(payload,code,d):
    # The publisher includes separate asset details and subscription parameters.
    # Only use the dated ST equity portfolio, never the creation/redemption basket.
    if payload['fund']['sFundCode']!=code:raise ValueError('wrong fund')
    block=next(b for b in payload['asset'] if b['AssetCode']=='ST' and b['AssetName']=='股票')
    shares={}
    for r in block['Details']:
        if r['FundCode']!=code or dateparse(r['TranDate'])!=d or r['AssetCode']!='ST':raise ValueError('wrong snapshot date or asset')
        stock=r['DetailCode'].strip()
        v=num(r['Share'])
        if not stock or stock in shares or v<0 or not v.is_integer():raise ValueError('invalid shares')
        shares[stock]=(r['DetailName'].strip(),int(v))
    if len(shares)<10:raise ValueError('portfolio incomplete')
    return shares

def snapshot(session,code,postdate,day):
    dtp=dt.date.fromisoformat(postdate)
    data={'fundCode':code,'date':f'{dtp.year-1911}/{dtp.month:02d}/{dtp.day:02d}','specificDate':True}
    r=session.post('https://www.ezmoney.com.tw/ETF/Transaction/GetPCF',json=data,
                   headers={'Referer':LINKS['etf'],'X-Requested-With':'XMLHttpRequest'},timeout=request_timeout(5,18))
    r.raise_for_status()
    js=r.json()
    if not isinstance(js,dict) or not js.get('asset'):raise ValueError('no official holdings for '+code+' '+day)
    return equity_snapshot(js,code,day)

def fund_asof(session,code,day):
    # PCF is published for the next dealing day. A Saturday/holiday need not have its own file.
    start=dt.date.fromisoformat(day)
    candidates=[dt.date.fromisoformat(DATE)] if DATE>day else []
    candidates.extend(start+dt.timedelta(days=i) for i in range(1,15))
    tries=0
    for target in dict.fromkeys(candidates):
        if target.weekday()>=5:continue
        tries+=1
        try:
            data=snapshot(session,code,target.isoformat(),day)
            print('ETF',code,'posted',target,'holdings',day,'stocks',len(data),flush=True)
            return data
        except (ValueError,KeyError,StopIteration,TypeError,IndexError) as e:
            print('ETF',code,'skip',target,str(e)[:80],flush=True)
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code!=404:raise
        if tries>=4:break
    raise ValueError('no verified holdings for '+code+' '+day)

def fund_table(symbol,code,pair):
    d,prev=pair[0][0],pair[1][0]
    with requests.Session() as sess:
        sess.get(LINKS['etf'],timeout=request_timeout(5,15)).raise_for_status()
        a=fund_asof(sess,code,d)
        b=snapshot(sess,code,d,prev)
    rows=[]
    for c in sorted(set(a)|set(b)):
        n,v=a.get(c,('',0));n0,v0=b.get(c,('',0))
        if v==v0:continue
        action='新增' if not v0 else '出清' if not v else '加碼' if v>v0 else '減碼'
        rows.append([action,c+' '+(n or n0),f'{(v-v0)/1000:+,.3f}'.rstrip('0').rstrip('.')])
    rows.sort(key=lambda r:-num(r[2]))
    return table(symbol+' 持股異動',['異動','股票','張數'],rows or [['無異動','兩日持股股數相同','—']])

def funds(pair):
    if len(pair)<2:return None
    d,prev=pair[0][0],pair[1][0]
    tables=[]
    sources=[('統一投信資產明細',LINKS['etf'])]
    notes=['持股變化以股票股數計算，不使用申贖籃子或期貨名目本金。']
    for symbol,code in FUNDS.items():
        item=attempt(fund_table,symbol,code,pair)
        if not item:
            for archive in archived_sections(d):
                old=archive.get('etf',{})
                if re.findall(r'\d{4}-\d{2}-\d{2}',old.get('summary',''))[:2]!=[d,prev]:continue
                item=next((t for t in old.get('tables',[]) if symbol in t['title'] and t['rows']
                           and t['columns']==['異動','股票','張數']),None)
                if item:
                    for src in old.get('sources',[]):
                        ref=(src['title'],src['url'])
                        if ref not in sources:sources.append(ref)
                    print('ETF matched archive',symbol,d,prev)
                    break
        if item:tables.append(item)
    return sec(d+' 與 '+prev+' 兩日股票持股差額，非實際成交明細。',tables,notes,sources,
               'ok' if len(tables)==2 else 'partial' if tables else 'missing')

if __name__=='__main__':main()

