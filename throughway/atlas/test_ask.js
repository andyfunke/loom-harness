const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync(__dirname+'/index.html','utf8')
const part=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)))
const rail=require('./rail.json'),book=require('./io.json')
const api=vm.runInNewContext([
 part('const norm=s=>','function clearSearch('),
 part('const clades=[','const constructionState='),
 part('const lensNames=','function removeAnalysis('),
 part('const askExamples=','const askHistory='),
 part('function buildTrace(','function traceCone('),
 '({parseGraphRequest,askExamples,freshLens,analyzeLens})'
].join('\n'),{r:rail})
const ask=q=>api.parseGraphRequest(q,rail,book)
for(const text of api.askExamples)assert.ok(ask(text).summary,text)
assert.equal(ask('What would stop working if megistus.code disappeared?').on[0],2)
assert.equal(ask('What breaks without horus.wire?').focus,'horus.wire')
assert.equal(ask('what feeds into horus.wire').direction,'upstream')
assert.equal(ask('what depends on this').problem!=null,true)
assert.equal(ask('focus on nonsense.name').problem!=null,true)
assert.equal(ask('remove horus').problem!=null,true)
assert.equal(ask('show S01.O01').port,'S01.O01')
assert.equal(ask('route r081').route,'R081')
assert.equal(ask('also highlight missing evidence').add,true)
assert.equal(ask('find missing evidence and repeated patterns').on.join(','),'5,6')
assert.equal(ask('connect megistus.plan to megistus.code').peer,'megistus.code')
assert.equal(ask('focus on janus.compare').on.join(','),'1')
const select=q=>api.analyzeLens({...api.freshLens(),...ask(q),onlyRoute:ask(q).route},book.links.map(e=>[e]),book,null)
assert.equal(select('R082').final.length,1)
assert.equal(select('show everything upstream of chiron.install').final.length,0)
assert(select('show everything downstream of chiron.install').final.length>0)
console.log('Graph request inference, station disambiguation and directional filters passed')
