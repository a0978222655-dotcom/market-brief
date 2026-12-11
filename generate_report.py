"""Free public-data MVP. Fail closed on absent dates/fields; never fabricate prices."""
import datetime as dt, json, pathlib, re, time, html, xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import requests
ROOT=pathlib.Path(__file__).resolve().parent
REPORTS=ROOT/'reports'; REPORTS.mkdir(exist_ok=True)
NOW=dt.datetime.now(ZoneInfo('Asia/Taipei')); DATE=NOW.date().isoformat()
TW='https://www.twse.com.tw/rwd/zh'; OTC='https://www.tpex.org.tw/openapi/v1'; TA='https://openapi.taifex.com.tw/v1'
US={'MU':'美光','ANT':'Anthropic','SKHY':'SK hynix','SNDK':'SanDisk','NVDA':'NVIDIA','LITE':'Lumentum','META':'Meta','INTC':'Intel','GOOGL':'Alphabet','AVGO':'Broadcom','AMZN':'Amazon','AMD':'AMD','AAPL':'Apple'}
IDX={'^DJI':'道瓊','^IXIC':'NASDAQ','^GSPC':'S&P 500','^SOX':'費半','TSM':'台積電 ADR'}
LINKS={'tw':'https://www.twse.com.tw/zh/trading/historical/mi-index.html','otc':'https://www.tpex.org.tw/openapi/','ta':'https://www.taifex.com.tw/cht/3/futDailyMarketReport','etf':'https://www.ezmoney.com.tw/ETF/Transaction/PCF','fed':'https://www.federalreserve.gov/newsevents/pressreleases.htm','bls':'https://www.bls.gov/bls/newsrels.htm'}
def get(url,params=None):
    for attempt in range(2):
        try:
            r=requests.get(url,params=params,headers={'User-Agent':'MarketBriefResearch/1.0','Accept':'application/json, text/xml, */*'},timeout=20);r.raise_for_status();return r
        except requests.RequestException:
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
    raise ValueError('missing date')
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
def twday(d):return twreport('/afterTrading/MI_INDEX',d,type='ALLBUT0999')
def daypair():
    found=[]
    for i in range(1,12):
        d=(NOW.date()-dt.timedelta(days=i))
        if d.weekday()>=5:continue
        x=attempt(twday,d.isoformat())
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
def records(url):
    x=get(url).json()
    if not isinstance(x,list) or not x:raise ValueError('empty records')
    return x
def yahoo_quotes():
    import yfinance as yf
    result={}
    for s in [*IDX,*US]:
        try:
            h=yf.Ticker(s).history(period='10d',interval='1d',auto_adjust=False,raise_errors=True)['Close'].dropna()
            h=h[h.index.date < NOW.astimezone(ZoneInfo('America/New_York')).date()] if NOW.astimezone(ZoneInfo('America/New_York')).hour<16 else h
            if len(h)<2:raise ValueError('insufficient closes')
            a,b=float(h.iloc[-2]),float(h.iloc[-1]);result[s]=(h.index[-1].date().isoformat(),b,b-a,(b/a-1)*100)
        except Exception as e:print('Yahoo',s,type(e).__name__,flush=True)
        time.sleep(.25)
    # FRED republishes Nasdaq's actual SOX price index. Use only matching completed session.
    def fred_sox():
        import csv,io
        start=(NOW.date()-dt.timedelta(days=15)).isoformat()
        csvtext=get('https://fred.stlouisfed.org/graph/fredgraph.csv',{'id':'NASDAQSOX','cosd':start}).text
        rows=[]
        for row in csv.DictReader(io.StringIO(csvtext)):
            try:
                d=dt.date.fromisoformat(row.get('observation_date') or row['DATE']);v=num(row['NASDAQSOX'])
                if d<NOW.astimezone(ZoneInfo('America/New_York')).date() or (d==NOW.astimezone(ZoneInfo('America/New_York')).date() and NOW.astimezone(ZoneInfo('America/New_York')).hour>=17):rows.append((d,v))
            except (ValueError,KeyError):continue
        rows.sort()
        if len(rows)<2:raise ValueError('FRED lacks two closes')
        d,v=rows[-1];prev=rows[-2][1]
        anchor=max((result[s][0] for s in ['^DJI','^IXIC','^GSPC'] if s in result),default=None)
        if not anchor or d.isoformat()!=anchor:raise ValueError('FRED date not matched to US latest session')
        return d.isoformat(),v,v-prev,(v/prev-1)*100
    if '^SOX' not in result or any(result.get(s,('',))[0]>result['^SOX'][0] for s in ['^DJI','^IXIC','^GSPC']):
        result.pop('^SOX',None)
        backup=attempt(fred_sox)
        if backup:result['^SOX']=backup
    return result
def twstock(x):
    t=findtable(x,['證券代號','收盤價','成交股數']);out={}
    for r in t['data']:
        try:
            c=str(r[col(t,'證券代號')]).strip();p=num(r[col(t,'收盤價')]);chg=num(r[col(t,'漲跌價差')]);sgn=re.sub('<[^>]+>','',html.unescape(str(r[col(t,'漲跌(+/-)')]))).strip();chg=abs(chg)*(-1 if '-' in sgn else 1) if chg else 0
            out[c]=(str(r[col(t,'證券名稱')]),p,chg,num(r[col(t,'成交股數')]))
        except (ValueError,KeyError,IndexError,StopIteration):continue
    return out
def market(pair,q):
    rows=[[label,s,*[v[0],fmt(v[1]),signed(v[2]),signed(v[3])+'%']] for s,label in IDX.items() if (v:=q.get(s))];notes=[];tbs=[]
    if pair:
        d,x=pair[0]
        try:
            t=findtable(x,['收盤指數','漲跌點數','漲跌百分比']);r=byrow(t,'發行量加權股價指數');sign=-1 if '-' in re.sub('<[^>]+>','',str(r[col(t,'漲跌(+/-)')])) else 1;rows.append(['台灣加權','TAIEX',d,fmt(num(r[col(t,'收盤指數')])),signed(sign*abs(num(r[col(t,'漲跌點數')]))),signed(sign*abs(num(r[col(t,'漲跌百分比')])) )+'%'])
        except Exception:notes.append('加權欄位待驗證')
        try:
            _,p,c,_=twstock(x)['2330'];rows.append(['台積電','2330',d,fmt(p),signed(c),signed(c/(p-c)*100)+'%'])
        except Exception:notes.append('台積電欄位待驗證')
        if len(pair)==2:
            try:
                vals=[]
                for dd,xx in pair:
                    t=findtable(xx,['成交金額','成交股數']);rr=byrow(t,'總計');vals.append((num(rr[col(t,'成交金額')]),num(rr[col(t,'成交股數')])))
                a,b=vals;tbs.append(table('上市成交比較',['項目','最新 '+d,'前日 '+pair[1][0],'增減'],[['成交額（億元）',fmt(a[0]/1e8),fmt(b[0]/1e8),signed((a[0]-b[0])/1e8)],['成交量（張）',fmt(a[1]/1000),fmt(b[1]/1000),signed((a[1]-b[1])/1000)]]))
            except Exception:notes.append('市場成交總量欄位待驗證')
    notes.append('台指期 TX 日夜盤解析尚待官方欄位及交易日實測；不將結算價混作收盤價。')
    return sec('公開收盤行情；各市場日期獨立。',[table('指數與個股',['名稱','代號','交易日','收盤','漲跌','漲跌幅'],rows),*tbs],notes,[('TWSE',LINKS['tw']),('Yahoo Finance','https://finance.yahoo.com/'),('FRED Nasdaq SOX','https://fred.stlouisfed.org/series/NASDAQSOX'),('TAIFEX',LINKS['ta'])], 'partial' if rows else 'missing')
def company_codes(market):
    url='https://openapi.twse.com.tw/v1/opendata/t187ap03_L' if market=='上市' else OTC+'/mopsfin_t187ap03_O'
    out=set()
    for r in records(url):
        c=str(dictget(r,'公司代號')).strip()
        industry=str(dictget(r,'產業別')).strip()
        if re.fullmatch(r'[1-9]\d{3}',c) and industry not in ('17','金融保險業','金融業','證券期貨業','保險業') and not re.match(r'^(28\d\d|58\d\d|60\d\d)$',c):
            out.add(c)
    if len(out)<300:raise ValueError('company roster incomplete')
    return out
def listed_codes():return company_codes('上市')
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
        if c in allowed:out.append((c,r[col(t,'證券名稱')],num(r[ai]),num(r[fi]),num(r[ti])))
    if len(out)<300:raise ValueError('listed detail incomplete')
    return out
def rank_otc(d,allowed):
    date=dt.date.fromisoformat(d);roc=f'{date.year-1911}/{date.month:02d}/{date.day:02d}'
    url='https://www.tpex.org.tw/web/stock/3insti/daily_trade/3itrade_hedge_result.php'
    x=get(url,{'l':'zh-tw','o':'json','se':'EW','t':'D','d':roc}).json()
    actual=x.get('reportDate') or x.get('date') or x.get('title') or x.get('reportTitle')
    if not actual or dateparse(actual)!=d:raise ValueError('OTC date not verified')
    rows=x.get('aaData') or [];out=[]
    for r in rows:
        if len(r)!=24:raise ValueError('OTC column count changed')
        c=str(r[0]).strip()
        if c not in allowed:continue
        f,t,deal,total=map(num,[r[4],r[13],r[22],r[23]])
        if abs(f+t+deal-total)>1:raise ValueError('OTC share arithmetic mismatch')
        out.append((c,r[1],total,f,t))
    if len(out)<300:raise ValueError('OTC detail incomplete')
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
    return sec(d+' 法人個股淨買賣超；外資不含外資自營商，1張=1000股。',tables,notes,[('TWSE T86','https://www.twse.com.tw/zh/trading/foreign/t86.html'),('TPEx 法人日報','https://www.tpex.org.tw/zh-tw/mainboard/trading/major-institutional/detail/day.html')],'ok' if complete else 'partial' if tables else 'missing')
def institution(pair):
    if not pair:return sec('無上市交易日',status='missing')
    d=pair[0][0]
    def fetch():
        x=get(TW+'/fund/BFI82U',{'dayDate':d.replace('-',''),'type':'day','response':'json'}).json()
        if x.get('stat')!='OK' or dateparse(x.get('date',x.get('title','')))!=d:raise ValueError('date mismatch')
        t=findtable(x,['買賣差額']);rows={str(r[0]):num(r[col(t,'買賣差額')]) for r in t['data']};f=next(v for k,v in rows.items() if '外資及陸資' in k and '不含' in k);tr=next(v for k,v in rows.items() if '投信' in k);dealer=sum(v for k,v in rows.items() if '自營商' in k and '外資' not in k);total=next(v for k,v in rows.items() if '合計' in k)
        if abs(f+tr+dealer-total)>1:raise ValueError('sum mismatch')
        return [[k,fmt(v/1e8),'待取得','待取得'] for k,v in [('外資',f),('投信',tr),('自營商',dealer),('合計',total)]]
    rows=attempt(fetch) or []
    return sec(d+' 法人買賣金額',[table('億元',['法人','上市','上櫃','合計'],rows)],['上櫃彙總待實測；不以個股股數乘收盤價估算金額。'],[('TWSE BFI82U','https://www.twse.com.tw/fund/BFI82U?response=html'),('TPEx','https://www.tpex.org.tw/zh-tw/mainboard/trading/major-institutional/summary/day.html')], 'partial' if rows else 'missing')
def margin(pair):
    if not pair:return sec('無上市交易日',status='missing')
    d=pair[0][0]
    def fetch():
        x=twreport('/marginTrading/MI_MARGN',d,selectType='MS');t=findtable(x,['前日餘額','今日餘額']);r=byrow(t,'融資金額')
        if '仟元' not in str(r[0]) and '千元' not in str(r[0]):raise ValueError('unknown amount unit')
        a=num(r[col(t,'前日餘額')])/1e5;b=num(r[col(t,'今日餘額')])/1e5;return [['上市',fmt(a),fmt(b),signed(b-a)]]
    rows=attempt(fetch) or []
    return sec(d+' 融資金額',[table('億元',['市場','前日餘額','今日餘額','增減'],rows)],['上櫃官方金額及兩市合計待實測。'],[('TWSE MI_MARGN','https://www.twse.com.tw/exchangeReport/MI_MARGN?response=html&selectType=MS'),('TPEx',LINKS['otc'])], 'partial' if rows else 'missing')
def breadth(pair):
    rows=[];v=[]
    for d,x in pair:
        try:
            t=next(t for t in tabs(x) if any('上漲(漲停)' in str(r[0]) for r in t.get('data',[])));ix=next(i for i,f in enumerate(fields(t)) if '股票' in f or '上市公司' in f);a,b=[int(re.search(r'\((\d[\d,]*)\)',str(byrow(t,k)[ix])).group(1).replace(',','')) for k in ['上漲(漲停)','下跌(跌停)']];rows.append([d,a,b])
        except Exception:pass
    if len(rows)==2:rows.append(['增減',rows[0][1]-rows[1][1],rows[0][2]-rows[1][2]])
    if pair:
        allowed=attempt(listed_codes) or set();p=attempt(twstock,pair[0][1]) or {};v=[[i+1,c,n,fmt(vol/1000),signed(ch/(cl-ch)*100)+'%'] for i,(c,(n,cl,ch,vol)) in enumerate(sorted(((c,r) for c,r in p.items() if c in allowed and r[1]-r[2]>0),key=lambda x:-x[1][3])[:3])]
    return sec('上市收盤統計',[table('上市股票漲跌停',['交易日','漲停','跌停'],rows),table('上市成交量前三（排除金融公司，待調整為全普通股）',['名次','代號','名稱','張數','漲跌幅'],v)],['上櫃統計待實測；不以固定 ±10% 粗略判斷漲跌停。'],[('TWSE',LINKS['tw']),('TPEx',LINKS['otc'])],'partial' if rows or v else 'missing')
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
def mover_news(symbol,date):
    from email.utils import parsedate_to_datetime
    usday=dt.date.fromisoformat(date);ny=ZoneInfo('America/New_York')
    end=dt.datetime.combine(usday,dt.time(16),ny)
    begin=dt.datetime.combine(usday-dt.timedelta(days=1),dt.time(16),ny)
    query=f'{US[symbol]} {symbol} stock shares after:{(usday-dt.timedelta(days=2)).isoformat()} before:{(usday+dt.timedelta(days=1)).isoformat()}'
    url='https://news.google.com/rss/search'
    root=ET.fromstring(get(url,{'q':query,'hl':'en-US','gl':'US','ceid':'US:en'}).content)
    out=[]
    for item in root.findall('.//item'):
        try:
            when=parsedate_to_datetime(item.findtext('pubDate','')).astimezone(ny)
            if not begin<=when<=end:continue
            title=item.findtext('title','').strip();link=item.findtext('link','').strip()
            if not title or not link.startswith('https://'):continue
            if not any(k in title.lower() for k in (symbol.lower(),US[symbol].lower())) and symbol not in title:continue
            out.append((title,link,when))
        except (TypeError,ValueError):continue
    out.sort(key=lambda x:x[2],reverse=True)
    return out[:3]
def us(q):
    anchors=[q[s][0] for s in ['^DJI','^IXIC','^GSPC'] if s in q]
    latest=max(anchors,default=None)
    same={s:q[s] for s in US if s in q and q[s][0]==latest}
    ordered=sorted(same,key=lambda s:(-same[s][3],s))
    rows=[[s,US[s],fmt(same[s][1]),signed(same[s][2]),signed(same[s][3])+'%'] for s in ordered]
    notes=['只比較同一正常交易時段的收盤價，未混入盤中、盤後或過期行情。台股關聯為產業觀察，非皆為直接供應商。']
    sources=[('Yahoo Finance','https://finance.yahoo.com/')]
    movers={}
    if len(same)==len(US):
        for key,s,condition in [('gainer',ordered[0],same[ordered[0]][3]>0),('loser',ordered[-1],same[ordered[-1]][3]<0)]:
            if not condition:continue
            news=attempt(mover_news,s,latest) or []
            titles=[title for title,_,_ in news]
            # News retrieval is not causal verification. Display dated headlines as evidence, not invented causal analysis.
            reason='當日相關消息：'+'；'.join(titles)+'。以上為同期新聞，未自動認定單一因果。' if titles else '未取得可核對的當日個股新聞，不以漲跌幅臆測原因。'
            movers[key]={'symbol':s,'name':US[s],'date':latest,'close':fmt(same[s][1]),'pct':signed(same[s][3])+'%','reason':reason,'related':US_RELATED.get(s,'')}
            sources.extend((title,link) for title,link,_ in news)
        if 'gainer' not in movers:notes.append('本日指定清單沒有上漲股。')
        if 'loser' not in movers:notes.append('本日指定清單沒有下跌股。')
        notes.append('免費自動模式提供同期新聞線索；具體漲跌因果仍需研究核對。')
    else:
        notes.append('缺少同日行情：'+', '.join(s for s in US if s not in same)+'；未從部分股票認定完整清單的最大漲跌。')
    result=sec(f'{latest or "無交易日"} 正常交易時段收盤；{len(same)}/{len(US)}檔。',[table('指定美股漲跌幅排序',['代號','名稱','收盤（USD）','漲跌','漲跌幅'],rows)],notes,sources,'ok' if len(same)==len(US) else 'partial' if rows else 'missing')
    result['movers']=movers
    return result
def themes():
    feeds=[('Fed','https://www.federalreserve.gov/feeds/press_all.xml'),('BLS','https://www.bls.gov/feed/bls_latest.rss')];rows=[]
    for name,url in feeds:
        def load():
            root=ET.fromstring(get(url).content);return [[name,i.findtext('pubDate',''),i.findtext('title',''),i.findtext('link','')] for i in root.findall('.//item')[:5]]
        rows+=attempt(load) or []
    return sec('新聞與消息｜官方近期公告（依發布日期）',[table('官方新聞',['來源','發布時間','標題','連結'],rows)],['CPI、非農的實際/預期/前值及市場原因未自動解析。'],[(n,u) for n,u in feeds],'partial' if rows else 'missing')
def main():
    with ThreadPoolExecutor(2) as pool:
        a=pool.submit(daypair);b=pool.submit(yahoo_quotes);pair=a.result();q=b.result()
    sections={}
    for k,f,args in [('market',market,(pair,q)),('institution',institution,(pair,)),('margin',margin,(pair,)),('ranking',ranking,(pair,)),('breadth',breadth,(pair,)),('us',us,(q,)),('themes',themes,())]:
        sections[k]=attempt(f,*args) or sec('資料來源或欄位驗證失敗',status='missing')
    sections['etf']=sec('完整持股快照尚待接通',notes=['需要投信完整持股、實際持股日期、股數及兩日快照。PCF 申贖籃子不可直接視為完整持股。'],sources=[('統一投信',LINKS['etf'])],status='missing')
    sections['watch']=sec('等待選股規則；不以假資料填充',status='missing')
    if all(v['status']=='missing' for v in sections.values()):raise SystemExit('所有資料來源失敗，保留舊報告')
    report={'date':DATE,'generated_at':NOW.isoformat(),'sections':sections};(REPORTS/(DATE+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');dates=sorted([p.stem for p in REPORTS.glob('????-??-??.json')],reverse=True);(REPORTS/'index.json').write_text(json.dumps({'dates':dates}),encoding='utf8')
if __name__=='__main__':main()
