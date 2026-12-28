'use strict'
const $=id=>document.getElementById(id), app=$('app'), esc=v=>String(v??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]))
const tabs={overview:'市場總覽',heat:'族群熱力圖',flow:'資金流向',rotation:'族群輪動',chain:'產業供應鏈',us:'美台股連動',stocks:'個股資料庫',watch:'自選觀察'}
const periods=['今日','近 5 日','近 10 日','近 20 日','近 60 日','年初至今'],modes=['漲跌幅','成交金額','成交量變化','外資買賣超','投信買賣超','三大法人','相對大盤'],sorts=['漲幅','跌幅','成交額','成交量','外資買超','投信買超','法人賣超','占比增加','量比','相對強弱','漲停家數','綜合評分']
const fmt=(v,n=2)=>Number.isFinite(v)?v.toLocaleString('zh-TW',{maximumFractionDigits:n,minimumFractionDigits:n}):'—'
const valid=Number.isFinite,sign=(v,n=2)=>(v>0?'+':'')+fmt(v,n),pct=v=>valid(v)?sign(v)+'%':'—',tone=v=>v>0?'up':v<0?'down':'',lots=v=>valid(v)?sign(v/1000,0):'—',yi=v=>valid(v)?fmt(v/1e8):'—',pp=v=>valid(v)?sign(v)+' pp':'—',integer=v=>fmt(v,0)
const ink=(v,t=pct(v))=>'<span class="'+tone(v)+'">'+t+'</span>',dim=s=>'<span class="dim">'+s+'</span>',note=s=>'<p class="note">'+s+'</p>',dot=(s,extra='')=>'<span class="tag '+extra+'">'+esc(s)+'</span>',go=(url,s,cls='')=>'<a class="'+cls+'" href="'+esc(url)+'">'+s+'</a>',ext=(url,s)=>/^https?:\/\//i.test(url)?'<a href="'+esc(url)+'" target="_blank" rel="noreferrer noopener">'+esc(s)+' ↗</a>':'',bt=(action,label,arg='',cls='')=>'<button type="button" class="'+cls+'" data-act="'+action+'" data-arg="'+esc(arg)+'">'+label+'</button>'
const row=s=>'<div class="row">'+s+'</div>',bar=(s,t='')=>'<div class="bar">'+s+t+'</div>',panel=s=>'<section class="panel">'+s+'</section>',h=s=>'<h2>'+s+'</h2>',grid=(s,k='grid')=>'<div class="'+k+'">'+s+'</div>',list=(a,b)=>'<div class="list"><span>'+a+'</span><span>'+b+'</span></div>',details=(a,b,open=false)=>'<details '+(open?'open':'')+'><summary>'+a+'</summary>'+b+'</details>',metrics=pairs=>grid(pairs.map(([k,v])=>'<div><small>'+k+'</small><b>'+v+'</b></div>').join(''),'metrics')
const total=a=>a.some(valid)?a.filter(valid).reduce((s,v)=>s+v,0):null,mean=a=>a.some(valid)?total(a)/a.filter(valid).length:null,minus=(a,b)=>valid(a)&&valid(b)?a-b:null
const colors=['#2155d8','#068b93','#775ec3','#ba8231','#688ac8','#47826b','#bd6193','#396195','#907350','#617b9c','#d9e1ef']
const keys=o=>Object.keys(o),path=()=>location.hash.slice(1).split('/'),norm=s=>String(s||'').trim().toLowerCase().replaceAll('臺','台')
const loadPref=()=>{try{return JSON.parse(localStorage.getItem('mb.radar.2'))||{}}catch{return {}}}
let D,S,G,R,H,T,ids,codes,timer,play,currentDay=-1,tableRows={},context='',sortBy={},pageSize=80
const pref=Object.assign({weight:'r',sort:0,more:false,period:0,mode:0,area:'amt',flow:'1',sel:[],hold:[],chain:7,compare:[],periodChart:60,freq:1,filter:'any',market:'any',category:'any',tag:'any',industry:'any',query:'',search:'',lists:[{name:'研究清單',items:[]}],list:0,alarm:0,threshold:[2,0.5,70,80,3,3,0,2,2,10,1,1],trail:10,us:'NVDA'},loadPref())
const save=()=>{try{localStorage.setItem('mb.radar.2',JSON.stringify(pref))}catch{toast('瀏覽器未允許儲存，請匯出備份')}}
function toast(s){$('toast').hidden=false;$('toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3100)}
const activeList=()=>pref.lists[pref.list],group=g=>G[g]?.name||'待查核',gl=g=>go('#g/'+g,esc(group(g)),'group'),sl=c=>go('../?symbol='+c+'#stock',c+' '+esc(S[c]?.n)) ,info=c=>go('#s/'+c,'資料','tag'),member=(g,all=false)=>codes.filter(c=>S[c].g==g||all&&S[c].x.includes(+g))
const ret=(g,i=0)=>R[g]?.[pref.weight]?.[i],desc=(a,b)=>!valid(a)?valid(b)?1:0:!valid(b)?-1:b-a,rank=(a,f,asc=false)=>[...a].sort((x,y)=>desc(f(x)*(asc?-1:1),f(y)*(asc?-1:1))),order=(items,f,asc=false)=>items.filter(x=>valid(f(x))).sort((a,b)=>(f(a)-f(b))*(asc?1:-1))
const opt=(key,choices,label='')=>'<select data-field="'+key+'" aria-label="'+esc(label||key)+'">'+(Array.isArray(choices)?choices.map((v,i)=>[i,v]):Object.entries(choices)).map(([v,t])=>'<option value="'+esc(v)+'" '+(String(pref[key])===String(v)?'selected':'')+'>'+esc(t)+'</option>').join('')+'</select>'
const choice=(k,a)=>'<div class="choices">'+a.map((n,i)=>bt('pick',n,k+'|'+i,+pref[k]===i?'active':'')).join('')+'</div>'
const gopts=(all=false)=>Object.fromEntries((all?['0',...ids]:ids).map(g=>[g,group(g)])),full=()=>bt('full','全螢幕'),csv=id=>bt('csv','CSV',id),star=k=>{let on=activeList().items.some(x=>x.key===k);return bt('favorite',on?'★':'☆',k,'star'+(on?' on':''))}
const weights=()=>opt('weight',{r:'等權平均',weighted:'前日市值加權¹',median:'漲跌中位數'},'族群報酬權重')
function spark(a,col='#2b59c8',w=100,h=32){
 const vals=a.filter(valid);if(vals.length<2)return ''
 const min=Math.min(...vals),dy=Math.max(...vals)-min||1
 let p='';a.forEach((v,i)=>{if(valid(v))p+=(valid(a[i-1])?'L':'M')+(i*(w-3)/(a.length-1)+1).toFixed(2)+' '+(h-3-(v-min)*(h-6)/dy).toFixed(2)})
 return '<svg aria-hidden="true" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" preserveAspectRatio="none"><path d="'+p+'" stroke="'+col+'" fill="none" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>'
}
function chart(series,labels,height=232){
 const n=labels.length,w=760,h=height,all=series.flatMap(x=>x[1]).filter(valid)
 if(!all.length)return note('暫無足夠的連續交易資料')
 let l=Math.min(...all),u=Math.max(...all),pad=(u-l)*.1||1;l-=pad;u+=pad
 const left=82,X=i=>left+i*(w-left-16)/Math.max(1,n-1),Y=v=>16+(u-v)*(h-52)/(u-l)
 let marks=''
 for(let i=0;i<=4;i++){let v=l+(u-l)*i/4,y=Y(v);marks+='<path d="M'+left+' '+y+'H750" stroke="#e1e9f3"/><text x="73" y="'+(y+4)+'" text-anchor="end">'+fmt(v,Math.abs(v)>=1000?0:2)+'</text>'}
 for(let i=0;i<n;i+=Math.max(1,Math.ceil((n-1)/6)))marks+='<text x="'+(X(i)-8)+'" y="'+(h-9)+'" text-anchor="middle">'+esc(labels[i].slice(5))+'</text>'
 let lines=series.map(([name,a],k)=>{let d='',tips='';a.forEach((v,i)=>{if(!valid(v))return;d+=(valid(a[i-1])?'L':'M')+X(i).toFixed(2)+' '+Y(v).toFixed(2);tips+='<circle cx="'+X(i)+'" cy="'+Y(v)+'" r="'+(n<35?3:2)+'" fill="'+colors[k%10]+'"><title>'+esc(name+' · '+labels[i]+' · '+fmt(v))+'</title></circle>'})
 return '<path fill="none" stroke-width="2.5" stroke="'+colors[k%10]+'" d="'+d+'"/>'+tips}).join('')
 return row(series.map(([s,v],j)=>dim('<i class="dot" style="background:'+colors[j%10]+'"></i>'+esc(s)+' '+fmt(v.at(-1)))).join('　'))+'<div class="chartbox"><svg class="chart wide" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="'+esc(series.map(x=>x[0]).join('與'))+'趨勢"><g fill="#607491" font-size="14">'+marks+'</g>'+lines+'</svg></div>'
}
function table(id,items,cols,cap=Infinity){
 let a=items.slice(),sort=sortBy[id]
 if(sort&&cols[sort[0]]?.[1]){
  let f=cols[sort[0]][1]
  a.sort((i,j)=>{let x=f(i),y=f(j);return x==null?y==null?0:1:y==null?-1:(typeof x==='string'?x.localeCompare(y,'zh-Hant'):(x-y))*sort[1]})
 }
 tableRows[id]=[a,cols]
 return '<div class="scroll"><table><thead><tr>'+cols.map(([s,f],j)=>'<th>'+(f?bt('sort',esc(s)+(sort?.[0]===j?(sort[1]===1?' ↑':' ↓'):''),id+'|'+j):s)+'</th>').join('')+'</tr></thead><tbody>'+a.slice(0,cap).map((x,k)=>'<tr>'+cols.map(([,fn,render])=>'<td>'+(render?render(x,k):esc(fn(x)??'—'))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'+(a.length?'':note('目前無符合條件或可核對的資料'))
}
const easy=(name,key,format=fmt)=>[name,c=>S[c][key],c=>format(S[c][key])],stockLink=['代號／股名',c=>c,c=>star('s'+c)+sl(c)+' '+info(c)]
function stockTable(items,id='stocks',cap=Infinity){
 let cols=[stockLink,['比較',null,c=>bt('compare',pref.compare.includes(c)?'✓ 已選':'＋',c)],['族群',c=>group(S[c].g),c=>gl(S[c].g)],['產品／環節',c=>S[c].p,c=>'<small>'+esc(S[c].p||S[c].activity||'待查核')+'</small>'],easy('股價','price'),...[0,1,3,4].map(i=>[periods[i],c=>S[c].r[i],c=>ink(S[c].r[i])]),easy('成交億','amt',yi),easy('量比','vr'),easy('外資張','f',x=>ink(x,lots(x))),easy('投信張','i',x=>ink(x,lots(x))),easy('自營張','dnet',x=>ink(x,lots(x))),easy('法人合計','net',x=>ink(x,lots(x))),easy('技術狀態','maState',v=>esc(v||'待查核')),easy('市值億','cap',yi),easy('市場','m',esc),easy('成交張','vol',v=>valid(v)?integer(v/1000):'—')]
 return table(id,items,cols,cap)
}
function leader(){
 const fields=[g=>ret(g),g=>ret(g),g=>R[g].amt,g=>R[g].vol,g=>R[g].f,g=>R[g].i,g=>R[g].net,g=>R[g].pp,g=>R[g].vr,g=>minus(ret(g,3),D.bench[3]),g=>R[g].upL,g=>R[g].score],field=fields[pref.sort]
 const a=ids.filter(g=>norm(group(g)).includes(norm(pref.search))&&(pref.filter==='any'||(pref.filter==='rise'?ret(g)>0:pref.filter==='fall'?ret(g)<0:activeList().items.some(r=>r.key==='g'+g))))
 a.sort((g,j)=>desc(valid(field(g))?field(g)*([1,6].includes(pref.sort)?-1:1):null,valid(field(j))?field(j)*([1,6].includes(pref.sort)?-1:1):null))
 const col=(n,k,f=fmt)=>[n,g=>R[g][k],g=>f(R[g][k])]
 return panel(bar(h('族群排行'),row(weights()+csv('rank')))+row(opt('sort',sorts,'排行依據')+opt('filter',{any:'所有族群',rise:'上漲',fall:'下跌',saved:'我的收藏'},'族群篩選')+'<input data-field="search" value="'+esc(pref.search)+'" placeholder="搜尋族群" size="10">')+table('rank',a,[['排名／族群',g=>group(g),(g,i)=>'<span class="rank">'+(i+1)+'</span>'+gl(g)+' '+star('g'+g)],...[0,1,3].map(i=>[periods[i],g=>ret(g,i),g=>ink(ret(g,i))]),col('成交億','amt',yi),col('占比','share',v=>fmt(v)+'%'),col('增減 pp','pp',v=>ink(v,sign(v))),col('上漲','up',integer),col('下跌','down',integer),col('外資張','f',v=>ink(v,lots(v))),col('投信張','i',v=>ink(v,lots(v))),col('量比','vr'),col('強弱分','score',v=>valid(v)?dot(fmt(v,1)):'—'),col('法人合計張','net',lots),col('成交張','vol',v=>valid(v)?integer(v/1000):'—'),col('漲停','upL',integer),['20 日相對',fields[9],g=>ink(fields[9](g),pp(fields[9](g)))],col('評分完整度','complete',v=>integer(v)+'%')],pref.more?Infinity:20)+bar(note('可點欄位排序。占比及評分採唯一主要族群，pp 表示百分點。'),bt('more',pref.more?'收合前 20':'展開全部 '+a.length+' 群')))
}
function topK(key,n=5,asc=false){return order(ids,g=>R[g][key],asc).slice(0,n)}
const concentration=i=>{const a=ids.map(g=>H[g].at(i)?.share).filter(valid).sort((a,b)=>b-a);return a.length>=10?total(a.slice(0,10)):null}
function cards(){
 const specs=[['今日最強族群',order(ids,g=>ret(g))[0],'pct',pct],['今日最弱族群',order(ids,g=>ret(g),true)[0],'pct',pct],['成交金額最大',topK('amt')[0],'amt',v=>yi(v)+' 億'],['成交量異常',topK('vr')[0],'vr',v=>fmt(v)+' 倍'],['外資買超最多',topK('f')[0],'f',v=>lots(v)+' 張'],['投信買超最多',topK('i')[0],'i',v=>lots(v)+' 張'],['漲停家數最多',topK('upL')[0],'upL',v=>integer(v)+' 家'],['市場資金集中度',null,'share',v=>fmt(v)+'%']]
 return grid(specs.map(([t,g,k,f])=>{
 const v=k==='share'?concentration(-1):k==='pct'?ret(g):R[g]?.[k],a=k==='share'?T.slice(-20).map((_,i)=>concentration(i-Math.min(20,T.length))):H[g]?.slice(-20).map(r=>r[k==='upL'?'width':k==='pct'?'idx':k])||[]
 const signed=['f','i','pct'].includes(k),ok=valid(v)&&(!['f','i','upL'].includes(k)||v>0)
 return go(g?'#g/'+g:'#flow','<small>'+t+'</small><b>'+(g?esc(group(g)):k==='share'?'前十大成交占比':'資料待補')+'</b><strong>'+(ok?signed?ink(v,f(v)):f(v):'—')+'</strong>'+spark(a,signed?v>=0?'#c82e46':'#008168':'#2f5add'),'card')
 }).join(''),'cards')
}
function focusStocks(g,n=3){return order(member(g),c=>S[c].amt).slice(0,n)}
function usRank(){
 const latest=keys(D.us).map(c=>D.us[c].day).filter(Boolean).sort().at(-1),by={}
 for(let x of Object.values(D.us))if(x.day&&x.day===latest&&valid(x.pct))(by[x.sector]??=[]).push(x.pct)
 let a=order(keys(by),s=>mean(by[s]))
 return [latest,a.length?a[0]+' '+pct(mean(by[a[0]])):'待補',a.length?a.at(-1)+' '+pct(mean(by[a.at(-1)])):'待補']
}
function observations(){
 let [usday,strong,weak]=usRank(),ss=D.report.themes,top=topK('score'),fields=[['占比增加','pp',false,pp],['占比減少','pp',true,pp],['外資買超','f',false,lots],['投信買超','i',false,lots],['評分轉強','ds',false,sign],['評分轉弱','ds',true,sign],['漲停集中','upL',false,integer],['跌停集中','downL',false,integer]]
 return panel(bar(h('今日族群觀察'),bt('copy','複製晨會筆記','notes','primary'))+'<div id="notes">'+note('台股 '+D.status.day+' 收盤 · 美股 '+(usday||'待查核')+' 追蹤樣本')+list('美股相對強',esc(strong))+list('美股相對弱',esc(weak))+'<h3 style="margin-top:16px">綜合強度前五</h3>'+top.map(g=>details(gl(g)+'　'+fmt(R[g].score,1)+' 分',note('20 日相對 '+pp(R[g].rs)+'，成交占比 '+pp(R[g].pp)+'，法人 '+lots(R[g].net)+' 張。')+row(focusStocks(g).map(sl).join(' '))+note('追蹤 '+esc(G[g].driver)+'。風險為'+esc(G[g].risk)+'。')+ext(D.sources[G[g].key]?.[1],'櫃買產業鏈'))).join('')+
 fields.map(([label,k,asc,f])=>details(label+(k==='f'||k==='i'?'（張）':''),topK(k,5,asc).filter(g=>asc?R[g][k]<0:R[g][k]>0).map(g=>list(gl(g),ink(R[g][k],f(R[g][k])))).join('')||note('尚無符合項目'))).join('')+
 details('政策與市場事件',note(esc(ss.summary||'待查核'))+(ss.tables||[]).flatMap(t=>t.rows).map(r=>note(esc(r.join(' · ')))).join('')+sources(ss))+note('資料取自證交所、櫃買中心及 '+D.report.day+' Market Brief 晨報。評分反映當下強弱，不代表上漲機率。')+'</div>')
}
const sources=x=>row((x.sources||[]).map(a=>ext(a.url,a.title)).join(' '))
function overview(){return cards()+grid(leader()+observations(),'split')+alarms()}
function mapLayout(rows,x=0,y=0,w=100,h=100,aspect=1.8){
 if(!rows.length)return []
 if(rows.length===1)return [[rows[0],x,y,w,h]]
 const sum=total(rows.map(r=>r.size));let v=0,i=0
 while(i<rows.length-1&&(v<sum/2||!i)){if(i&&v+rows[i].size-sum/2>sum/2-v)break;v+=rows[i++].size}
 const q=v/sum
 return w*aspect>h?[...mapLayout(rows.slice(0,i),x,y,w*q,h,aspect),...mapLayout(rows.slice(i),x+w*q,y,w*(1-q),h,aspect)]:[...mapLayout(rows.slice(0,i),x,y,w,h*q,aspect),...mapLayout(rows.slice(i),x,y+h*q,w,h*(1-q),aspect)]
}
function heat(g){
 const child=g!=null&&R[g],a=child?member(g):ids,key=+pref.mode,j=+pref.period
 const values=a.map(id=>{
  const s=child?S[id]:R[id],r=child?s.r[j]:ret(id,j),v=[r,s.turn?.[j]??(j===0?s.amt:null),s.vchange?.[j]??(j===0&&valid(s.vr)?(s.vr-1)*100:null),s.flowF?.[j]??(j===0?s.f:null),s.flowI?.[j]??(j===0?s.i:null),s.flowNet?.[j]??(j===0?s.net:null),minus(r,D.bench[j])][key]
  const name=child?id+' '+s.n:group(id)
  return {id,r,name,v,size:s[pref.area],label:valid(v)?[pct(v),yi(v)+' 億',pct(v),lots(v)+' 張',lots(v)+' 張',lots(v)+' 張',pp(v)][key]:'待補',amt:s.amt}
 })
 let shown=order(values,r=>r.size).filter(r=>r.size>0)
 const scale=shown.map(r=>Math.abs(r.v)).filter(valid).sort((a,b)=>a-b),q=scale[Math.floor(scale.length*.9)]||1
 const cells=mapLayout(shown,0,0,100,100,innerWidth<600?.46:1.75).map(([s,x,y,w,h])=>{
   const v=s.v,strength=Math.min(1,Math.abs(v)/q),light=94-55*strength
   let color=!valid(v)?'#e3e8f1':!v?'#d7deea':key===1?'hsl(218 61% '+light+'%)':'hsl('+(v>0?'351 63% ':'164 74% ')+light+'%)'
   let cap=s.name+'　'+s.label+' · '+periods[j]+'漲跌 '+pct(s.r)+' · 今日成交 '+yi(s.amt)+' 億'
   return '<a class="tile" href="'+(child?'../?symbol='+s.id+'#stock':'#heat/'+s.id)+'" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%;background:'+color+';color:'+(valid(v)&&v&&light<56?'white':'#14253d')+'" title="'+esc(cap)+'" data-tip="'+esc(cap)+'"><b>'+esc(s.name)+'</b><span>'+s.label+'</span></a>'
 }).join('')
 return panel(bar(h(child?esc(group(g))+' · 成分股熱力圖':'族群熱力圖'),row((child?go('#heat','← 所有族群','btn')+go('#g/'+g,'研究摘要','btn'):'')+full()))+bar(choice('period',periods),row(opt('mode',modes,'顏色指標')+opt('area',{amt:'面積 · 成交額',cap:'面積 · 市值'},'面積指標')+(!child?weights():'')))+
 bar('<div class="tooltip" id="tip">'+(child?'點選個股開啟四面向研究':'點選族群展開成分股，長按或移入查看數值')+'</div>',key===1?dim('藍色越深，成交額越高'):'<div class="heatLegend">負值<i></i>正值</div>')+
 '<div class="heat">'+cells+'</div>'+note('面積依最近收盤，顏色依選定期間。無市值或無成交額者列在下表，待補及平盤以灰色區分。'+(key===2?'量變為期內日均量較此前 20 日均量增減。':''))+
 details('檢視全部 '+a.length+' 筆',table('heat',values,[['名稱',s=>s.name,s=>child?sl(s.id):go('#heat/'+s.id,esc(s.name))],[modes[key],s=>s.v,s=>s.label],['期間漲跌',s=>s.r,s=>ink(s.r)],['今日成交億',s=>s.amt,s=>yi(s.amt)]])))
}
function bars(a,get,format=lots){
 let mx=Math.max(1,...a.map(g=>Math.abs(get(g)||0)))
 return a.map(g=>{let v=get(g),w=valid(v)?Math.abs(v)/mx*50:0
 return '<div class="barplot">'+gl(g)+'<i><em style="width:'+w+'%;left:'+(v>0?50:50-w)+'%;background:'+(v>=0?'#d3475e':'#159378')+'"></em></i><b>'+ink(v,format(v))+'</b></div>'}).join('')
}
function flow(){
 let a=topK('share',10),start=0,segments=a.map((g,i)=>{let s=start;start+=R[g].share;return colors[i]+' '+s+'% '+start+'%'}).concat('#dce4f1 '+start+'% 100%'),g=pref.flow,k=pref.person||'f',cMode=pref.unit==='Amt',f=k+(cMode?'Amt':''),trend=T.slice(-20)
 return panel(bar(h('市場成交分布'),go('#overview','回到排行','btn'))+metrics([['普通股成交額',yi(D.market.at(-1))+' 億'],['前十集中度',fmt(start)+'%'],['集中度變化',ink(minus(start,concentration(-2)),pp(minus(start,concentration(-2))))],['待分類占比',fmt(R[0]?.share)+'%']])+note('成交占比代表交易活躍度。買賣雙方共同形成成交額，不能從占比增加推論資金淨流入。'))+
 grid(panel(h('前十大成交占比')+grid('<div class="donut" style="background:conic-gradient('+segments.join(',')+')"><b>'+fmt(start,1)+'%<small>前十大</small></b></div><div>'+a.map((v,i)=>list('<i class="dot" style="background:'+colors[i]+'"></i>'+gl(v),fmt(R[v].share)+'%')).join('')+'</div>'))+
 panel(bar(h('近 20 日成交占比'),row(opt('flow',gopts(),'族群')+full()))+chart([[group(g),H[g].slice(-20).map(r=>r.share)]],trend)+h('前十大集中度')+chart([['占全市場 %',trend.map((_,i)=>concentration(i-trend.length))]],trend,190)))+
 grid(...[false].map(()=>panel(h('占比增加 · 百分點')+bars(topK('pp',10).filter(g=>R[g].pp>0),g=>R[g].pp,pp))+panel(h('占比減少 · 百分點')+bars(topK('pp',10,true).filter(g=>R[g].pp<0),g=>R[g].pp,pp))))+
 (D.status.flowDay&&D.status.flowDay!==D.status.day?panel(h('最近兩市完整法人紀錄 · '+D.status.flowDay)+table('prior',ids,[['族群',g=>group(g),gl],...['f','i','dnet','net'].map((k,i)=>[[ '外資張','投信張','自營張','合計張'][i],g=>H[g][T.indexOf(D.status.flowDay)]?.[k],g=>lots(H[g][T.indexOf(D.status.flowDay)]?.[k])])])):'')+
 grid(panel(bar(h('法人淨買賣超'),row(opt('person',{f:'外資',i:'投信',dnet:'自營商',net:'三大合計'},'法人')+opt('unit',{'':'實際張數',Amt:'估計億元'},'單位')))+bars(order(ids,g=>Math.abs(R[g][f]??NaN)).slice(0,15),g=>R[g][f],cMode?x=>sign(x/1e8):lots)+note('估計金額＝個股淨買賣股數 × 當日成交均價後加總。無法取得各法人實際成交價格，不列作官方金額。'))+panel(h('相對前 20 日均量')+bars(topK('vr',15),g=>R[g].vr,x=>fmt(x)+' 倍')+note('限完整交易日，均量不含當日。盤中僅顯示上次收盤結果。')))+
 panel(bar(h('跨題材觀察'),opt('theme',Object.fromEntries(D.tags.map((s,i)=>[i,s])),'市場題材'))+themeSummary(+(pref.theme||0))+note('同一家公司可有多個題材。本區不併入市場資金分母。'))
}
function themeSummary(id){
 const a=codes.filter(c=>S[c].t.includes(id))
 return a.length?metrics([['檔數',a.length],['等權',ink(mean(a.map(c=>S[c].r[0])))],['成交億',yi(total(a.map(c=>S[c].amt)))],['法人張',lots(total(a.map(c=>S[c].net)))]])+row(a.map(sl).join(' ')):note('尚無公開證據可連結個股。')
}
const quadrant=r=>!valid(r?.rs)||!valid(r?.mom)?'待補':r.rs>=0?r.mom>=0?'領先':'轉弱':r.mom>=0?'改善':'落後'
function rotation(){
 let day=currentDay<0?T.length-1:currentDay,sel=pref.sel.length?pref.sel:ids,trail=+pref.trail
 let points=sel.map(g=>[g,H[g].slice(Math.max(0,day-trail+1),day+1)])
 const validRows=points.flatMap(x=>x[1]).filter(r=>valid(r.rs)&&valid(r.mom)),sx=Math.max(1,...validRows.map(r=>Math.abs(r.rs)))*1.12,sy=Math.max(1,...validRows.map(r=>Math.abs(r.mom)))*1.14,sa=Math.max(1,...validRows.map(r=>r.amt||0))
 const X=x=>465+x*384/sx,Y=y=>277-y*215/sy
 let bg='';for(let j=-2;j<=2;j++){let x=X(j*sx/2),y=Y(j*sy/2);bg+='<path d="M'+x+' 43V511 M58 '+y+'H872" stroke="'+(j===0?'#7087a9':'#d7e2ee')+'" '+(j?'stroke-dasharray="3 4"':'')+'/><text x="'+x+'" y="535" text-anchor="middle">'+fmt(j*sx/2,1)+'</text><text x="49" y="'+(y+5)+'" text-anchor="end">'+fmt(j*sy/2,1)+'</text>'}
 let boxes=[['改善',58,43,'#eef6ff'],['領先',465,43,'#fff0f2'],['落後',58,277,'#e7f6f0'],['轉弱',465,277,'#fff6e5']].map(([s,x,y,col])=>'<rect x="'+x+'" y="'+y+'" width="407" height="234" fill="'+col+'"/><text x="'+(x+14)+'" y="'+(y+28)+'" font-size="18" font-weight="700">'+s+'</text>').join('')
 let drawings=points.map(([g,rows],k)=>{
  let r=rows.at(-1);if(quadrant(r)==='待補')return ''
  let color=colors[k%10],d='',dots=''
  rows.forEach((v,i)=>{if(quadrant(v)==='待補')return
    let x=X(v.rs),y=Y(v.mom)
    d+=(i&&quadrant(rows[i-1])!=='待補'?'L':'M')+x+' '+y
    dots+='<circle cx="'+x+'" cy="'+y+'" r="2.6" fill="'+color+'" opacity="'+((i+1)/rows.length)+'"/>'
  })
  let x=X(r.rs),y=Y(r.mom),rad=5+19*Math.sqrt((r.amt||0)/sa),cap=group(g)+' '+quadrant(r)+' · 相對 '+pp(r.rs)+' · 動能 '+pp(r.mom)+' · '+yi(r.amt)+' 億'
  return '<a href="#g/'+g+'" data-tip="'+esc(cap)+'"><title>'+esc(cap)+'</title><path d="'+d+'" fill="none" stroke="'+color+'" stroke-width="2" opacity=".48"/>'+dots+'<circle cx="'+x+'" cy="'+y+'" r="'+rad+'" fill="'+color+'" opacity=".85" stroke="white" stroke-width="1.7"/>'+(sel.length<13||topKAt(day,8).includes(g)?'<text x="'+x+'" y="'+(y-rad-5)+'" text-anchor="middle" paint-order="stroke" stroke="white" stroke-width="4" font-weight="650">'+esc(group(g))+'</text>':'')+'</a>'
 }).join('')
 let svg='<div class="chartbox"><svg class="chart wide" viewBox="0 0 920 566" fill="#375071" font-size="15" aria-label="族群輪動四象限"><text x="58" y="23">↑ 相對強弱的 5 日變化（pp）</text>'+boxes+bg+drawings+'<text x="870" y="560" text-anchor="end">20 日相對加權指數（pp） →</text></svg></div>'
 return panel(bar(h('自訂相對強弱輪動'),row(bt('play',play?'暫停':'▶ 播放')+opt('trail',{5:'5 日軌跡',10:'10 日軌跡',15:'15 日軌跡',20:'20 日軌跡'},'軌跡')+full()))+row('<strong>'+T[day]+'</strong><input aria-label="回放日期" type="range" id="playday" min="0" max="'+(T.length-1)+'" value="'+day+'">'+bt('today','最新'))+
 details('顯示與比較族群（'+sel.length+'）',row(bt('allGroups','全部')+bt('topGroups','成交前十')+ids.map(g=>'<label><input type="checkbox" data-check="'+g+'" '+(sel.includes(g)?'checked':'')+'>'+esc(group(g))+'</label>').join(' ')))+
 '<div class="tooltip" id="tip">'+(drawings?'圓面積隨成交額增加，點選進入研究。':'此日尚缺連續 26 個交易日資料，無法定位。')+'</div>'+svg+
 note('X ＝族群等權日報酬連乘 20 日的報酬率 − 加權指數同期漲跌幅。Y ＝當日 X − 五個交易日前的 X。兩軸均為百分點。')+historyNote())+
 panel(h('象限與移動方向')+table('rrg',sel,[['族群',g=>group(g),gl],['目前象限',g=>quadrant(H[g][day])],['五日前',g=>quadrant(H[g][day-5])],['相對強弱',g=>H[g][day].rs,g=>pp(H[g][day].rs)],['動能',g=>H[g][day].mom,g=>pp(H[g][day].mom)],['成交億',g=>H[g][day].amt,g=>yi(H[g][day].amt)],['量價觀察',null,g=>{let r=H[g][day];return r.pct>0&&r.vr<1&&valid(r.vr)?'價漲量縮':r.pct<0&&r.vr>1?'價跌量增':'—'}]]))
}
function topKAt(d,n){return order(ids,g=>H[g][d].amt).slice(0,n)}
function historyNote(){return note('歷史重建以目前公司與分類回看過去價格，含存續偏差，只作描述。系統上線後逐日凍結觀察值，已存 '+D.status.observed.length+' 日。未將目前財報及新聞回填到過去。')}
const labelScore=v=>!valid(v)?'待補':v>=85?'極強勢':v>=70?'強勢':v>=55?'偏強':v>=40?'中性':v>=25?'偏弱':'極弱勢'
function scoreBox(g){
 const x=R[g],w=[25,20,20,15,10,10],items=['20 日相對大盤','成交占比增減','法人淨額估計／成交額','站上 20MA 比例','上漲廣度','相對成交量']
 return panel(bar(h('強弱評分'),dot(labelScore(x.score)+' · 完整度 '+integer(x.complete)+'%'))+
 metrics([['今日分數',fmt(x.score,1)],['昨日分數',fmt(x.yesterday,1)],['分數變化',ink(x.ds,sign(x.ds,1))],['名次變化',ink(x.dr,sign(x.dr,0))],['強度排名',integer(x.rank)],['連續升降',valid(x.streak)?sign(x.streak,0)+' 日':'—'],['5 日',spark(H[g].slice(-5).map(x=>x.score))],['20 日',spark(H[g].slice(-20).map(x=>x.score))]])+details('查看六項得分與計算方式',items.map((n,i)=>list(n+' · '+w[i]+'%',fmt(x.parts?.[i],1)+' / 100')).join('')+
 note('按族群由小到大排列，百分位＝100 ×（平均名次 − 1）÷（有效族群數 − 1）。分數為各項百分位乘權重，加總後除以有效權重。缺項不計分，完整度為有效權重加總。未分類不評分。')+note('85 極強勢、70 強勢、55 偏強、40 中性、25 偏弱、低於 25 極弱勢。這是市場強度，不是上漲機率。')))
}
function indexChart(g){
 const a=+pref.periodChart,b=+pref.freq,pick=[...new Set([String(g),...pref.hold])].filter(k=>H[k])
 let n=0
 while(n<Math.min(a,T.length)&&pick.every(k=>valid(H[k].at(-1-n)?.idx))&&valid(D.index.at(-1-n)))n++
 if(!n)return panel(h('族群指數')+note('尚缺共同基準日，請切換比較族群。')+bt('clearHold','清除比較'))
 const dp=T.slice(-n)
 const axis=dp.map((d,i)=>i).filter(i=>i===0||i===dp.length-1||b===1||(b===5?new Date(dp[i]).getUTCDay()>=new Date(dp[i+1]).getUTCDay():dp[i].slice(0,7)!==dp[i+1].slice(0,7)))
 const labels=axis.map(i=>dp[i]),series=pick.map(k=>[group(k),H[k].slice(-n).map(r=>r.idx)]).concat([['加權指數',D.index.slice(-n)]])
 const validStart=dp.findIndex((_,i)=>series.every(([,s])=>valid(s[i])))
 const normalized=series.map(([name,values])=>[name,axis.map(i=>valid(values[i])&&validStart>=0&&i>=validStart?100*values[i]/values[validStart]:null)])
 const history=H[g].slice(-n)
 let prev=-1
 const lower=axis.map(i=>{let xs=history.slice(prev+1,i+1);prev=i
  return ['amt','net'].map(k=>xs.every(x=>valid(x[k]))?total(xs.map(x=>x[k])):null)})
 return panel(bar(h('族群指數與加權指數'),row(opt('periodChart',{5:'5 日',20:'20 日',60:'60 日',125:'半年',250:'一年'},'區間')+opt('freq',{1:'日線',5:'週線',21:'月線'},'週期')+full()))+
 details('加入比較族群 '+pref.hold.length+' / 5',row(ids.filter(v=>v!=g).map(v=>'<label><input type="checkbox" data-hold="'+v+'" '+(pref.hold.includes(v)?'checked':'')+'>'+esc(group(v))+'</label>').join('')))+
 chart(normalized,labels)+note('所選 '+a+' 日中連續可用 '+n+' 日，從 '+dp[0]+' 起設為 100，日報酬以主要成分股等權連乘。除權息採官方參考價並回調歷史價格，無法核實的轉換日不計入報酬。缺資料會出現斷線。')+
 grid(panel(h('成交額 · 億元')+chart([['成交額',lower.map(([a])=>valid(a)?a/1e8:null)]],labels,185))+panel(h('法人合計 · 張')+chart([['淨張數',lower.map(([,v])=>valid(v)?Math.round(v/1000):null)]],labels,185)))+historyNote())
}
function newsFor(a){
 const articles=D.news.filter(x=>a.includes(x[1]))
 return articles.map(([day,c,t,k])=>'<p>'+dim(esc(day))+' '+sl(c)+'　'+esc(t)+' '+ext(D.status.feeds[k]?.[3],'重大訊息')+'</p>').join('')||note('目前保存的近 30 日公告中尚無相符資料，未涵蓋的日期不代表沒有事件。')
}
function groupView(g){
 const x=R[g],m=G[g],a=member(g),all=member(g,true),tags=[...new Set(all.flatMap(c=>S[c].t))]
 const indicators=[['市值龍頭','總市值最高',s=>s.cap,yi],['成交最活躍','成交金額最高',s=>s.amt,yi],['今日最強','漲幅最高',s=>s.r[0],pct],['近五日最強','五日報酬最高',s=>s.r[1],pct],['外資買超','淨買超張數最多',s=>s.f>0?s.f:null,lots],['投信買超','淨買超張數最多',s=>s.i>0?s.i:null,lots],['爆量突破','量比 ≥ 2 且突破前 20 日高',s=>s.high&&s.vr>=2?s.vr:null,v=>fmt(v)+' 倍'],['相對落後','20 日相對大盤最低',s=>valid(s.rs)?-s.rs:null,v=>pp(-v)],['新高股','收盤突破前 20 日最高，按漲幅',s=>s.high?s.r[0]:null,pct],['連買股','法人連買至少 2 日，天數最長',s=>s.netDays>=2?s.netDays:null,v=>v+' 日']]
 const stats=[['主要成分',a.length+' 檔'],['市值',yi(x.cap)+' 億'],['今日等權',ink(x.r[0])],['近 5 日',ink(x.r[1])],['近 20 日',ink(x.r[3])],['成交額',yi(x.amt)+' 億'],['占比',fmt(x.share)+'%'],['上漲／下跌',integer(x.up)+' / '+integer(x.down)],['漲停／跌停',integer(x.upL)+' / '+integer(x.downL)],...['ma5','ma20','ma60'].map(k=>['站上 '+k.slice(2)+'MA',fmt(x[k],1)+'%']),['外資張',ink(x.f,lots(x.f))],['投信張',ink(x.i,lots(x.i))],['自營張',ink(x.dnet,lots(x.dnet))],['法人合計張',ink(x.net,lots(x.net))]]
 return panel(bar(h(star('g'+g)+' '+esc(m.name)+'　'+ink(x.r[0])),row(bt('back','← 返回')+go('#heat/'+g,'成分熱圖','btn')+go('#chain/'+g,'供應鏈','btn')+bt('copy','複製摘要','research')))+
 '<div id="research">'+metrics(stats)+note('漲跌有效 '+x.cnt+'/'+x.n+' 檔，法人涵蓋 '+x.fn+'/'+x.n+' 檔。每股僅按主要族群計一次。'+D.status.day+' 收盤。')+
 '<p>'+esc(m.product)+'。'+esc(m.supply)+'</p>'+(+g?'<p><b>動能與展望　</b>'+esc(m.driver)+'。追蹤成交占比 '+pp(x.pp)+' 與上漲廣度 '+fmt(x.width,1)+'% 能否同步持續。</p><p><b>台灣優勢　</b>'+esc(m.edge)+'　<b>國際同業　</b>'+esc(m.peers)+'</p><p><b>主要風險　</b>'+esc(m.risk)+'</p>':'')+
 row(tags.map(t=>go('#tag/'+t,esc(D.tags[t]),'tag')).join(' '))+note(ext(D.sources[m.key]?.[1],'櫃買中心產業價值鏈')+'　業務題材僅表示成分股涉及的環節。')+'</div>')+
 grid((+g?scoreBox(g):panel(h('待分類')+note('保留官方名冊，等待補足公司業務證據。')))+panel(h('量化指標股')+indicators.map(([t,why,f,format])=>{let c=order(a,c=>f(S[c]))[0];return list('<b>'+t+'</b><br>'+dim(why),c?sl(c)+'　'+format(f(S[c])):'—')}).join('')))+
 indexChart(g)+panel(details('近 30 天重大訊息與事件',newsFor(all),true)+details('海外同業與產業動態',keys(D.us).filter(k=>D.us[k].ids.includes(+g)).map(k=>go('#us/'+k,k+' · '+esc(D.us[k].logic))+((D.usNews?.[k]||[]).slice(0,2).map(([d,title,url,src])=>note(esc(d+' · '+src)+' '+ext(url,title))).join('')||note('本月暫無公告'))).join('')||note('未建立相關美股樣本。')))+
 panel(bar(h('完整成分股 · '+a.length),row(go('#stocks','同業比較','btn')+csv('group')))+stockTable(a,'group'))+
 (all.length>a.length?panel(bar(h('跨族群關聯 · '+(all.length-a.length)),csv('extra'))+note('次要業務或供應鏈交集，不重複計入上方統計。')+stockTable(all.filter(c=>S[c].g!=g),'extra')):'')
}
function evidence(c){
 const s=S[c],u=s.m==='上櫃'?'O':'L'
 return note(esc(s.basis)+' · 名冊 '+esc(s.rosterDay)+'　'+ext(D.rosters[u],'公司名冊')+'　'+ext(s.url,'公司官網')+'　'+ext(s.profile||(u==='L'?'https://www.twse.com.tw/pdf/ch/'+c+'_ch.pdf':'https://ic.tpex.org.tw/company_basic.php?stk_code='+c),'公司資料')+'　研究查核 '+D.checked)+
 s.roles.map(([k,p])=>note(ext(D.sources[k][1],D.sources[k][0])+' · '+esc(p)+' · '+D.sources[k][2])).join('')+
 s.refs.map(i=>{let [,t,cust,label,url]=D.evidence[i];return note((cust?'公開客戶 '+esc(cust)+' · ':'')+ext(url,label)+' · '+D.checked)}).join('')
}
function stockView(c){
 const s=S[c],u=keys(D.us).filter(k=>D.us[k].ids.some(g=>g===s.g||s.x.includes(g))),m=G[s.g]
 const fields=[['交易狀態',s.halt?'暫停交易':s.price?'收盤':'無報價／待核'],['收盤',fmt(s.price)],['漲跌',ink(s.chg,sign(s.chg))],...periods.map((v,i)=>[v,ink(s.r[i])]),['成交張',valid(s.vol)?integer(s.vol/1000):'—'],['成交億',yi(s.amt)],['市值億',yi(s.cap)],['市場／族群市值排名',integer(s.capRank)+' / '+integer(s.groupRank)],['融資增減張',sign(s.margin,0)],['融券增減張',sign(s.short,0)],['量比',fmt(s.vr)],...[5,10,20,60,120,240].map(i=>[i+'MA',fmt(s['ma'+i])]),['均線排列',s.maState||'—'],['K／D',fmt(s.k)+' / '+fmt(s.d)],['RSI 14',fmt(s.rsi)],['MACD · DIF',fmt(s.dif)],['訊號／柱差',fmt(s.macd)+' / '+fmt(s.osc)],['前 20 日高／低',fmt(s.hi20)+' / '+fmt(s.lo20)],['價位',s.high?'突破前高':s.low?'跌破前低':valid(s.hi20)?'區間內':'待補'],['距 52 週高／低',pct(s.h52)+' / '+pct(s.l52)]]
 return panel(bar(h(star('s'+c)+sl(c)),row(bt('back','← 返回')+bt('compare',pref.compare.includes(c)?'移出比較':'加入比較',c)+go('../?symbol='+c+'#stock','四面向研究與 PE','primary btn')))+note(esc(s.full)+' · '+s.m+' · '+s.o+' · '+(s.last||'無交易日'))+
 '<p>'+esc(s.activity||s.p||'業務待查核')+'</p>'+list('主要族群',gl(s.g))+list('其他關聯',s.x.map(gl).join('、')||'待查核')+list('業務題材',s.t.map(t=>go('#tag/'+t,esc(D.tags[t]),'tag')).join(' ')||'待查核')+list('供應鏈',esc(m.supply||'待查核'))+list('可比較同業',focusStocks(s.g,7).filter(v=>v!==c).map(sl).join('　'))+list('美股觀察',u.map(k=>go('#us/'+k,k)).join('　'))+details('分類、公開客戶與查核來源',evidence(c),true))+
 panel(h('價量與技術指標')+metrics(fields)+note('日線採權息回調。KD 9,3,3，RSI 14 採 Wilder 平滑，MACD 12,26,9。收盤價突破與 52 週新高分開計算。'))+
 panel(h('三大法人買賣超 · 張')+table('sflow',['f','i','dnet','net'],[['法人',null,k=>({f:'外資',i:'投信',dnet:'自營',net:'合計'})[k]],...['','5','20','Days'].map((key,i)=>[['今日','近 5 日','近 20 日','連續買賣超天數'][i],k=>s[k+key],k=>ink(s[k+key],i===3?sign(s[k+key],0):lots(s[k+key]))])]))+
 panel(h('財報與估值')+metrics([['月營收 · 千元',integer(s.sales)],['年增',pct(s.yoy)],['月增',pct(s.mom)],['累積營收 · 千元',integer(s.cum)],['累積 EPS',fmt(s.eps)],['毛利率',fmt(s.gm)+'%'],['營業利益率',fmt(s.op)+'%'],['ROE 近似',fmt(s.roe)+'%'],['本益比',fmt(s.pe)],['股價淨值比',fmt(s.pb)]])+financialNote(s))+panel(h('近 30 日重大訊息')+newsFor([c]))
}
function financialNote(s){return note('營收 '+(s.month||'待核')+' · EPS '+(s.q||'待核')+' · 利潤率 '+(s.iq||'待核')+' · 評價 '+(s.peDay||'待核')+'。ROE 近似＝累計歸母淨利／期末歸母權益，未年化。')}
function compareView(){
 const a=pref.compare.filter(c=>S[c])
 if(!a.length)return note('點選個股旁的「＋」可加入 2 至 5 檔股票比較。')
 return panel(bar(h('同業比較 · '+a.length+' / 5'),row(bt('clearCmp','清空')+csv('compare')))+row(a.map(c=>bt('compare',esc(S[c].n)+' ×',c)).join(''))+(a.length<2?note('再加入一檔個股即可比較。'):
 table('compare',a,[stockLink,easy('股價','price'),easy('市值億','cap',yi),easy('本益比','pe'),easy('股價淨值比','pb'),easy('營收年增','yoy',pct),easy('EPS','eps'),easy('毛利率 %','gm'),easy('營益率 %','op'),easy('ROE 近似 %','roe'),easy('法人張','net',lots),easy('相對大盤 20 日','rs',pp),...[1,3,4].map(i=>[periods[i],c=>S[c].r[i],c=>ink(S[c].r[i])]),easy('營收月份','month',esc),easy('EPS 季度','q',esc),easy('損益季度','iq',esc),easy('評價日','peDay',esc)])+note('ROE 近似＝年初至本季歸母淨利／期末歸母權益。不同產業報表格式有差異，缺值不視為零。')))
}
function database(){
 const a=codes.filter(c=>{let s=S[c];return (pref.market==='any'||s.m===pref.market)&&(pref.category==='any'||s.g==pref.category||s.x.includes(+pref.category))&&(pref.industry==='any'||s.o===pref.industry)&&(pref.tag==='any'||s.t.includes(+pref.tag))&&norm([c,s.n,s.full,s.activity,s.p].join(' ')).includes(norm(pref.query))})
 let options=arr=>Object.fromEntries(arr.map(v=>[v,v]))
 return compareView()+panel(bar(h('個股資料庫 · '+a.length+' 檔'),row(bt('pending','待分類 '+D.status.pending)+bt('reset','重設')+csv('stocks')))+row('<input data-field="query" value="'+esc(pref.query)+'" placeholder="代號、名稱或業務" size="16">'+opt('market',{any:'所有市場',...options(['上市','上櫃','創新板'])},'市場')+opt('industry',{any:'官方產業',...options([...new Set(codes.map(c=>S[c].o))])},'官方產業')+opt('category',{any:'所有族群',...gopts(true)},'族群')+opt('tag',{any:'所有題材',...Object.fromEntries(D.tags.map((t,i)=>[i,t]))},'題材'))+
 note('點代號或股名開啟原個股研究，點「資料」反查業務與供應鏈。族群篩選包含次要關聯。')+
 stockTable(a,'stocks',pageSize)+(a.length>pageSize?row(bt('next','再顯示 100 筆')+bt('allStocks','展開全部')):''))
}
function supply(){
 const g=+pref.chain,m=G[g],a=member(g,true),buckets={}
 for(let c of a){let s=S[c],name=s.roles.find(r=>r[0]===m.key)?.[1]||s.p||s.o;(buckets[name]??=[]).push(c)}
 let steps=({7:['晶片設計:2,3','晶片製造:1','晶片封裝:6','電路板與基材:9,10,11','系統組裝:7','散熱:8','電源:16','高速傳輸:13,14,32','基礎建設:17'],1:['設計:2,3','材料與設備:4,5','製造:1','封測:6','系統:7,34'],13:['磊晶、光纖與模組:13','共同封裝與製造:6,1','交換器:14','資料中心:7'],9:['玻纖與銅箔基板:11','電路板:9','載板:10','系統:7,34'],12:['晶圓:1','記憶體及控制器:12','封測:6','儲存與系統:7,34']})[g]
 const product=c=>list(sl(c)+' '+info(c)+'<br>'+dim(esc(S[c].activity||S[c].p||'產品待查核')),row((S[c].roles.slice(0,1).map(([k,s])=>ext(D.sources[k][1],D.sources[k][0])).join('')||ext(D.rosters[S[c].m==='上櫃'?'O':'L'],'名冊'))+' '+ext(S[c].profile||S[c].url,'公司資料')))
 let flow=steps?steps.map((s,i)=>{let [name,groups]=s.split(':'),gs=groups.split(','),items=[...new Set(gs.flatMap(v=>member(v,true)))];return details('<b class="step">'+(i+1)+'</b>'+name+'　'+dim(items.length+' 檔'),row(gs.map(gl).join(' '))+items.map(product).join(''))}).join(''):
 keys(buckets).map((name,i)=>details('<b class="step">'+(i+1)+'</b>'+esc(name)+'　'+dim(buckets[name].length+' 檔'),buckets[name].map(product).join(''))).join('')
 return panel(bar(h('產業供應鏈'),row(opt('chain',gopts(),'供應鏈')+go('#g/'+g,'研究 '+esc(m.name),'btn')))+row(m.supply.split('→').map(n=>dot(n)).join(' → '))+note('選擇環節查看所有主要及次要關聯股。產業位置表示產品用途，未經查證的公司間採購關係不予推論。點「資料」可反查每檔股票的同業、其他業務及來源。')+'<div class="chain">'+flow+'</div>')+
 panel(h('櫃買中心 · 原始產業鏈')+details('展開 '+keys(D.sources).length+' 項官方分類',keys(D.sources).map(k=>{let a=codes.filter(c=>S[c].roles.some(r=>r[0]===k))
 return details(esc(D.sources[k][0])+' · '+a.length+' 檔',ext(D.sources[k][1],D.sources[k][2]+' 來源')+a.map(c=>list(sl(c),esc(S[c].roles.filter(r=>r[0]===k).map(r=>r[1]).join('、')))).join(''))}).join('')))
}
function usPage(){
 const k=pref.us,us=D.us,x=us[k],latest=usRank()[0],report=D.report.us
 const direct=c=>S[c].refs.some(i=>D.evidence[i][2]===({NVDA:'NVIDIA',AMD:'AMD',AAPL:'Apple'})[k])
 let events=[...Object.values(report.events||{}),...Object.values(report.movers||{})].filter(v=>v&&(v.symbol||v.code)===k&&v.date===x.day)
 const headlines=D.usNews?.[k]||[]
 const dir=x.day!==latest?'尚無同日資料':x.pct>0?'檢查台股同業廣度是否擴張，並確認接單動能。':x.pct<0?'檢查台股是否同步轉弱，區分個別事件與產業壓力。':'留意下一次財報與資本支出指引。'
 return panel(bar(h('美台股連動'),row(opt('us',Object.fromEntries(keys(us).map(c=>[c,c+' '+us[c].n])),'美股')+csv('us')))+
 note('美國正式收盤 · 樣本 '+keys(us).filter(c=>us[c].day===latest).length+'/'+keys(us).length+' 檔同日。股價同向不等於供應或因果關係。')+
 '<h3>'+esc(k+' '+x.n)+'　'+fmt(x.price)+' USD　'+ink(x.pct)+'　'+dim(x.day||'暫無資料')+'</h3><p>'+esc(x.logic)+'。'+dir+'</p>'+
 note('個股漲跌原因　'+esc(events.map(v=>v.reason||v.cause).filter(Boolean).join(' · ')||'尚無可核實的單一原因。'))+
 row(ext('https://finance.yahoo.com/quote/'+k+'/','行情與新聞')+ext('https://www.nasdaq.com/market-activity/stocks/'+k.toLowerCase()+'/earnings','財報日程'))+
 details('近 30 日申報與公司新聞 · '+headlines.length,headlines.map(([d,title,link,src])=>note(esc(d+' · '+src)+' '+ext(link,title))).join('')||note('尚無已核實的申報或新聞。'),headlines.length>0&&headlines.length<=5)+note('申報及新聞依美國公布日列示，盤後公布的事件可能晚於報價時間。')+
 x.ids.map(g=>{let a=member(g,true),rel=a.filter(direct),corr=x.corr?.[g]
 return details(gl(g)+'　'+dot(k==='TSM'&&g===1?'同一發行人':rel.length?'含已核實供應關係':['PLTR','CEG','TSLA','RKLB','META','GOOGL','MSFT','AMZN'].includes(k)?'市場題材':'同業／產業連動')+'　'+dim(corr?'次日相關 '+fmt(corr[1])+' · '+corr[0]+' 組':'配對未滿 30 組或未核實'),(rel.length?row('直接關聯 '+rel.map(sl).join('　')):'')+row(a.map(sl).join('　')),false)}).join('')+
 note('相關係數以最近最多 60 組美國收盤報酬配對其後第一個台灣交易日。台灣連假取最後一個美股交易日，只作歷史描述。')+
 table('us',keys(us),[['代號／公司',c=>c,c=>go('#us/'+c,esc(c+' '+us[c].n))],['收盤 USD',c=>us[c].price,c=>fmt(us[c].price)],['漲跌幅',c=>us[c].pct,c=>ink(us[c].pct)],['交易日',c=>us[c].day],['追蹤分類',c=>us[c].sector],['對應族群',null,c=>us[c].ids.map(gl).join('　')]]))+
 panel(h('晨報事件 · '+D.report.day)+note(esc(report.summary))+sources(report)+(D.report.themes.tables||[]).flatMap(t=>t.rows).map(r=>'<p>'+esc(r.join(' · '))+'</p>').join('')+sources(D.report.themes))
}
const alertNames=['成交量超過前 20 日均量（倍）','成交占比增加（百分點）','上漲廣度超過（%）','站上 20MA 超過（%）','外資連買（日）','投信連買（日）','外資與投信均買超（張）','突破前 20 日高點（檔）','創 52 週新高（檔）','單日評分增加（分）','創高但量比低於（倍）','法人買超且絕對漲跌小於（%）']
function alertsResult(g,k,n){
 const a=member(g),x=R[g],attrs=['vr','pp','width','ma20','fDays','iDays',null,null,null,'ds']
 let filter=[s=>s.vr>n,s=>s.amt>0,s=>s.r[0]>0,s=>s.price>s.ma20,s=>s.fDays>=n,s=>s.iDays>=n,s=>s.f>n*1000&&s.i>n*1000,s=>s.high,s=>s.new52,s=>s.r[0]>0,s=>s.high&&valid(s.vr)&&s.vr<n,s=>s.net>0&&valid(s.r[0])&&Math.abs(s.r[0])<n][k]
 let selected=a.filter(c=>filter(S[c])),v=x[attrs[k]],ok=valid(v)&&([0,2,3].includes(k)?v>n:v>=n),msg=fmt(v)
 if(k===6){ok=x.f>n*1000&&x.i>n*1000;msg='外資 '+lots(x.f)+'、投信 '+lots(x.i)+' 張'}
 if(k===7||k===8||k===10){ok=selected.length>=([7,8].includes(k)?Math.max(n,1):1);msg=selected.length+' 檔'}
 if(k===11){ok=x.net>0&&valid(x.pct)&&Math.abs(x.pct)<n;msg=lots(x.net)+' 張 · '+pct(x.pct)}
 if(!ok)return ''
 let sel=selected.length?selected:focusStocks(g)
 return details(esc(group(g))+'　'+dot(msg)+'　'+dim(D.status.day),gl(g)+'　'+dim(selected.length?'符合條件或貢獻個股':'族群合計達標，列主要成交股')+sel.map(c=>{let s=S[c];return list(sl(c),[fmt(s.vr)+' 倍',yi(s.amt)+' 億',pct(s.r[0]),fmt(s.price)+'／MA20 '+fmt(s.ma20),integer(s.fDays)+' 日',integer(s.iDays)+' 日',lots(s.f)+'／'+lots(s.i)+' 張',fmt(s.price)+' > '+fmt(s.hi20),'距高點 '+pct(s.h52),pct(s.r[0]),fmt(s.price)+' · '+fmt(s.vr)+' 倍',lots(s.net)+' 張 · '+pct(s.r[0])][k])}).join(''))
}
function alarms(){
 const k=+pref.alarm,n=pref.threshold[k]
 const results=ids.map(g=>alertsResult(g,k,n)).filter(Boolean)
 return panel(bar(h('異常偵測'),dot(results.length+' 群符合'))+row(opt('alarm',alertNames,'偵測條件')+'<input id="threshold" aria-label="條件門檻" type="number" step="any" min="0" value="'+Number(n)+'">'+bt('apply','套用','', 'primary'))+note(D.status.day+' 收盤 · 占比與籌碼採族群合計，突破以個股逐一檢查。缺值不參加篩選，未以盤中成交量對比全日均量。')+results.join(''))
}
function watch(){
 const l=activeList()
 return panel(bar(h('自選觀察'),row(opt('list',pref.lists.map(a=>a.name),'自選清單')+bt('addList','＋ 新清單')+bt('rename','改名')))+
 row('<input id="addWatch" placeholder="代號、名稱或族群" list="watchOptions"><datalist id="watchOptions">'+ids.map(g=>'<option value="'+esc(group(g))+'">').join('')+codes.map(c=>'<option value="'+c+' '+esc(S[c].n)+'">').join('')+'</datalist>'+bt('addWatch','加入','','primary')+bt('backup','匯出備份')+bt('import','匯入')+'<input type="file" hidden id="backupFile" accept=".json">')+
 note('清單與研究備註僅存在此瀏覽器。條件依網站最近一次收盤資料判斷，不發送通知。'))+
 (l.items.length?grid(l.items.map((o,i)=>{
 const c=o.key.slice(1),isG=o.key[0]==='g',s=isG?R[c]:S[c]
 if(!s)return panel(esc(o.key)+' 已移出現行名冊 '+bt('remove','移除',i))
 let options=isG?['不設條件','漲幅 ≥','跌幅 ≥','強弱分 ≥','量比 ≥']:['不設條件','漲幅 ≥','跌幅 ≥','股價 ≥','股價 ≤','量比 ≥']
 let vals=isG?[null,s.r[0],valid(s.r[0])?-s.r[0]:null,s.score,s.vr]:[null,s.r[0],valid(s.r[0])?-s.r[0]:null,s.price,s.price,s.vr]
 let ok=valid(vals[o.rule])&&o.val!==''&&valid(+o.val)&&(!isG&&o.rule==4?vals[o.rule]<=+o.val:vals[o.rule]>=+o.val)
 const field=k=>' data-item="'+i+'" data-prop="'+k+'" '
 return panel(bar(h((isG?gl(c):sl(c))+' '+ink(s.r[0])),row(bt('move','↑',i+'|-1')+bt('move','↓',i+'|1')+bt('remove','移除',i)))+
 note((isG?'強度第 '+integer(s.rank)+' · 排名變化 '+sign(s.dr,0):'收盤 '+fmt(s.price)+' · '+group(s.g))+'　'+(ok?dot('符合觀察條件'):''))+
 row('<select aria-label="條件"'+field('rule')+'>'+options.map((v,j)=>'<option value="'+j+'" '+(o.rule==j?'selected':'')+'>'+v+'</option>').join('')+'</select><input aria-label="門檻" type="number" step="any" placeholder="門檻"'+field('val')+'value="'+esc(o.val)+'">'+(isG?'':'<label>觀察價 <input type="number" step="any"'+field('price')+'value="'+esc(o.price)+'"></label>'))+
 '<textarea placeholder="研究備註" style="margin-top:12px"'+field('memo')+'>'+esc(o.memo)+'</textarea>')
 }).join('')):panel(note('尚無收藏。請在此加入族群或個股，或點選排行與清單上的星號。')))
}
function favorite(key,add=false){
 if(!/^(s[1-9]\d{3}|g\d{1,2})$/.test(key))return
 const l=activeList(),i=l.items.findIndex(x=>x.key===key)
 if(i>=0&&!add){if(l.items[i].memo&&!confirm('移除收藏與這筆研究備註？'))return;l.items.splice(i,1)}
 if(i<0)l.items.push({key,rule:0,val:'',price:'',memo:''})
 save();toast(i>=0&&!add?'已移除':'已加入 '+l.name)
}
function statusView(){
 let s=D.status,missing=codes.filter(c=>!S[c].price),pending=codes.filter(c=>!S[c].g)
 return panel(h('資料完整度與來源')+metrics([['普通股',codes.length],['有效收盤',s.quoted],['已分類',s.stocks-s.pending],['待分類',s.pending],['官方價值鏈有記錄',s.roles],['產品／業務線索',s.business],['已套用題材',s.tagUsed+' / '+s.tags],['當日法人明細',s.flow]])+
 note('收盤行情，不提供即時逐筆報價。台北時間 '+esc(s.asOf)+'。名冊保留尚未成交、停牌及待核股票，無報價不推定為停牌。')+
 (s.markets?row(keys(s.markets).map(k=>dot(k+' '+s.markets[k])).join(' '))+list('美股追蹤 · '+esc(s.usDay),s.usSameDay+' / '+keys(D.us).length+' 同日收盤')+list('近月美股申報與公司新聞',s.usEvents+' 筆 · 含 SEC 申報 '+s.usFilings+' 筆')+list('近月台股重大訊息',s.news+' 筆')+details('各欄位有效家數',keys(s.technical).map(k=>list(({h52:'52 週高低',net5:'5 日法人',net20:'20 日法人',vr:'量比',gm:'毛利率',yoy:'營收年增'})[k]||k.toUpperCase(),integer(s.technical[k])+' / '+integer(codes.length))).join('')):'')+
 keys(s.dates).map(k=>list(ext(s.urls[k],({L:'證交所收盤',O:'櫃買收盤',F:'上市法人',G:'上櫃法人',M:'上市資券',N:'上櫃資券'})[k]),(s.dates[k]||'暫無資料')+' '+(s.coverage[k]?s.coverage[k]+' 日':''))).join('')+
 keys(s.feeds).map(k=>list(ext(s.feeds[k][3],(k[0]==='L'?'上市':'上櫃')+({income:'綜合損益',balance:'資產負債',sales:'營收',news:'重大訊息',stop:'停復牌',pe:'估值',earn:'EPS'})[k.slice(1)]),s.feeds[k][0]+' · '+s.feeds[k][2]+' 筆')).join('')+
 details('待分類 '+pending.length+' 檔',row(pending.map(sl).join(' ')))+details('無有效收盤 '+missing.length+' 檔',row(missing.map(c=>sl(c)+(S[c].halt?'（停牌）':'')).join(' ')))+
 details('未取得兩市完整成交量額的交易日 '+s.gaps.length,note(s.gaps.join('、')||'無')+note('僅有備援價格 '+s.fallback.join('、')))+details('最近批次異常與重試記錄',note(esc((s.attempt||s.asOf)))+note(esc(s.errors.join(' · ')||'本次彙整無新增異常')))+historyNote())
}
function render(keep=false){
 let [page,arg]=path()
 const main=({g:'overview',s:'stocks',tag:'flow'})[page]||page||'overview'
 if(!keep){window.scrollTo(0,0);currentDay=-1;pageSize=80}
 if(page==='chain'&&+arg&&G[arg])pref.chain=arg
 if(page==='us'&&Object.hasOwn(D.us,arg))pref.us=arg
 if(page==='tag'&&/^\d+$/.test(arg)&&Object.hasOwn(D.tags,arg))pref.theme=arg
 $('tabs').innerHTML=keys(tabs).map(k=>go('#'+k,tabs[k],main===k?'on':'')).join('')
 tableRows={}
 let html=''
 if(page==='g'&&Object.hasOwn(R,arg))html=groupView(arg)
 else if(page==='s'&&Object.hasOwn(S,arg))html=stockView(arg)
 else if(page==='tag'&&/^\d+$/.test(arg)&&Object.hasOwn(D.tags,arg))html=panel(bar(h(esc(D.tags[arg])),bt('back','← 返回'))+themeSummary(+arg))
 else if(page==='heat')html=heat(Object.hasOwn(R,arg)?arg:undefined)
 else if(page==='flow')html=flow()
 else if(page==='rotation')html=rotation()
 else if(page==='chain')html=supply()
 else if(page==='us')html=usPage()
 else if(page==='watch')html=watch()
 else if(page==='stocks')html=database()
 else if(page==='status')html=statusView()
 else html=overview()
 const old=keep?[...document.querySelectorAll('details')].map(d=>d.open):[],positions=keep?[...document.querySelectorAll('.scroll,.chartbox')].map(d=>[d.scrollLeft,d.scrollTop]):[],fs=[...document.querySelectorAll('.panel')].indexOf(document.querySelector('.full'))
 app.innerHTML=html
 if(keep){
  document.querySelectorAll('details').forEach((d,i)=>{if(old[i]!=null)d.open=old[i]})
  document.querySelectorAll('.scroll,.chartbox').forEach((d,i)=>{if(positions[i])d.scrollTo(...positions[i])})
  if(fs>=0)document.querySelectorAll('.panel')[fs]?.classList.add('full')
 }
 if(Object.hasOwn(tabs,page)){pref.last=page;save()}
}
function download(name,data,type){
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([data],{type}))
 a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)
}
function exportFile(id){
 let [a,cols]=tableRows[id],tmp=document.createElement('div')
 function cell(t){
  tmp.innerHTML=t;tmp.querySelectorAll('button,.tag:not(:only-child)').forEach(x=>x.remove())
  let s=tmp.textContent.trim()
  if(/^[=+\-@]/.test(s)&&!/^[-+][\d,.]+(%| pp)?$/.test(s))s="'"+s
  return '"'+s.replaceAll('"','""')+'"'
 }
 let rows=[[...cols.map(c=>c[0]),'交易日'],...a.map((x,i)=>[...cols.map(([,f,v])=>v?v(x,i):esc(f?.(x))),id==='us'?D.us[x].day||'待補':D.status.day])]
 download('MarketBrief-'+id+'-'+D.status.day+'.csv','\ufeff'+rows.map(r=>r.map(cell).join(',')).join('\r\n'),'text/csv;charset=utf-8')
}
async function copy(id){
 const clone=$(id).cloneNode(true);clone.querySelectorAll('details').forEach(d=>d.open=true)
 clone.querySelectorAll('a').forEach(a=>{if(a.target==='_blank')a.append(' '+a.href)})
 clone.style='position:absolute;left:-3000px;width:1000px';document.body.append(clone)
 let msg='Market Brief　'+(id==='research'?group(path()[1]):'今日族群觀察')+' · '+D.status.day+'\n'+clone.innerText+'\n'+location.href
 clone.remove()
 try{await navigator.clipboard.writeText(msg);toast('已複製研究筆記')}catch{let t=document.createElement('textarea');t.value=msg;document.body.append(t);t.select();let ok=document.execCommand('copy');t.remove();if(!ok)download('MarketBrief.txt',msg,'text/plain');toast(ok?'已複製研究筆記':'已將筆記存成文字檔')}
}
function stopPlay(){clearInterval(play);play=null}
function startPlay(){
 if(play){stopPlay();return}
 let frames=T.map((_,i)=>i).filter(i=>(pref.sel.length?pref.sel:ids).some(g=>valid(H[g][i].mom)))
 if(frames.length<2){toast('至少需要兩個有效輪動日');return}
 if(currentDay<0||currentDay>=frames.at(-1))currentDay=frames[Math.max(0,frames.length-20)]
 play=setInterval(()=>{let next=frames.find(i=>i>currentDay);if(next==null)stopPlay();else currentDay=next;render(true)},900)
}
function resetDB(){Object.assign(pref,{category:'any',industry:'any',market:'any',tag:'any',query:''});pageSize=80}
function addWatch(){
 let v=norm($('addWatch').value),c=codes.find(c=>v===c||v===norm(S[c].n)||v===norm(c+' '+S[c].n)),g=ids.find(g=>v===norm(group(g)))
 if(c||g)favorite(c?'s'+c:'g'+g,true);else toast('請從清單選取股票或族群')
}
async function restoreFile(file){
 if(!file||file.size>2000000)return toast('備份檔過大或無效')
 try{
  const v=JSON.parse(await file.text())
  if(v.format!=='MarketBrief-2'||!Array.isArray(v.lists)||!v.lists.length)throw Error()
  let lists=v.lists.map(l=>({name:String(l.name).slice(0,50),items:l.items.map(x=>{
   if(!/^(s[1-9]\d{3}|g\d{1,2})$/.test(x.key))throw Error()
   return {key:x.key,rule:Number(x.rule)||0,memo:String(x.memo||''),val:String(x.val??''),price:String(x.price??'')}
  })}))
  pref.list=pref.lists.length;pref.lists.push(...lists);save();render();toast('已匯入，保留原清單')
 }catch{toast('備份格式無法辨識，保留目前資料')}
}
app.addEventListener('click',e=>{
 let b=e.target.closest('button[data-act]');if(!b)return
 let {act,arg}=b.dataset,[k,val]=arg.split('|'),scroll=window.scrollY
 if(act==='full'){b.closest('.panel').classList.toggle('full');b.textContent=b.closest('.full')?'退出全螢幕':'全螢幕';return}
 if(act==='copy')return copy(arg)
 if(act==='csv')return exportFile(arg)
 if(act==='back'){if(context)history.back();else location.hash='overview';return}
 if(act==='sort'){
  let sort=sortBy[k]
  sortBy[k]=[+val,sort?.[0]===+val?-sort[1]:-1]
 }
 if(act==='more')pref.more=!pref.more
 if(act==='favorite')favorite(arg)
 if(act==='pick')pref[k]=+val
 if(act==='play')startPlay()
 if(act==='today'){stopPlay();currentDay=-1}
 if(act==='allGroups')pref.sel=[]
 if(act==='topGroups')pref.sel=topK('amt',10)
 if(act==='apply'){let v=$('threshold').value;if(!v||!valid(+v)||+v<0)return toast('請輸入有效門檻');pref.threshold[+pref.alarm]=+v}
 if(act==='next')pageSize+=100
 if(act==='allStocks')pageSize=Infinity
 if(act==='reset'||act==='pending'){resetDB();if(act==='pending')pref.category='0'}
 if(act==='compare'){
  if(pref.compare.includes(arg))pref.compare=pref.compare.filter(x=>x!==arg)
  else if(pref.compare.length<5)pref.compare.push(arg)
  else return toast('最多可選五檔')
  toast('比較清單 '+pref.compare.length+' / 5 · 個股資料庫查看')
 }
 if(act==='clearHold')pref.hold=[]
 if(act==='clearCmp')pref.compare=[]
 if(act==='addList'||act==='rename'){
  let name=prompt('自選清單名稱',act==='rename'?activeList().name:'')?.trim().slice(0,50)
  if(!name)return
  if(act==='addList'){pref.lists.push({name,items:[]});pref.list=pref.lists.length-1}
  else activeList().name=name
 }
 if(act==='addWatch')addWatch()
 if(act==='move'){let a=activeList().items,j=+k+(+val);if(a[j])a.splice(j,0,a.splice(+k,1)[0])}
 if(act==='remove')favorite(activeList().items[+arg].key)
 if(act==='backup')return download('MarketBrief-watch.json',JSON.stringify({format:'MarketBrief-2',lists:pref.lists},null,2),'application/json')
 if(act==='import')return $('backupFile').click()
 save();render(true);window.scrollTo(0,scroll)
})
app.addEventListener('change',e=>{
 let t=e.target,{field,check,hold,item,prop}=t.dataset
 if(t.id==='backupFile')return restoreFile(t.files[0])
 if(t.id==='playday'){stopPlay();currentDay=+t.value}
 else if(field){
  if(field==='chain'&&path()[1])history.replaceState(null,'','#chain')
  if(field==='us'&&path()[1])history.replaceState(null,'','#us')
  pref[field]=['list','period','mode','sort','alarm','chain'].includes(field)?+t.value:t.value
  if(field==='sort')delete sortBy.rank
  if(['market','query','category','industry','tag'].includes(field))pageSize=80
 }else if(check){
  let set=new Set(pref.sel.length?pref.sel:ids);if(t.checked)set.add(check);else set.delete(check)
  pref.sel=[...set]
 }else if(hold){
  if(t.checked&&pref.hold.length>=5){t.checked=false;return toast('最多選五個比較族群')}
  pref.hold=t.checked?[...pref.hold,hold]:pref.hold.filter(x=>x!==hold)
 }else if(item!=null){activeList().items[item][prop]=t.value;if(prop==='memo'){save();return}}
 else return
 save();render(true)
})
app.addEventListener('input',e=>{
 let t=e.target,{item,prop,field}=t.dataset
 if(item!=null){activeList().items[item][prop]=t.value;save()}
 if(field==='query'||field==='search'){
  let p=t.selectionStart;pref[field]=t.value;pageSize=80;save()
  if(e.isComposing)return
  render(true);let input=app.querySelector('[data-field="'+field+'"]');input.focus({preventScroll:true});input.setSelectionRange(p,p)
 }
})
for(let ev of ['pointerover','focusin'])app.addEventListener(ev,e=>{let a=e.target.closest('[data-tip]');if(a&&$('tip'))$('tip').textContent=a.dataset.tip})
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('matches').hidden=true;document.querySelector('.full [data-act=full]')?.click()}})
$('jump').oninput=()=>{
 let v=norm($('jump').value),box=$('matches')
 if(!v||!D)return box.hidden=true
 let matches=[...ids.filter(g=>norm(group(g)).includes(v)).map(g=>go('#g/'+g,esc(group(g))+dim('族群'))),...codes.filter(c=>norm(c+S[c].n+S[c].full).includes(v)).slice(0,10).map(c=>go('../?symbol='+c+'#stock',esc(c+' '+S[c].n)+dim(group(S[c].g)))),...D.tags.flatMap((t,i)=>norm(t).includes(v)?[go('#tag/'+i,esc(t)+dim('題材'))]:[])]
 box.innerHTML=matches.slice(0,12).join('')||dim('查無符合項目');box.hidden=false
}
$('jump').onkeydown=e=>{if(e.key==='Enter')$('matches').querySelector('a')?.click()}
document.addEventListener('click',e=>{if(e.target!==$('jump'))$('matches').hidden=true})
window.addEventListener('hashchange',()=>{stopPlay();context=true;$('jump').value='';if(D)render()})
async function init(){
 try{
 let data,cached=false
 const key=new URL('../data/sectors/radar.json',location.href).href
 try{
  const res=await fetch(key,{cache:'no-cache',signal:AbortSignal.timeout?.(20000)})
  if(!res.ok)throw Error('HTTP '+res.status)
  const copy=res.clone()
  data=await res.json()
  if(!(data.status?.quoted>=1800&&data.history&&data.stocks&&data.days?.at(-1)===data.status.day))throw Error('資料版本不完整')
  if('caches' in window)caches.open('mb-radar-valid-v1').then(async c=>{
   const old=await c.match(key)
   if(!old||(await old.json()).status.asOf<=data.status.asOf)await c.put(key,copy)
  }).catch(()=>{})
 }catch(e){
  const old=await (await caches.open('mb-radar-valid-v1')).match(key)
  if(!old)throw e
  data=await old.json();cached=true
 }
 D=data;S=D.stocks;R=D.ranks;H=D.history;G=D.groups;T=D.days;ids=keys(R).filter(g=>+g);codes=keys(S)
 if(!Object.hasOwn(D.us,pref.us))pref.us='NVDA'
 pref.hold=pref.hold.filter(i=>ids.includes(i));pref.sel=pref.sel.filter(i=>ids.includes(i))
 if(!location.hash&&Object.hasOwn(tabs,pref.last))history.replaceState(null,'','#'+pref.last)
 $('stamp').innerHTML='<i class="pill"></i><strong>'+D.status.day+' 收盤</strong>　'+ids.length+' 族群 · '+integer(codes.length)+' 檔　'+go('#status','資料狀態 ↗')+((cached||!navigator.onLine)?note('連線異常，使用本機最後有效快照 '+D.status.day):'')+(D.status.latest>D.status.day?note('兩市資料未齊，保留上一份完整收盤。'):'')+(D.status.flowDay&&D.status.flowDay<D.status.day?note('本日兩市法人資料尚未齊備。上次完整資料 '+D.status.flowDay+'，可至資金流向查看。'):'')
 $('foot').innerHTML=go('#status','資料完整度與異常清單')+'　更新 '+esc(D.status.asOf.replace('T',' ').slice(0,16))+'（台北） · 網站採收盤快照，非即時行情。'+note('來源為 '+ext(D.rosters.L,'臺灣證券交易所')+'、'+ext(D.rosters.O,'櫃買中心')+'、'+ext('https://ic.tpex.org.tw/','產業價值鏈')+'、公開資訊觀測站與原晨報。'+ext('https://data.gov.tw/license','政府資料開放授權條款 1.0'))+
 note('¹ 昨收 × 普通股數，上市缺當日股數時採最新名冊估算，價格基準變更且股數不明者排除。相對強弱基準為加權指數。漲跌停以 10% 與交易升降單位推算。— 代表待查核、樣本不足或無適用資料。')
 render()
 }catch(e){console.error(e);app.innerHTML=panel(h('無法載入有效的族群快照')+note('請稍後重新整理。既有晨報可繼續閱讀。')+go('../#brief','開啟晨報','btn'))}
}
init()
