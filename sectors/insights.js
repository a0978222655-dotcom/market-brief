'use strict'
// Sector and stock amounts are signed SHARES. Sum first, round once when shown.
const instNames={f:'外資',i:'投信',both:'外資＋投信同步',net:'三大法人'}
const instKeys=k=>k==='both'?['f','i']:[k]
function instRuns(data,kind,side,minDays){
 const end=data.days.indexOf(data.status.flowDay),keys=instKeys(kind),rows=[]
 if(end<0)return rows
 const value=x=>keys.every(k=>Number.isFinite(x?.[k]))?keys.reduce((a,k)=>a+x[k],0):null
 for(const [id,hist] of Object.entries(data.history)){
  if(!+id)continue
  let j=end,total=0
  while(j>=0&&keys.every(k=>Number.isFinite(hist[j]?.[k])&&hist[j][k]*side>0)){
   total+=value(hist[j])
   j--
  }
  if(end-j<minDays)continue
  function sum(n){
   const a=hist.slice(Math.max(0,end+1-n),end+1).map(value)
   return a.length===n&&a.every(Number.isFinite)?a.reduce((s,x)=>s+x,0):null
  }
  rows.push({id,days:end-j,from:data.days[j+1],total,now:value(hist[end]),five:sum(5),twenty:sum(20),
   f:hist[end].f,i:hist[end].i,count:hist[end].fn})
 }
 return rows.sort((a,b)=>b.days-a.days||side*(b.total-a.total))
}
function runStocks(data,kind,side,minDays,filter){
 if(data.status.day!==data.status.flowDay)return []
 const fields=instKeys(kind)
 return Object.entries(data.stocks).flatMap(([code,x])=>{
  if((filter!=='all'&&String(x.g)!==filter)||!x.g||!fields.every(k=>Number.isFinite(x[k+'Days'])&&x[k+'Days']*side>=minDays))return []
  const days=Math.min(...fields.map(k=>side*x[k+'Days']))
  const v=s=>fields.every(k=>Number.isFinite(x[k+s]))?fields.reduce((n,k)=>n+x[k+s],0):null
  return [{code,id:String(x.g),days,from:data.days[data.days.length-days],now:v(''),five:v('5'),twenty:v('20'),f:x.f,i:x.i}]
 }).sort((a,b)=>b.days-a.days||side*(b.now-a.now))
}
function institutionView(){
 const k=pref.instKey,side=+pref.instSide,n=+pref.instMin,day=D.status.flowDay
 const sectors=instRuns(D,k,side,n),stocks=runStocks(D,k,side,n,pref.instGroup)
 const word=side===1?'連買':'連賣',title=instNames[k]+' '+word+'至少 '+n+' 日'
 const signed=(label,key)=>[label,x=>x[key],x=>ink(x[key],lots(x[key]))]
 const groupCol=['主要族群',x=>group(x.id),x=>gl(x.id)]
 const cols=[[word+'天數',x=>x.days,x=>'<b>'+x.days+' 天</b>'],['起始日',x=>x.from],signed('當日張數','now'),signed('近 5 日','five'),signed('近 20 日','twenty'),signed('當日外資','f'),signed('當日投信','i')]
 const lead=sectors.slice(0,3).map(x=>'<div>'+gl(x.id)+' <b>'+word+' '+x.days+' 日</b><small>期間合計 '+ink(x.total,lots(x.total)+' 張')+'</small></div>').join('')
 const choose=row(opt('instKey',instNames,'法人類型')+opt('instSide',{'1':'連續買超','-1':'連續賣超'},'買賣方向')+
  opt('instMin',{2:'至少 2 日',3:'至少 3 日',5:'至少 5 日',10:'至少 10 日',20:'至少 20 日'},'最低連續日數'))
 return '<div class="insights">'+panel(bar(h('法人連續布局'),go('#flow','返回資金流向','btn'))+choose+
  note('兩市法人資料截至 '+(day||'待補')+'。逐交易日檢查，平手、反向或缺資料就中斷。同步須兩者每天皆同向，張數為兩者相加。')+
  (lead?'<div class="run-lead">'+lead+'</div>':'')+
  bar('<h3>'+title+' · '+sectors.length+' 群</h3>',sectors.length?csv('sectorRuns'):'')+
  table('sectorRuns',sectors,[['主要族群',x=>group(x.id),x=>star('g'+x.id)+gl(x.id)],...cols.slice(0,3),signed('連續期間合計','total'),...cols.slice(3),['當日明細家數',x=>x.count]])+
  note('以主要族群內有明細的個股加總計算。各期先加總股數，再四捨五入為張。點族群可進入研究，點星號加入自選。'))+
  panel(bar(h('個股連續買賣超'),row(opt('instGroup',{all:'全部族群',...gopts()},'個股所屬族群')+(stocks.length?csv('stockRuns'):'')))+
   (day===D.status.day?note(title+' · '+stocks.length+' 檔。個股獨立計算，包含族群整體未達門檻的個股。')+
    table('stockRuns',stocks,[['個股',x=>x.code,x=>star('s'+x.code)+sl(x.code)],groupCol,...cols]):
    note('收盤與法人日期尚未一致，暫停個股篩選，族群表保留最近完整交易日。')))+
  row(go('#status','查核日期與來源')+go('#watch','自選異動雷達 ›'))+'</div>'
}
function instEntry(){
 const top=k=>instRuns(D,k,1,3)[0]
 const summary=k=>{const x=top(k);return instNames[k]+' '+(x?esc(group(x.id))+' 連買 '+x.days+' 日':'未見連買 3 日')}
 return '<a class="inst-entry" href="#institutions"><b>法人連續布局 ›</b><span>'+summary('f')+'　'+summary('i')+'</span><small>'+(D.status.flowDay||'待補')+'</small></a>'
}

// Each observation is relative to the previous valid market session. A missing
// input suppresses that signal without suppressing the rest of the list.
function signalList(items,kind,multiplier){
 const hits=[]
 for(const {key} of items){
  const isG=key[0]==='g',code=key.slice(1),v=isG?R[code]:S[code]
  if(!v||(!isG&&(v.halt||v.last!==D.status.day)))continue
  const reasons=[]
  const match=(type,name,value)=>{if(kind==='all'||kind===type)reasons.push({name,value})}
  const hist=isG?H[code]:null
  if(D.status.flowDay===D.status.day){
   for(const k of ['net','f','i']){
    const before=isG?hist.at(-2)?.[k]:v[k+'Prev']
    if(valid(before)&&before<=0&&valid(v[k])&&v[k]>0)
     match('flow',instNames[k]+'轉買',lots(before)+' → '+lots(v[k])+' 張')
   }
  }
  for(const n of [5,20]){
   let hit=v['cross'+n],last=v.price,ma=v['ma'+n]
   if(isG){
    const a=hist.slice(-n-1).map(r=>r?.idx)
    if(a.length!==n+1||!a.every(valid))continue
    last=a.at(-1);ma=mean(a.slice(1))
    hit=a.at(-2)<=mean(a.slice(0,-1))&&last>ma
   }
   if(hit&&valid(last)&&valid(ma))match('ma','突破 '+n+'MA',(isG?'指數 ':'收盤 ')+fmt(last)+' ＞ '+fmt(ma))
  }
  if(valid(v.vr)&&v.vr>=multiplier)match('volume','成交量異常','量比 '+fmt(v.vr)+' 倍')
  if(isG){
   const q=quadrant(hist.at(-1)),old=quadrant(hist.at(-6))
   if(q!=='待補'&&old!=='待補'&&q!==old)match('rotation','輪動變化',old+' → '+q)
  }
  if(reasons.length)hits.push({isG,code,reasons,move:v.r[0]})
 }
 return hits
}
function watchSignals(l){
 const hits=signalList(l.items,pref.watchKind,+pref.watchVolume)
 const rows=hits.map(x=>'<div class="signal-row"><div><b>'+(x.isG?gl(x.code):sl(x.code))+'</b> '+ink(x.move)+'</div><div>'+
  x.reasons.map(r=>'<div class="signal-pair"><strong>'+r.name+'</strong><span>'+r.value+'</span></div>').join('')+'</div></div>').join('')
 return '<section class="panel alerts-panel">'+bar(h('自選異動雷達'),dot(hits.length+' / '+l.items.length+' 項符合'))+
  row(opt('watchKind',{all:'全部異動',flow:'法人轉買',ma:'突破均線',volume:'成交量異常',rotation:'族群輪動'},'自選異動類型')+
  opt('watchVolume',{'1.5':'量比 ≥ 1.5 倍','2':'量比 ≥ 2 倍','3':'量比 ≥ 3 倍','5':'量比 ≥ 5 倍'},'異常量比')+go('#institutions','法人連續布局 ›'))+
  note(D.status.day+' 收盤 · '+esc(l.name)+(D.status.flowDay===D.status.day?'':' · 法人資料尚未齊備，暫停轉買判斷'))+
  (rows||note(l.items.length?'本清單沒有符合條件的異動，缺資料的訊號已跳過。':'在上方加入個股或族群，就能檢查收盤異動。'))+
  details('如何判斷異動',note('轉買指前一交易日淨額小於或等於零，當日轉正。股數加總後換算整張。突破均線須前日位於均線或下方，當日站上 5 或 20 日均線，族群採等權指數。量比為全日成交量除以前 20 日均量。輪動對照 5 個交易日前的象限。缺值跳過，停牌股不列入。'))+'</section>'
}

function researchLinks(){
 return '<nav aria-label="研究捷徑" class="research-links">'+go('#meeting','晨會一頁摘要 ›')+go('#institutions','法人連續布局 ›')+go('#watch','自選異動雷達 ›')+'</nav>'
}
function meetingView(){
 const {day,flowDay,asOf}=D.status
 const [usDay,strong,weak]=usRank()
 const us=order(keys(D.us).filter(k=>usDay&&D.us[k].day===usDay),k=>D.us[k].pct)
 const biggest=order(us,k=>Math.abs(D.us[k].pct))[0]
 const part=(n,label,body)=>'<div class="meeting-part"><h3><span aria-hidden="true">'+n+'</span> '+label+'</h3><p>'+body+'</p></div>'
 const stockUS=biggest&&D.us[biggest]
 const usText=us.length?'追蹤的 '+us.length+' 檔美股中，產業等權平均以 '+esc(strong)+' 居前，'+esc(weak)+' 居後。'+
  (stockUS?'個股變動最大的是 '+go('#us/'+biggest,esc(biggest))+' '+ink(stockUS.pct)+'。'+
  (stockUS.ids?.length?'台股可對照 '+stockUS.ids.slice(0,2).map(gl).join('、')+'，連動方向仍需確認。':''):''):'美股同日行情待補。'
 const shifts=deskRotation(D,1),screen=deskScreen(D)
 const showShift=a=>a.slice(0,2).map(x=>gl(x.id)+' '+ink(x.delta,sign(x.delta))+' 個百分點').join('、')||'無可比族群'
 const x=shifts.more[0]?.id
 const flowIndex=T.indexOf(flowDay)
 const focus=k=>{
  const f=g=>H[g][flowIndex]?.[k],best=order(ids,f).find(g=>f(g)>0)
  return instNames[k]+'買超'+(best?'以 '+gl(best)+' '+ink(f(best),lots(f(best)))+' 張最多':'暫無可列族群')
 }
 const shown=order(ids,g=>R[g].r[0]),first=shown[0],last=shown.at(-1)
 const marked=g=>gl(g)+' '+ink(R[g].r[0])
 const candidate=c=>c.slice(0,2).map(v=>sl(v.code)+' '+ink(S[v.code].r[0])).join('、')||'目前無符合個股'
 const risk=x&&G[x]?.risk
 const headline=D.report?.themes?.summary
 const title='<h2>晨會一頁摘要</h2>'
 return '<section class="panel meeting">'+bar(title,row(bt('copy','複製講稿','meetingNotes','primary')+bt('printMeeting','列印 / PDF')+go('#overview','返回總覽','btn')))+
  '<div id="meetingNotes"><div class="meeting-head"><b>台股收盤 '+day+'</b><span>美股 '+(usDay||'待補')+'　法人 '+(flowDay||'待補')+'</span></div>'+
  '<p class="meeting-open">各位早，加權指數'+(valid(D.index.at(-1))&&valid(D.bench[0])?'收在 <b>'+fmt(D.index.at(-1))+'</b> 點，漲跌幅 '+ink(D.bench[0])+'。':'收盤待核。')+
  (valid(D.market.at(-1))?'兩市普通股成交金額為 '+yi(D.market.at(-1))+' 億元。':'')+
  (first&&last?'以族群等權平均來看，'+marked(first)+' 最強，'+marked(last)+' 最弱。':'')+'</p>'+
  '<div class="meeting-grid">'+part('01','美股最近收盤',usText)+
  part('02','成交重心','和 '+(shifts.from||'前一交易日')+' 相比，成交占比升幅居前的有 '+showShift(shifts.more)+'。降幅居前的有 '+showShift(shifts.less)+'。')+
  part('03','法人布局',flowIndex<0?'兩市明細尚待核對。':focus('f')+'，'+focus('i')+'。'+
   (x&&valid(H[x][flowIndex]?.net)?gl(x)+' 三大法人合計 '+ink(H[x][flowIndex].net,lots(H[x][flowIndex].net))+' 張。':'')+'成交占比變化與法人淨買賣超要分開看。')+
  part('04','個股觀察','近 5 日強勢族群中，領漲觀察名單為 '+candidate(screen.leaders)+'。近 5 日落後所屬族群至少 3 個百分點，當日收紅的觀察名單為 '+candidate(screen.catching)+'。以上為當日漲跌幅。')+
  part('05','晨報焦點',headline&&D.report.day?esc(D.report.day)+' 主題摘錄　'+esc(String(headline).slice(0,140))+(String(headline).length>140?'…':''):'本期焦點待核，請參考原晨報。')+
  part('06','開盤觀察',x?'先看 '+gl(x)+' 的成交占比能否維持在 '+deskPct(R[x].share)+' 附近，再看上漲家數能否擴大'+(valid(R[x].up)&&valid(R[x].cnt)?'（本次 '+R[x].up+'／'+R[x].cnt+' 家）':'')+'。'+(risk?'留意'+esc(risk)+'。':''):'開盤先觀察成交占比與上漲家數變化，待來源完整後再比較。')+
  '</div>'+note('來源為證交所、櫃買中心、Market Brief 晨報與美股追蹤樣本。個股採預設量價門檻，僅供研究。更新於 '+esc(asOf.slice(0,16).replace('T',' '))+'（台灣）。')+'</div>'+
  '<div class="meeting-related">'+row(go('../#brief','原始晨報')+go('#flow','資金輪動')+go('#institutions','法人連續布局')+go('#picks','個股篩選條件')+go('#status','核對資料日'))+'</div></section>'
}
