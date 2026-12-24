'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const local=(...p)=>path.join(__dirname,...p), read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const digest=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const rail='a3444dae25a8f0b61fd947dba6458b9434f09afd0c2354c831e14748672f206b';
assert.equal(process.versions.node.split('.')[0],'24','Use Node 24');
const dir=local('atlas'), m=read(local('atlas','io-manifest.json'));
assert.deepEqual([m.revision,m.stations.length,m.ports.length,m.routes.length,m.dynamic.length],['268f0c4',33,185,104,6]);
assert.equal(digest(local('atlas','rail.json')),rail,'Check rail bytes and line endings');
if(process.argv.includes('--initial')) for(const [f,hash] of Object.entries(read(local('inputs.json'))))assert.equal(digest(local(f)),hash,f);
for(const file of fs.readdirSync(dir).filter(f=>/^test_.*\.js$/.test(f)).sort())execFileSync(process.execPath,[file],{cwd:dir,stdio:'inherit'});
console.log('Atlas baseline OK');
if(!process.argv.includes('--atlas-only')){
 const root=local('..'),head=execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim();
 console.log('Loom HEAD',head);
 if(process.argv.includes('--initial'))assert.equal(head,'a6a1db4e17a165d7c6e0a04552743dddee099d76','Review baseline drift before proceeding');
 const lock=read(local('..','chat','src','main','make','engine-lock.json'));
 assert.equal(lock.commit,'268f0c48540962cf535b1c8712e3d8015c94a543');
 assert.equal(lock.files['references/pantheon-rail.json'].sha256,rail);
 for(const f of ['scripts/prove-wiring.js','src/main/make/runs.js','src/main/make/job.js','src/main/make/host.js','src/main/make/patrons/files.js','test/e2e/run-window.spec.js'])assert.ok(fs.existsSync(local('..','chat',f)),f);
 console.log('Loom pins and entry points OK');
}
