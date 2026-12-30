// Run against an actual verified snapshot with node sectors/insights.test.cjs.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const D=require('../data/sectors/radar.json'),S=D.stocks,H=D.history,R=D.ranks
const code=fs.readFileSync(__dirname+'/insights.js','utf8')
const box={D,S,H,R,valid:Number.isFinite,mean:a=>a.reduce((s,x)=>s+x,0)/a.length,
 fmt:String,lots:x=>String(x/1000),quadrant:r=>r?.rs==null||r?.mom==null?'待補':String(r.rs>=0)+String(r.mom>=0)}
const {instRuns,runStocks,signalList}=vm.runInNewContext(code+'\n;({instRuns,runStocks,signalList})',box)
const t=D.days.indexOf(D.status.flowDay)
for(const k of ['f','i','net','both'])for(const sign of [1,-1])for(const days of [2,3,5,10,20]){
 const rows=instRuns(D,k,sign,days),fields=k==='both'?['f','i']:[k]
 assert.equal(new Set(rows.map(r=>r.id)).size,rows.length)
 for(const [g,h] of Object.entries(H)){
  if(!Number(g))continue
  let n=0,total=0
  for(const v of h.slice(0,t+1).reverse()){
   if(fields.some(f=>!Number.isFinite(v[f])||v[f]*sign<=0))break
   n++
   for(const f of fields)total+=v[f]
  }
  const rec=rows.find(x=>x.id===g)
  assert.equal(Boolean(rec),n>=days)
  if(rec){
   assert.equal(rec.days,n);assert.equal(rec.total,total)
   assert.equal(rec.from,D.days[t-n+1])
  }
 }
 const stocks=runStocks(D,k,sign,days,'all')
 const expected=Object.entries(S).filter(([c,s])=>D.status.flowDay===D.status.day&&s.g&&fields.every(f=>s[f+'Days']*sign>=days))
 assert.deepEqual(new Set(stocks.map(x=>x.code)),new Set(expected.map(([c])=>c)))
}
const listed=Object.entries(S).filter(([c,s])=>s.last===D.status.day&&!s.halt)
const items=Object.keys(S).map(c=>({key:'s'+c}))
for(const [type,rule] of Object.entries({
 ma:s=>s.cross5||s.cross20,
 flow:s=>D.status.flowDay===D.status.day&&['f','i','net'].some(k=>s[k]>0&&Number.isFinite(s[k+'Prev'])&&s[k+'Prev']<=0),
 volume:s=>s.vr>=2
})){
 const rows=signalList(items,type,2)
 assert.deepEqual(new Set(rows.map(x=>x.code)),new Set(listed.filter(([,s])=>rule(s)).map(([c])=>c)))
 console.log('Individual watch signals',type,rows.length)
}
if(t>0){
 const lag={...D,status:{...D.status,flowDay:D.days[t-1]}}
 assert.equal(runStocks(lag,'f',1,3,'all').length,0)
 const previous=box.D
 box.D=lag
 assert.equal(signalList(items,'flow',2).length,0)
 box.D=previous
 const lead=instRuns(D,'f',1,2)[0]
 if(lead){
  const group=H[lead.id].slice()
  group[t-1]={...group[t-1],f:null}
  const gap={...D,history:{...H,[lead.id]:group}}
  assert.equal(instRuns(gap,'f',1,2).some(x=>x.id===lead.id),false)
 }
}
console.log('Institutional streaks, signal coverage and missing-session guards passed')
