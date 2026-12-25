const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const {openStore}=require('../../src/main/store');
const {createApi}=require('../../src/main/api');
const {admit}=require('../../src/main/make/admission');
const spec='One Python module `offset.py`\n\n    offset(x: int) -> int\n\n- R1. Add one to x.\n- R2. For -1 return 0.';
const gates=Object.fromEntries(['necessity','sufficiency','discrimination','composition','reconstruction','closure'].map(k=>[k,'Observed '+k+' on test fixture']));
const result=text=>JSON.stringify({text,evidence:{preserved:['R1','R2'],changes:['remove duplicate'],costBefore:[2,1],costAfter:[1,1],gates}});
function harness(t){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'loom-host-'));
  let store,api,resolve,answers=[];
  const calls=[];
  function open(){
    store=openStore(dir);
    store.markInterrupted();
    api=createApi({store,dialog:{},keys:{},emit:e=>{if(e.type==='done') resolve();},
      stream:async (conn,req,signal,write)=>{
        calls.push({model:conn.model,req});
        const answer=answers.shift();
        if(typeof answer==='function') return answer(signal,write);
        write(answer);return {usage:{input:2,output:3}};
      }});
  }
  open();
  t.after(()=>{store.close();fs.rmSync(dir,{recursive:true,force:true});});
  store.saveModel({provider:'openai',model:'first'});
  const project=store.createProject('workshop'),chatId=store.createChat({projectId:project});
  async function send(text,...replies){
    answers.push(...replies);
    const done=new Promise(r=>{resolve=r;});
    const msg=text?await api.send({chatId,text}):await api.retry({chatId});
    await done;
    return store.workshop.read(chatId);
  }
  return {send,chatId,project,calls, get api(){return api;},get store(){return store;},restart(){store.close();open();}};
}
test('T02 · held second expansion resumes on another provider without replaying the first', {timeout:5000},async t=>{
  const h=harness(t);
  let s=await h.send('Triple Hecate twice',result('First expansion'),'no evidence');
  assert.equal(s.index,1);
  assert.equal(s.status,'held');
  h.restart();
  h.store.updateChat(h.chatId,{modelId:h.store.saveModel({provider:'anthropic',model:'second'})});
  s=await h.send(null,result('Second expansion'));
  assert.equal(s.pending,true);
  assert.equal(s.artifact,'Second expansion');
  assert.deepEqual(h.calls.map(c=>c.model),['first','first','second']);
  assert.equal(JSON.parse(h.calls[2].req.messages[0].parts[0].text).artifact,'First expansion');
  assert.ok(h.store.workshop.events(h.chatId).find(e=>e.draft==='no evidence'));
  s=await h.send('Hecate reduce',result('Reduced'));
  assert.equal(s.pending,false);
});
test('T07 T28 · terminal delivery binds project file once and isolates ordinary chat', {timeout:5000},async t=>{
  const h=harness(t);
  const s=await h.send('Jacquard the resultant',result(spec));
  assert.equal(s.compatibility,'Ready for Run',s.reason);
  await assert.rejects(()=>h.api.retry({chatId:h.chatId}),/completed/);
  const files=h.store.projectFiles(h.project);
  assert.equal(files.length,1);
  const receipt=h.store.workshopDelivery(h.project,files[0].id);
  assert.equal(admit(files[0].text,receipt).module,'offset');
  assert.equal(receipt.revision,s.head);
  assert.deepEqual(receipt.lineage.map(e=>e.use),['jacquard']);
  assert.ok(!JSON.stringify(receipt.lineage).includes('offset'));
  await h.send('What are we doing?','ordinary answer');
  assert.equal(h.calls.at(-1).req.system,'');
  assert.equal(h.store.workshopDelivery(h.project+1,files[0].id),null);
  const large=await h.send('Jacquard',result(spec+'\nOne Python module `other.py`.'));
  assert.match(large.compatibility,/Export only/);
  assert.equal(h.store.projectFiles(h.project).length,2);
});
test('T08 T14 · stale head, cancellation and late return cannot commit', {timeout:5000},async t=>{
  const h=harness(t), j=h.store.workshop;
  const old=j.read(h.chatId);
  let release;
  const entered=new Promise(r=>{release=r;});
  const done=h.send('Hecate compose',async(signal,write)=>{
    release();
    await new Promise(r=>signal.addEventListener('abort',r,{once:true}));
    write('late result');return {};
  });
  await entered;
  await h.api.stop({messageId:h.store.getChat(h.chatId).messages.at(-1).id});
  assert.equal((await done).status,'cancelled');
  assert.throws(()=>j.write(h.chatId,old,{project:h.project},{}),/changed/);
  assert.equal(j.read(h.chatId).head,null);
});
test('T29 · ordinary chat routing survives disabled workshop', {timeout:5000},async t=>{
  const h=harness(t);
  await h.api.workshopSkills({project:h.project,action:'toggle',options:true});
  await h.send('Triple Hecate','unmodified');
  assert.equal(h.calls[0].req.messages[0].parts[0].text,'Triple Hecate');
  assert.equal(h.store.workshop.events(h.chatId).length,0);
});

test('Desktop default WSL distribution does not pass an undefined name',()=>{
  const {boxArgs}=require('../../src/main/make/sandbox');
  const {args}=boxArgs({box:'wsl',jobDirWsl:'/mnt/c/test',jobId:'abc',command:['python3']});
  assert.deepEqual(args.slice(0,4),['--cd','/','--','bwrap']);
  assert.equal(args.includes(undefined),false);
});
