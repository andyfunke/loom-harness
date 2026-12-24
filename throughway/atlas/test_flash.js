const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const page=fs.readFileSync(__dirname+'/index.html','utf8')
const slice=(a,b)=>page.slice(page.indexOf(a),page.indexOf(b,page.indexOf(a)))
const r=require('./rail.json'),book=require('./io.json'),sample=require('./adapter.snapshot.json')
const api=vm.runInNewContext([
 slice('function buildTrace(','function traceCone('),
 slice('const clades=[','const constructionState='),
 slice('const lensNames=','function removeAnalysis('),
 slice('function splitPaths(','function flashUI('),
 '({analyzeLens,stableSuggestion,freshLens,splitPaths,lensHorizons,cladePaths,fireLens,recent:()=>recent})'
].join('\n'),{r,m:{revision:book.revision}})
const state=api.freshLens(),paths=book.links.map(e=>[e])
for(let mask=0;mask<1024;mask++){
 state.on=Array.from({length:10},(_,i)=>i).filter(i=>mask&(1<<i))
 const a=api.analyzeLens(state,paths,book,null)
 const rec=api.stableSuggestion(a,state)
 assert(rec.reason)
 assert.equal(api.stableSuggestion(a,state),rec)
 assert(a.keep.length?a.keep.includes(rec.id):rec.action==='relax')
}
function checkTree(ps){
 if(ps.length===1)return 1
 const split=api.splitPaths(ps)
 assert(split&&split.count>0&&split.count<ps.length)
 const yes=ps.filter(split.hit),no=ps.filter(p=>!split.hit(p))
 assert.equal(yes.length,split.count)
 return checkTree(yes)+checkTree(no)
}
assert.equal(checkTree(paths),104)
assert.equal(checkTree(api.cladePaths(book.links,{mode:3})),331)
const st=api.freshLens()
api.fireLens(st,0);api.fireLens(st,3);api.fireLens(st,0)
assert.equal(api.recent().join(','),'0,3')
st.comparison=sample
assert.equal(api.analyzeLens(st,paths,book,sample).keep.length,0)
const row=api.analyzeLens(api.freshLens(),paths,book,sample).seen[0]
assert.equal(api.lensHorizons([row]).state,'seek')
const observed={...row,status:'consumed'}
assert.equal(api.lensHorizons([row,observed]).state,'trace')
assert.equal(api.lensHorizons([row,{...observed,rev:'different'}]).state,'seek')
assert.equal(api.lensHorizons([row,{...observed,alarm:true}]).state,'reconcile')
console.log('All 1,024 stacks, 104 route leaves, 331 bridge leaves, recency, comparison and recipient checks passed')
const dep={...row,id:row.d.record.recipient,status:'qualified',d:{...row.d,record:{...row.d.record,input_revision_refs:[row.rev]}}}
assert.equal(api.lensHorizons([row,observed],[row,observed,dep]).state,'advance')
dep.d.record.epoch='other'
assert.equal(api.lensHorizons([row,observed],[row,observed,dep]).state,'trace')
