// Use the exact same functions as the offline app. No browser or external modules.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
process.chdir(__dirname)
const html=fs.readFileSync('index.html','utf8')
const slice=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)))
const r=require('./rail.json'),io=require('./io.json')
const code=slice('const graph=()=>r.edges','function portView(')+slice('const clades=[','const sieve=')+';({book:register(),manifest:ioManifest()})'
const result=vm.runInNewContext(code,{r,byId:new Map(r.nodes.map(n=>[n.id,n])),m:{revision:io.revision},draft:[]})
assert.deepEqual(JSON.parse(JSON.stringify(result.book)),io,'Port register differs from the pinned rail')
const manifest=JSON.stringify(result.manifest,null,2)+'\n'
const schema=JSON.stringify(require('./adapter.schema.json'),null,2)
const embed='<script type="application/json" id="adapterSchema">'+schema.replaceAll('<','\\u003c')+'</script>'
const out=html.replace(/<script type="application\/json" id="adapterSchema">[\s\S]*?<\/script>\n?/,'').trimEnd()+'\n'+embed+'\n'
if(process.argv.includes('--check')){
 assert.equal(html,out,'Refresh the embedded schema')
 assert.equal(fs.readFileSync('io-manifest.json','utf8'),manifest,'Stale manifest')
}else{
 fs.writeFileSync('io-manifest.json',manifest)
 fs.writeFileSync('index.html',out)
}
