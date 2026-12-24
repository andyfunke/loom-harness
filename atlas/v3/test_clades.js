const assert=require('node:assert/strict')
const page=require('node:fs').readFileSync(__dirname+'/index.html','utf8')
const {clades,cladeMap,cladePaths}=require('node:vm').runInNewContext(page.slice(page.indexOf('const clades=['),page.indexOf('function sieveView()'))+';({clades,cladeMap,cladePaths})')
const rail=require('./rail.json'),book=require('./io.json')
assert.equal(clades.length,4)
assert.deepEqual(Object.keys(cladeMap).sort(),rail.nodes.map(n=>n.id).sort())
for(const port of book.ports)assert([0,1,2,3].includes(cladeMap[port.station]))
const links=rail.edges.map((e,i)=>({...e,i}))
for(let mode=0;mode<4;mode++){
 const paths=cladePaths(links,{mode})
 const cells=Array(16).fill(0)
 for(const path of paths){
   const i=4*cladeMap[path[0].from]+cladeMap[path.at(-1).to]
   cells[i]++
   if(mode===3)assert.equal(path[0].to,path[1].from)
 }
 assert.equal(cells.reduce((a,b)=>a+b),mode===3?331:104)
 if(mode<3)assert.deepEqual([...paths].map(([e])=>e.i).sort((a,b)=>a-b),links.map(e=>e.i))
 const pin='megistus.code'
 const pinned=cladePaths(links,{mode,pin,actor:'megistus'})
 assert(pinned.length&&pinned.every(path=>path.some(e=>e.from===pin||e.to===pin)))
}
console.log('Four clades, ports, 16 cells, route identity, bridges and pins passed')
