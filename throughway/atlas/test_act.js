const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const html=fs.readFileSync(__dirname+'/index.html','utf8')
const part=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)))
const {actPlan,cladePaths}=vm.runInNewContext(part('function cladePaths(','const constructionState=')+part('function splitPaths(','function flashUI(')+';({actPlan,cladePaths})')
const {links}=require('./io.json')
function verify(paths){
 for(const target of paths){
   const plan=actPlan(paths,target)
   let prev=new Set(paths.map(p=>p.map(e=>e.id).join('/')))
   const key=target.map(e=>e.id).join('/')
   for(const step of plan){
     assert(step.ids.size>0&&step.ids.size<prev.size)
     assert(step.ids.has(key))
     for(const id of step.ids)assert(prev.has(id))
     prev=step.ids
   }
   assert.equal(prev.size,1)
   assert(prev.has(key))
 }
}
verify(links.map(e=>[e]))
verify(cladePaths(links,{mode:3}))
assert.throws(()=>actPlan([],[]))
console.log('Act verified for every fixed route and two-hop destination')
