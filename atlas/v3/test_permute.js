const assert=require('node:assert/strict')
const page=require('node:fs').readFileSync(__dirname+'/index.html','utf8')
const {buildTrace,permuteGraph,emitPermutation}=require('node:vm').runInNewContext(page.slice(page.indexOf('function scanInference('),page.indexOf('function clearTrace('))+';({buildTrace,permuteGraph,emitPermutation})')
const rules={up:true,down:true,shared:true,peers:true}
const records=require('./example.json').records
const graph=buildTrace([...records,{kind:'collision',record:{participants:['demo/code#1','demo/tests#1']}}])
const hits=graph.alerts.filter(a=>a.category==='Collision').map(a=>a.x)
assert.equal(hits.length,2)
const result=permuteGraph(graph,hits[0],hits,rules)
assert.equal(result.selected.size,6)
assert.equal(result.held,false)
assert.equal(permuteGraph(graph,hits[0],hits,{...rules,up:false,down:false}).held,true)
const chain=Array.from({length:10},(_,i)=>({kind:'ast.node',record:{step:'s'+i,ref:'r'+i,op:'a',from:i?[{step:'s'+(i-1),node:'r'+(i-1)}]:[]}}))
function run(g,extra={}){return permuteGraph(g,g.steps.get('s0'),[],{...rules,...extra})}
const g=buildTrace(chain)
assert.equal(run(g).data.segments.length,1)
assert(run(g,{onePass:true}).data.segments.length>1)
g.steps.get('s2').up.clear()
assert.throws(()=>emitPermutation(run(g)))
chain[0].record.from=[{step:'s9',node:'r9'}]
assert.equal(run(buildTrace(chain)).held,false)
chain[0].record.from[0].node='missing'
assert.throws(()=>emitPermutation(run(buildTrace(chain))))
import('data:text/javascript;base64,'+Buffer.from(emitPermutation(result)).toString('base64')).then(m=>{
 assert(m.verify())
 assert.equal(m.walk().length,3)
 assert.equal(m.walk(undefined,'down').length,3)
 m.plan.backward.pop()
 assert(!m.verify())
 assert.throws(()=>m.walk())
 console.log('Permutation, collision, cycle, gap and module tests passed')
}).catch(e=>{console.error(e.message);process.exitCode=1})
