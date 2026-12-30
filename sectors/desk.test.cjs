// Run with node sectors/desk.test.cjs [MI_INDEX.json [T86.json]].
// The optional arguments are unmodified official responses, not live dependencies.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path')
const load=name=>JSON.parse(fs.readFileSync(name,'utf8'))
const data=load(path.join(__dirname,'../data/sectors/radar.json'))
const js=fs.readFileSync(path.join(__dirname,'desk.js'),'utf8')
const {deskRotation,deskScreen,taipeiClock,parseListedQuote,parseListedFlow}=vm.runInNewContext(js+'\n;({deskRotation,deskScreen,taipeiClock,parseListedQuote,parseListedFlow})')
assert.equal(taipeiClock(new Date('2026-12-29T16:01Z')).day,'2026-12-30')
assert.equal(taipeiClock(new Date('2026-12-30T05:35Z')).hm,'13:35')
for(const n of [1,5,20]){
 const x=deskRotation(data,n),seen=new Set()
 assert.equal(x.from,data.days.at(-1-n))
 for(const r of [...x.more,...x.less]){
  assert(!seen.has(r.id)&&+r.id)
  const h=data.history[r.id]
  assert(Math.abs(r.delta-(h.at(-1).share-h.at(-1-n).share))<.00001)
  seen.add(r.id)
 }
 assert(x.more.every((r,i)=>r.delta>0&&(!i||r.delta<=x.more[i-1].delta)))
 assert(x.less.every((r,i)=>r.delta<0&&(!i||r.delta>=x.less[i-1].delta)))
}
for(const period of [1,3]){
 const cuts=deskScreen(data,{period})
 assert.equal(new Set([...cuts.leaders,...cuts.catching].map(x=>x.code)).size,cuts.leaders.length+cuts.catching.length)
 for(const {id,code,delta} of [...cuts.leaders,...cuts.catching]){
  const s=data.stocks[code]
  assert(cuts.strong.has(id)&&String(s.g)===id&&s.r[period]!=null)
  assert(s.price>s.ma5&&s.vr>=1&&s.amt>=1e7&&s.last===data.status.day)
  assert(delta>0||delta<=-3&&s.r[0]>0)
 }
 const bench=data.bench.slice()
 bench[period]=null
 assert.equal(deskScreen({...data,bench},{period}).eligible.size,0)
 console.log(data.status.day,period===1?'5d':'20d',cuts.strong.size,cuts.leaders.length,cuts.catching.length)
}
const toISO=compact=>compact.replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3')
assert.throws(()=>parseListedQuote({},data.status.day,data.stocks))
assert.equal(parseListedFlow(null,data.status.day,data.stocks),null)
if(process.argv[2]){
 const input=load(process.argv[2]),day=toISO(input.date)
 const result=parseListedQuote(input,day,data.stocks)
 assert.throws(()=>parseListedQuote(input,'',data.stocks))
 assert.throws(()=>parseListedQuote({...input,tables:[]},day,data.stocks))
 assert(Object.keys(result.quotes).every(c=>['上市','創新板'].includes(data.stocks[c].m)))
 console.log('TWSE quote batch',day,Object.keys(result.quotes).length)
}
if(process.argv[3]){
 const input=load(process.argv[3]),day=toISO(input.date)
 const result=parseListedFlow(input,day,data.stocks)
 assert.equal(parseListedFlow(input,'',data.stocks),null)
 assert.equal(parseListedFlow({...input,data:[]},day,data.stocks),null)
 assert(Object.keys(result).length>=650)
 if(day===data.status.flowDay)for(const [c,x] of Object.entries(result)){
   const s=data.stocks[c]
   if(s.net!=null)assert.equal(x.net,s.net)
 }
 console.log('TWSE institutional batch',day,Object.keys(result).length)
}
console.log('Sector research data checks passed')
