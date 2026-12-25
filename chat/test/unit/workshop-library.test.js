'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const { createHash } = require('node:crypto');
const { createLibrary } = require('../../src/main/workshop/library');
const { parseObject } = require('../../src/main/workshop/library-package');

function fixture(t, fetcher) {
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'workshop-library-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  function write(file,text){
    const target=path.join(root,file);
    fs.mkdirSync(path.dirname(target),{recursive:true});
    fs.writeFileSync(target,text);
    return path.dirname(target);
  }
  const dir=write('plain/SKILL.md','A plain skill.\r\n');
  const dataDir=path.join(root,'data');
  return {root,write,dir,dataDir,lib:createLibrary({dataDir,fetcher})};
}
const instruction='---\nname: Example\nlicense: MIT\n---\nRead [scope](references/scope.md).';

test('T16 preserve source bytes, hydrate relative references, hold an incomplete dependency', t=>{
  const {lib,dir,write}=fixture(t);
  const plain=lib.stageLocal(1,dir);
  assert.equal(plain.name,'plain');
  assert.equal(lib.read(1,plain.revision).instructions,'A plain skill.\r\n');
  assert.deepEqual(lib.list(1),[]);
  write('plain/SKILL.md',instruction);
  const incomplete=lib.stageLocal(1,dir);
  assert.deepEqual(incomplete.missing,['references/scope.md']);
  assert.throws(()=>lib.activate(1,incomplete.revision),/scope.md/);
  write('plain/references/scope.md','Keep the private API intact.');
  write('plain/scripts/tool.js','throw Error("never run this")');
  const ready=lib.stageLocal(1,dir);
  assert.equal(ready.license,'MIT');
  lib.activate(1,ready.revision);
  const result=lib.read(1,ready.revision);
  assert.deepEqual(result.reads,['SKILL.md','references/scope.md']);
  assert.match(result.instructions,/private API/);
  assert.doesNotMatch(result.instructions,/never run/);
  assert.throws(()=>lib.read(2,ready.revision),/Missing pinned/);
});

test('T17 resolve one ref per import, pin exact bytes, survive an interrupted update and offline restart',async t=>{
  const calls=[], sha='a'.repeat(40), tree='b'.repeat(40);
  let broken=false;
  const fetcher=async url=>{
    calls.push(url);
    if(url.includes('/commits/')) return Response.json({sha,commit:{tree:{sha:tree}}});
    if(url.includes('/git/trees/'))return Response.json({sha:tree,tree:[{path:'skills/example/SKILL.md',mode:'100644',type:'blob',
      size:4,sha:createHash('sha1').update('blob 4\0text').digest('hex')}]});
    assert.ok(url.endsWith('/'+sha+'/skills/example/SKILL.md'));
    return new Response(broken?'oops':'text');
  };
  const {lib,dataDir}=fixture(t,fetcher);
  const opts={repo:'owner/repo',path:'skills/example',ref:'main'};
  const pin=await lib.stageGithub(1,opts);
  assert.equal(calls.length,3);
  lib.activate(1,pin.revision);
  broken=true;
  await assert.rejects(lib.stageGithub(1,opts),/Unverified/);
  const offline=createLibrary({dataDir,fetcher:()=>assert.fail('offline')});
  assert.equal(offline.list(1)[0].revision,pin.revision);
  assert.equal(offline.read(1,pin.revision).instructions,'text');
});

test('T18 reject path escapes, unsupported effects, malformed JSON and collision aliases',async t=>{
  const {lib,write,dir}=fixture(t);
  for(const text of ['Read [file](../outside.md)','Read [file](%2Fetc/passwd)']){
    write('plain/SKILL.md',text);
    assert.throws(()=>lib.stageLocal(1,dir),/Unsafe/);
  }
  write('plain/SKILL.md','hello');
  write('plain/loom.json','{"format":1,"format":2}');
  assert.throws(()=>lib.stageLocal(1,dir),/Duplicate/);
  assert.throws(()=>parseObject('{"a":{"x":1,"\\u0078":2}}'),/Duplicate/);
  assert.throws(()=>lib.stageRecipe(1,{name:'Bad',manifest:{format:1,id:'user.bad',version:'1',effects:['shell'],steps:[{use:'jacquard'}]}}),/external effects/);
  await assert.rejects(lib.stageGithub(1,{repo:'../../a'}),/owner/);
  const {collect}=require('../../src/main/workshop/library-source');
  assert.throws(()=>collect([{rel:'X.txt',size:0},{rel:'x.TXT',size:0}]),/Ambiguous/);
});

test('T19 an active update never rewrites the old pin, rollback, portable reimport and removal',t=>{
  const {lib,root,write,dir}=fixture(t);
  const before=lib.stageLocal(1,dir);
  lib.activate(1,before.revision);
  const lock=lib.lock(1,['plain']);
  write('plain/SKILL.md','New rule');
  const next=lib.stageLocal(1,dir);
  assert.deepEqual(next.changes,['Changed SKILL.md']);
  assert.equal(lib.list(1)[0].revision,before.revision);
  lib.activate(1,next.revision);
  assert.equal(lib.read(1,lock.plain).instructions,'A plain skill.\r\n');
  lib.activate(1,before.revision);
  assert.equal(lib.list(1)[0].revision,before.revision);
  const dest=lib.exportSkill(1,before.revision,root);
  assert.equal(fs.readFileSync(path.join(dest,'SKILL.md'),'utf8'),'A plain skill.\r\n');
  const other=createLibrary({dataDir:path.join(root,'second')});
  const imported=other.stageLocal(42,dest);
  assert.equal(imported.revision,before.revision);
  assert.ok(!fs.readFileSync(path.join(dest,'loom.lock.json'),'utf8').includes(root));
  fs.writeFileSync(path.join(dest,'SKILL.md'),'A changed definition');
  assert.throws(()=>other.stageLocal(42,dest),/portable/);
  lib.removeProject(1);
  assert.deepEqual(lib.list(1),[]);
  assert.throws(()=>lib.read(1,lock.plain),/Missing/);
});

test('T20 disable and nested pinning, no shadow of reserved names or foreign project', t=>{
  const {lib,dir,root}=fixture(t);
  const a=lib.stageLocal(1,dir);
  lib.activate(1,a.revision);
  const b=lib.stageRecipe(1,{name:'Twice',steps:['plain','plain']});
  lib.activate(1,b.revision);
  assert.deepEqual(lib.lock(1,[b.id]),{plain:a.revision,[b.id]:b.revision});
  const exported=lib.exportSkill(1,b.revision,root);
  const round=lib.stageLocal(2,exported);
  assert.throws(()=>lib.activate(2,round.revision),/plain/);
  const shadow=lib.stageRecipe(1,{name:'Hecate',steps:['hecate.expand']});
  assert.throws(()=>lib.activate(1,shadow.revision),/Reserved/);
  lib.disable(1,'plain');
  assert.throws(()=>lib.lock(1,[b.id]),/plain/);
});

test('T24 the reference Daedalus is a portable ordinary directory with a governed five-step manifest',t=>{
  const {lib}=fixture(t);
  const preview=lib.stageDaedalus(3);
  lib.activate(3,preview.revision);
  assert.deepEqual(preview.manifest.steps.map(s=>s.use),['hecate.expand','hecate.expand','hecate.reduce','hecate.compose','megistus.lower']);
  assert.deepEqual(preview.effects,[]);
  assert.ok(preview.manifest.preserve.includes('public.io'));
  assert.match(lib.read(3,preview.revision).instructions,/different run/);
});

test('T30 a changed preservation rule affects its reader while the original replay stays valid', t=>{
  const {lib}=fixture(t);
  const {plan,validate}=require('../../src/extensions/workshop');
  const stage=preserve=>lib.stageRecipe(1,{name:'Lens',manifest:{format:1,id:'user.lens',version:'1',preserve,steps:[{use:'hecate.compose'}]}});
  const select=revision=>{
    const active=lib.activate(1,revision);
    return plan('Lens the arrangement',{[active.id]:active}).steps[0];
  };
  const candidate=Object.freeze({text:'Allocation proposal',evidence:{preserved:['ownership']}});
  const original=stage(['ownership']), prior=select(original.revision);
  assert.equal(validate(prior,candidate).status,'ok');
  const fork=stage(['ownership','public.io']);
  assert.notEqual(original.revision,fork.revision);
  const finding=validate(select(fork.revision),candidate);
  assert.equal(finding.status,'held');
  assert.match(finding.reason,/public.io/);
  assert.equal(validate(select(original.revision),candidate).status,'ok');
});
