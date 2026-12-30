'use strict'
// All comparisons use the verified bundle and its primary groups. Public TWSE
// previews live separately and are never added to ranks, scores or history.
function deskRotation(data,offset){
 const end=data.days.length-1,base=end-offset
 const top=i=>{
  const xs=Object.entries(data.history).filter(([id])=>+id>0).map(([,h])=>h[i]?.share)
  return xs.length>=10&&xs.every(Number.isFinite)?xs.sort((a,b)=>b-a).slice(0,10).reduce((a,b)=>a+b):null
 }
 const rows=[]
 for(const [id,h] of Object.entries(data.history)){
  if(!+id)continue
  const a=h[base]?.share,b=h[end]?.share
  if(!Number.isFinite(a)||!Number.isFinite(b))continue
  rows.push({id,old:a,now:b,delta:+(b-a).toFixed(5)})
 }
 const byAmount=(a,b)=>(data.ranks[b.id].amt||0)-(data.ranks[a.id].amt||0)
 rows.sort((a,b)=>b.delta-a.delta||byAmount(a,b))
 return {from:data.days[base],to:data.days[end],previous:top(base),current:top(end),
  more:rows.filter(r=>r.delta>0),less:rows.filter(r=>r.delta<0).sort((a,b)=>a.delta-b.delta||byAmount(a,b)),count:rows.length}
}
function deskScreen(data,options={}){
 const {period=1,gap=3,volume=1,amount=1000,strongOnly=true,sector='all'}=options
 const benchmark=data.bench[period],strong=new Set(),eligible=new Set(),leaders=[],catching=[]
 const ok=Number.isFinite
 for(const [id,x] of Object.entries(data.ranks)){
  if(+id<=0||!ok(x.r?.[period])||!ok(x.r?.[0])||!(x.n>0)||!(x.sample?.[period]>=Math.max(3,x.n*.6)))continue
  if(ok(benchmark)&&x.r[period]>Math.max(0,benchmark))strong.add(id)
  if((!strongOnly||strong.has(id))&&(sector==='all'||sector===id))eligible.add(id)
 }
 let covered=0
 for(const [code,s] of Object.entries(data.stocks)){
  const id=String(s.g)
  if(!eligible.has(id)||s.halt||s.last!==data.status.day||!(s.price>0)||!(s.vol>0))continue
  if(![s.r?.[period],s.r?.[0],s.amt,s.ma5].every(ok))continue
  covered++
  if(s.amt<amount*10000||s.price<=s.ma5||(volume>0&&(!ok(s.vr)||s.vr<volume)))continue
  const groupReturn=data.ranks[id].r[period],delta=+(s.r[period]-groupReturn).toFixed(5)
  const item={id,code,groupReturn,delta,move:s.r[0]-data.ranks[id].r[0],amount:s.amt}
  if(delta>0&&s.r[period]>0)leaders.push(item)
  if(delta<=-gap&&s.r[0]>0)catching.push(item)
 }
 leaders.sort((a,b)=>b.delta-a.delta||b.amount-a.amount)
 catching.sort((a,b)=>b.move-a.move||b.amount-a.amount)
 return {strong,eligible,covered,leaders,catching}
}
function deskButton(action,value,label,on){
 return '<button type="button" data-act="'+action+'" data-arg="'+esc(value)+'" aria-pressed="'+!!on+'">'+label+'</button>'
}
function deskPct(x){return valid(x)?fmt(x)+'%':'—'}
function overviewDesk(){
 const a=deskRotation(D,1),p=deskScreen(D,deskPrefs('all')),up=a.more[0],down=a.less[0]
 const spot=r=>r?esc(group(r.id))+' '+ink(r.delta,pp(r.delta)):'待補'
 return '<div class="desk-links">'+go('#flow','<b>資金輪動摘要 <span>›</span></b><small>升溫 '+spot(up)+'　降溫 '+spot(down)+'</small>')+
  go('#picks','<b>領漲與補漲觀察 <span>›</span></b><small>'+periods[+pref.pickPeriod]+' · 領漲 '+p.leaders.length+' 檔　補漲觀察 '+p.catching.length+' 檔</small>')+
  go('#close','<b>盤後速查 <span>›</span></b><small>看當日上市速報、兩市資料日期與更新時段</small>')+'</div>'
}
function deskSummary(){
 const offset=+pref.deskWindow,info=deskRotation(D,offset)
 const flowOK=D.status.day===D.status.flowDay
 const delta=minus(info.current,info.previous)
 const headline=info.more.length&&info.less.length?
  '成交占比增加最多的是 '+gl(info.more[0].id)+'（'+ink(info.more[0].delta,pp(info.more[0].delta))+'），減少最多的是 '+gl(info.less[0].id)+'（'+ink(info.less[0].delta,pp(info.less[0].delta))+'）。':'此區間沒有足夠的占比變化可比較。'
 const part=(label,rows)=>{
  return '<section class="desk-side"><h3>'+label+' <small>'+rows.length+' 群</small></h3>'+
   (rows.slice(0,3).map(r=>{
    const x=R[r.id],net=flowOK&&valid(x.net)?'法人 '+ink(x.net,lots(x.net))+' 張':'法人待補'
    return '<div class="desk-shift"><div><strong>'+gl(r.id)+'</strong><b>'+ink(r.delta,sign(r.delta)+' pp')+'</b></div>'+
     '<div class="desk-meta"><span>'+deskPct(r.old)+' → '+deskPct(r.now)+'</span><span>'+net+'</span></div>'+
     '<div class="desk-track" aria-hidden="true"><i class="'+(r.delta>0?'hot':'cold')+'" style="width:'+
      100*Math.abs(r.delta)/Math.max(info.more[0]?.delta||0,Math.abs(info.less[0]?.delta||0),.00001)+'%"></i></div></div>'
   }).join('')||note('沒有符合的族群'))+'</section>'
 }
 const controls='<div class="desk-switch">'+[1,5,20].map(k=>deskButton('deskWindow',k,k===1?'較前日':'較 '+k+' 日前',k===offset)).join('')+'</div>'
 return '<section class="panel desk-area">'+bar(h('資金輪動摘要'),controls)+
  '<div id="shiftNotes">'+note((info.from||'基準日待補')+' → '+info.to+'　可比 '+info.count+'/'+ids.length+' 群')+
  '<p class="desk-intro">'+headline+(valid(delta)?' 前十大成交占比 '+deskPct(info.current)+'，變動 '+ink(delta,pp(delta))+'。':'')+'</p>'+
  '<div class="desk-sides">'+part('交易升溫',info.more)+part('交易降溫',info.less)+'</div>'+
  note('pp 為百分點。比較兩個交易日的成交占比，按唯一主要族群統計。成交占比反映交易熱度，無法據此認定資金淨流入或流出。'+
   (flowOK?'法人為 '+info.to+' 有明細個股的三大法人合計，按股數加總後四捨五入。':'兩市當日法人尚未齊備，最近完整日為 '+(D.status.flowDay||'待補')+'。'))+'</div>'+
  bar(row(go('#picks','領漲與補漲觀察 ›','btn')+go('#close','盤後速查','btn')),bt('copy','複製輪動摘要','shiftNotes'))+'</section>'
}
function deskPrefs(g){
 return {period:+pref.pickPeriod,gap:+pref.pickGap,volume:+pref.pickVolume,amount:+pref.pickAmount,strongOnly:pref.pickScope==='strong',sector:g}
}
function deskPickCaption(p,signal){
 const n=periods[p.period],strong=p.strongOnly?'限'+n+'等權報酬為正且優於加權指數的族群。':'含所有符合樣本門檻的族群。'
 return strong+'族群須有至少 3 檔且六成成分股具同期報酬。個股須收在 5 日線上'+
  (p.amount?'、成交額至少 '+integer(p.amount)+' 萬元':'')+(p.volume?'、量比至少 '+fmt(p.volume,1)+' 倍':'')+'。'+
  (signal==='leaders'?'領漲股同期漲幅為正且高於族群，依領先幅度排序。':
  '補漲觀察股同期落後族群至少 '+p.gap+' 個百分點，且當日收漲。依當日相對族群表現排序，仍可能持續落後。')
}
function deskPicks(g){
 const p=deskPrefs(g),screen=deskScreen(D,p),mode=pref.pickMode,leaders=mode==='leaders'
 const rows=screen[mode],label=leaders?'領漲股':'補漲觀察',name=g==='all'?'全市場':group(g),n=periods[p.period]
 const chip=(key,txt)=>deskButton('pickMode',key,txt+' '+screen[key].length,mode===key)
 const selector='<select aria-label="篩選族群" data-field="pickGroup">'+['all',...ids].map(k=>'<option value="'+k+'" '+(g===k?'selected':'')+'>'+esc(k==='all'?'全部族群':group(k))+'</option>').join('')+'</select>'
 const fields=row(selector+opt('pickPeriod',{1:'近 5 日',3:'近 20 日'},'比較期間')+opt('pickScope',{strong:'強勢族群',all:'不限強弱'},'強度篩選'))
 const filter=(label,key,options)=>'<label>'+label+opt(key,options,label)+'</label>'
 const filters='<div class="desk-conditions">'+
  filter('成交額下限','pickAmount',{0:'不限',1000:'1,000 萬',5000:'5,000 萬',10000:'1 億'})+
  filter('量比下限','pickVolume',{'0':'不限','0.8':'0.8 倍','1':'1 倍','1.5':'1.5 倍','2':'2 倍'})+
  (leaders?'':filter('落後幅度','pickGap',{1:'1 個百分點',3:'3 個百分點',5:'5 個百分點',10:'10 個百分點'}))+
  bt('resetPicks','恢復預設')+'</div>'
 const numCol=(title,read,format=fmt)=>[title,r=>read(S[r.code]),r=>format(read(S[r.code]))]
 const cols=[['代號／股名',r=>r.code,r=>star('s'+r.code)+sl(r.code)],
  ['相對族群',r=>r.delta,r=>ink(r.delta,pp(r.delta))],numCol('當日',s=>s.r[0],x=>ink(x)),
  [n+'個股',r=>S[r.code].r[p.period],r=>ink(S[r.code].r[p.period])],
  [n+'族群',r=>r.groupReturn,r=>ink(r.groupReturn)],['主要族群',r=>group(r.id),r=>gl(r.id)],
  numCol('收盤',s=>s.price),numCol('5MA',s=>s.ma5),numCol('量比',s=>s.vr),numCol('成交億',s=>s.amt,yi),
  numCol('法人張',s=>D.status.flowDay===D.status.day?s.net:null,x=>ink(x,lots(x))),
  ['當日相對',r=>r.move,r=>ink(r.move,pp(r.move))]]
 const body=table('screen',rows,cols)
 const shown=tableRows.screen[0].slice(0,3)
 const desc=deskPickCaption(p,mode)
 const top=shown.map(r=>'<div class="desk-topline"><strong>'+sl(r.code)+'</strong>'+gl(r.id)+'<b>'+ink(r.delta,pp(r.delta))+'</b></div>').join('')
 const limit='篩選條件 · '+(p.amount?integer(p.amount)+' 萬':'不限額')+' · '+(p.volume?'量比 '+p.volume:'不限量比')+(leaders?'':' · 落後 '+p.gap+' pp')
 const empty=!screen.eligible.size?(g==='all'?'此期間沒有通過族群門檻的樣本。':screen.strong.has(g)?'同期有效資料不足。':'此族群未通過強度或樣本門檻，可查看「不限強弱」。'):'本次條件下沒有符合的個股。可調整量比、成交額或比較期間。'
 return '<section class="panel desk-area">'+bar(h('領漲與補漲觀察'),row(go('#flow','資金輪動摘要','btn')+go('#close','盤後速查','btn')))+
  fields+details(limit,filters)+'<div class="desk-switch">'+chip('leaders','領漲股')+chip('catching','補漲觀察')+'</div>'+
  '<div id="screenNotes">'+note(esc(name)+' · '+D.status.day+'　'+n+'加權指數 '+ink(D.bench[p.period])+'　<span style="white-space:nowrap">'+screen.eligible.size+' 群</span>')+
  (shown.length?'<div class="desk-toplist"><div class="desk-topline"><small>'+label+'前 '+shown.length+' 檔</small><small>主要族群</small><small>相對族群</small></div>'+top+'</div>':note(empty))+
  details('篩選依據與風險',note(desc+' 相對族群＝個股報酬率減族群等權報酬率，單位為百分點。篩選反映歷史表現，不預測股價。'))+'</div>'+
  (rows.length?bar(note('共 '+rows.length+' 檔 · 點股名開啟四面向研究。'),row(bt('copy','複製摘要','screenNotes')+csv('screen')))+body:'')+
  note('資料來源為證交所與櫃買中心。量比以當日成交量除以前 20 日平均成交量。— 代表資料待補。')+'</section>'
}
function groupDesk(g){
 if(!+g)return ''
 const r=deskScreen(D,{sector:g}),picks=go('#picks/'+g,'查看篩選 ›','btn')
 const box=(label,xs)=>'<div><strong>'+label+' · '+xs.length+' 檔</strong>'+
  (xs.length?xs.slice(0,3).map(x=>list(sl(x.code),ink(x.delta,pp(x.delta)))).join(''):note('無符合個股'))+'</div>'
 return panel(bar(h('領漲與補漲觀察'),picks)+(r.eligible.size?'<div class="desk-sides">'+box('領漲股',r.leaders)+box('補漲觀察',r.catching)+'</div>'+
  note('與族群近 5 日等權報酬比較。收在 5MA 上方、成交至少 1,000 萬元且量比 ≥ 1。領漲須上漲且跑贏族群，補漲觀察須落後至少 3 個百分點且當日收漲。各列前 3 檔。'):
  note('未達近 5 日強勢族群或樣本門檻。可至篩選頁選「不限強弱」比較。')))
}

// All dates are exchange dates. Users can open the dashboard in another time zone.
function taipeiClock(now=new Date()){
 const parts=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(now).map(x=>[x.type,x.value]))
 const day=parts.year+'-'+parts.month+'-'+parts.day
 return {day,hm:parts.hour+':'+parts.minute,weekday:new Date(day+'T00:00:00Z').getUTCDay()}
}
function deskSources(day){
 const key=day.replaceAll('-','')
 return {price:'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date='+key+'&response=json&type=ALLBUT0999',
  flow:'https://www.twse.com.tw/rwd/zh/fund/T86?date='+key+'&response=json&selectType=ALLBUT0999',
  otc:'https://www.tpex.org.tw/zh-tw/mainboard/trading/info/pricing.html',
  otcFlow:'https://www.tpex.org.tw/zh-tw/mainboard/trading/major-institutional/3itrade/day.html'}
}
function deskTimes(){
 return '<div class="desk-times">'+list('族群 · 週一至週六','05:24、06:44')+
 list('盤後 · 週一至週五','15:48、18:38、21:18')+
 list('晨報 · 週一至週六','05:37、06:32、07:12')+list('晨報補刊與複核','06:05、07:05')+'</div>'+
 note('以上為台灣時間的預定啟動時段。排隊、休市或來源延遲都可能影響上架時間，請依交易日判讀。晨報目標為 07:30 前。')+
 row(ext('https://github.com/a0978222655-dotcom/market-brief/actions/workflows/radar.yml','族群更新紀錄')+ext('https://github.com/a0978222655-dotcom/market-brief/actions/workflows/morning.yml','晨報更新紀錄'))
}
function deskDates(){
 const s=D.status,d=s.dates,now=taipeiClock()
 const waiting=now.weekday>0&&now.weekday<6&&now.hm>='13:35'&&s.day<now.day
 const badge=(label,value)=>'<span><small>'+label+'</small><b>'+esc(value||'待補')+'</b></span>'
 return '<div class="desk-dates">'+badge('兩市收盤',s.day)+badge('兩市法人',s.flowDay)+badge('上市資券',d.M)+badge('上櫃資券',d.N)+'</div>'+
  note('網站資料整理於 '+esc(s.asOf.slice(0,16).replace('T',' '))+'（台灣）。'+(waiting?'尚無 '+now.day+' 兩市完整收盤，遇休市沿用上一交易日。':'')+
   (s.flowDay!==s.day?'當日兩市法人待補，舊資料不併入當日統計。':''))
}
function deskNumber(value){
 const s=String(value??'').trim().replaceAll(',','').replace('−','-')
 return /^[+-]?\d+(?:\.\d+)?$/.test(s)&&Number.isFinite(Number(s))?Number(s):null
}
function parseListedQuote(batch,day,roster){
 if(batch?.date!==day.replaceAll('-','')||batch.stat!=='OK')throw Error('查無指定交易日資料')
 const t=batch.tables?.find(t=>t.fields?.includes('收盤價')&&t.fields.includes('成交股數'))
 if(!t||!Array.isArray(t.data))throw Error('欄位待核')
 const fields=t.fields.map(f=>f.trim()),cols=['證券代號','成交股數','成交金額','收盤價','漲跌(+/-)','漲跌價差'].map(f=>fields.indexOf(f))
 if(cols.includes(-1))throw Error('行情欄位變更')
 const quotes={},idx=batch.tables.flatMap(t=>t.data||[]).find(x=>x[0]==='發行量加權股價指數')
 for(const x of t.data){
  const [raw,v,a,p,sg,ch]=cols.map(i=>x[i]),code=String(raw).trim()
  const s=roster[code],price=deskNumber(p),vol=deskNumber(v),amt=deskNumber(a)
  if(!s||!['上市','創新板'].includes(s.m)||s.listed>day||!(price>0&&vol>0&&amt>0))continue
  const dir=String(sg).replace(/<[^>]*>/g,'').trim(),amount=deskNumber(ch)
  const diff=amount===null?null:dir==='-'?-amount:dir==='+'?amount:!dir&&amount===0?0:null
  const move=diff!==null&&price>diff?diff*100/(price-diff):null
  if(Object.hasOwn(quotes,code))throw Error('重複代號')
  quotes[code]={price,amt,vol,move:move!==null&&Math.abs(move)<=10.1?move:null}
 }
 if(Object.keys(quotes).length<950||!(deskNumber(idx?.[1])>0))throw Error('上市行情筆數或指數待核')
 return {day,quotes,index:deskNumber(idx[1]),pct:deskNumber(idx[4])}
}
function parseListedFlow(batch,day,roster){
 const map={}
 if(batch?.date!==day.replaceAll('-','')||batch.stat!=='OK'||!Array.isArray(batch?.data))return null
 const f=batch.fields||[]
 if(f[0]!=='證券代號'||!f[4]?.includes('買賣超')||f[10]!=='投信買賣超股數'||f[11]!=='自營商買賣超股數'||f[18]!=='三大法人買賣超股數')return null
 for(const row of batch.data){
  const code=String(row[0]).trim()
  if(!['上市','創新板'].includes(roster[code]?.m))continue
  const [foreign,trust,dealer,net]=[4,10,11,18].map(i=>deskNumber(row[i]))
  if([foreign,trust,dealer,net].every(Number.isFinite)&&foreign+trust+dealer===net)map[code]={foreign,trust,dealer,net}
 }
 return Object.keys(map).length>=650?map:null
}
const closeCacheKey='mb.close.listed.v1'
let closePreview=null,closeMessage='',closeBusy=false,closeSearch='',closeLimit=12,closeChecked=0
function restoreClose(){
 try{
  const v=JSON.parse(sessionStorage.getItem(closeCacheKey))
  if(v?.day===taipeiClock().day&&Object.keys(v.quotes||{}).length>=950&&valid(v.index))closePreview=v
 }catch{}
}
async function quickFetch(url){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),22000)
 try{
  const res=await fetch(url,{cache:'no-store',credentials:'omit',signal:controller.signal})
  if(!res.ok)throw Error('HTTP '+res.status)
  return await res.json()
 }finally{clearTimeout(timer)}
}
function drawClose(){
 if(path()[0]==='close')render(true)
}
async function checkListed(){
 const now=taipeiClock(),day=now.day,urls=deskSources(day)
 if(closeBusy)return
 if(now.hm<'13:35'||now.weekday===0||now.weekday===6){closeMessage='非盤後查詢時段，請看最近兩市完整收盤。';drawClose();return}
 if(Date.now()-closeChecked<60000){toast('一分鐘內已查詢，請稍後再試');return}
 closeBusy=true;closeChecked=Date.now();closeMessage='正在核對證交所行情與法人日期…';drawClose()
 if(closePreview?.day!==day)closePreview=null
 const flow=quickFetch(urls.flow).then(v=>parseListedFlow(v,day,S)).catch(()=>null)
 let latest=null
 try{latest=parseListedQuote(await quickFetch(urls.price),day,S)}catch{}
 if(latest&&closePreview&&Object.keys(latest.quotes).length<Object.keys(closePreview.quotes).length*.97)latest=null
 if(latest){
  latest.stamp=taipeiClock().hm
  closePreview={...latest,flows:closePreview?.flows||null,flowStamp:closePreview?.flowStamp||null}
  closeLimit=12;delete sortBy.flash
  closeMessage='行情已核對，正在確認上市法人…';drawClose()
 }
 const flows=await flow
 if(flows&&closePreview&&(!closePreview.flows||Object.keys(flows).length>=Object.keys(closePreview.flows).length*.96)){closePreview.flows=flows;closePreview.flowStamp=taipeiClock().hm}
 if(closePreview){
  try{sessionStorage.setItem(closeCacheKey,JSON.stringify(closePreview))}catch{}
 }
 closeBusy=false
 closeMessage=(latest?'':closePreview?'本次行情查詢失敗，保留本頁最近成功結果。':'未取得本日有效上市行情，可能休市、資料未齊或網路受限。請查看下方官方來源或完整收盤。')+
   (closePreview&&!flows?(closePreview.flows?'法人保留同日上次有效結果。':'上市法人待公布或尚無有效回應。'):'')
 drawClose()
}
function flashRows(p){
 const items=keys(p.quotes).filter(c=>S[c]&&norm(c+S[c].n+group(S[c].g)).includes(norm(closeSearch))).sort((a,b)=>p.quotes[b].amt-p.quotes[a].amt)
 const field=(t,k,f)=>[t,c=>p.quotes[c][k],c=>f(p.quotes[c][k])]
 const flow=(t,k)=>[t,c=>p.flows?.[c]?.[k],c=>{let v=p.flows?.[c]?.[k];return ink(v,lots(v))}]
 return table('flash',items,[['代號／股名',c=>c,sl],field('收盤','price',x=>fmt(x)),field('漲跌','move',x=>ink(x)),field('成交億','amt',yi),field('成交張','vol',v=>integer(v/1000)),flow('外資張','foreign'),flow('投信張','trust'),flow('自營張','dealer'),flow('合計張','net'),['主要族群',c=>group(S[c].g),c=>gl(S[c].g)]],closeLimit)+
  (items.length>closeLimit?'<div class="rot-more">'+bt('moreFlash','再顯示 '+Math.min(50,items.length-closeLimit)+' 檔')+'</div>':'')
}
function flashPanel(p){
 const cs=keys(p.quotes).filter(c=>S[c]),validMoves=cs.map(c=>p.quotes[c].move).filter(valid)
 const sums={}
 for(const c of cs){const g=S[c].g;if(+g)sums[g]=(sums[g]||0)+p.quotes[c].amt}
 const top=order(keys(sums),g=>sums[g]).slice(0,3)
 return '<div class="desk-flash">'+bar(h(p.day+' 上市速報'),dot('行情查詢 '+esc(p.stamp)+' · 台灣'))+
  metrics([['加權指數',fmt(p.index)],['大盤漲跌',ink(p.pct)],['上漲／下跌',validMoves.filter(x=>x>0).length+' / '+validMoves.filter(x=>x<0).length],['有效收盤',cs.length+' 檔']])+
  '<h3>上市成交額前三群</h3><div class="desk-peek">'+top.map(g=>'<div>'+gl(g)+' <b>'+yi(sums[g])+' 億</b></div>').join('')+'</div>'+
  note('僅含本站名冊內的上市及創新板普通股。成交量額可能隨盤後交易更新。'+(p.flows?'上市法人 '+esc(p.flowStamp)+' 取得，同日有效明細 '+keys(p.flows).length+' 檔。':'上市法人待補。')+' 缺價、特殊調整或缺少法人明細顯示 —。股票與族群連結仍以各研究頁標示日期為準。')+
  bar('<input id="closeQuery" type="search" placeholder="搜尋上市股或族群" aria-label="搜尋上市股或族群" value="'+esc(closeSearch)+'">',csv('flash'))+
  '<div id="closeTable">'+flashRows(p)+'</div></div>'
}
function closeDesk(){
 const now=taipeiClock(),u=deskSources(now.day),enabled=now.weekday>=1&&now.weekday<=5&&now.hm>='13:35'
 const p=closePreview?.day===now.day?closePreview:null
 return '<section class="panel desk-area">'+bar(h('盤後速查'),go('#overview','回市場總覽','btn'))+
  bar('<h3>證交所當日查詢</h3>','<button type="button" class="primary" data-act="checkListed" data-arg="" '+(!enabled||closeBusy?'disabled':'')+'>'+(closeBusy?'查詢中…':p?'重新查詢':'查今日上市行情')+'</button>')+
  note('台灣時間平日 13:35 起可查，依證交所公布為準。點擊後查詢當日上市及創新板速報。上櫃速報請看櫃買中心，下方可查本站最近完整的兩市收盤。')+
  (closeMessage?'<p class="desk-warning" role="status">'+esc(closeMessage)+'</p>':'')+
  (p?flashPanel(p):'')+'<div class="desk-rule"></div>'+row(ext(u.price,'證交所行情')+ext(u.flow,'上市法人')+ext(u.otc,'上櫃行情')+ext(u.otcFlow,'上櫃法人'))+'</section>'+
  panel(bar(h('兩市完整資料'),bt('checkSite','檢查網站更新'))+deskDates()+settledLookup()+
   row(go('#flow','資金輪動摘要','btn')+go('#picks','領漲與補漲','btn')))+
  panel(bar(h('自動更新時段'),go('#status','資料狀態 ›'))+deskTimes()+note('「檢查網站更新」會讀取已發布的新版本。兩市股價與法人資料分批確認，請留意各自的交易日。'))
}
async function checkSite(button){
 button.disabled=true;button.textContent='正在核對…'
 try{
  const status=await quickFetch('../data/sectors/status.json')
  if(!status?.day||!status.asOf||!(status.quoted>=1800))throw Error('status')
  if(status.day>D.status.day||status.day===D.status.day&&status.asOf>D.status.asOf){
   await init()
   toast(D.status.asOf>=status.asOf?'已載入最新網站資料':'新版資料尚未同步，保留有效版本')
  }else toast('網站目前最新完整收盤為 '+D.status.day)
 }catch{toast('更新檢查失敗，先保留本頁資料')}
 finally{button.disabled=false;button.textContent='檢查網站更新'}
}

function watchCloseClock(){
 // Adjust the button on tabs that stay open across the close. No background downloads.
 let last=taipeiClock()
 const check=()=>{
  const now=taipeiClock(),newDay=last.day!==now.day
  if(newDay){closePreview=null;closeMessage='';closeSearch='';closeChecked=0}
  if(newDay||(last.hm<'13:35')!==(now.hm<'13:35'))drawClose()
  last=now
 }
 setInterval(check,30000)
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)check()})
}

let settledQuery=''
function settledResults(){
 const query=norm(settledQuery)
 if(!query)return ''
 const items=codes.filter(c=>norm(c+S[c].n+S[c].m+group(S[c].g)).includes(query))
  .sort((a,b)=>desc(S[a].amt,S[b].amt))
 const cols=[['股票',c=>c,sl],easy('市場','m',esc),easy('收盤','price'),['漲跌',c=>S[c].r[0],c=>ink(S[c].r[0])],
  easy('成交張','vol',v=>valid(v)?integer(v/1000):'—'),easy('成交億','amt',yi)]
 if(D.status.flowDay===D.status.day){
  for(const [k,label] of [['f','外資'],['i','投信'],['dnet','自營'],['net','合計']])cols.push(easy(label+'張',k,x=>ink(x,lots(x))))
 }
 return bar(note(D.status.day+' · '+items.length+' 檔'+(items.length>15?'，顯示前 15 檔，CSV 可匯出全部。':'')),items.length?csv('settled'):'')+
  table('settled',items,cols,15)
}
function settledLookup(){
 return '<div class="desk-settled"><label for="settledQuery">查兩市收盤 · '+D.status.day+'</label>'+
  '<input id="settledQuery" type="search" autocomplete="off" placeholder="代號、股名、市場或族群" value="'+esc(settledQuery)+'">'+
  '<div id="settledResults">'+settledResults()+'</div></div>'
}
