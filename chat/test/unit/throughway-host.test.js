'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { project } = require('../../src/main/throughway/project');
const fs = require('node:fs');
const path = require('node:path');
const digest = data => require('node:crypto').createHash('sha256').update(data).digest('hex');

test('pinned viewer, bridge and wrapper have exact reviewed bytes', () => {
  const folder = path.join(__dirname,'../../src/throughway/atlas');
  const pin = require(path.join(folder,'pin.json'));
  const text = fs.readFileSync(path.join(folder,'index.html'),'utf8');
  assert.equal(digest(text),pin.page);
  assert.equal(digest(fs.readFileSync(path.join(folder,'integrate.js'))),pin.bridge);
  const input = text.split('srcdoc="')[1].split('"></iframe>')[0].replaceAll('&quot;','"').replaceAll('&amp;','&');
  assert.equal(digest(input),pin.atlas);
});
test('healer reports arrive after idle and foreign claims never become transfers', () => {
  const events=['one','two','foreign'].map((module_id,i)=>({
    run:'demo',seq:String(i+1),event_id:String(i+1),observed_at:10,kind:'healing.fire',
    payload:{module_id,run_id:i===2?'other':'demo',fire_id:'1'}
  }));
  const journal={run:'demo',head:'3',events,status:'running',issues:[]};
  const snap=project(journal,{lag:4,nowMs:200});
  assert.equal(snap.displayed,'3');
  assert.deepEqual(snap.construction.records.map(x=>x.record.module_id),['one','two']);
  assert.ok(snap.construction.issues.some(x=>x.kind==='unbound-healing'));
  assert.deepEqual(snap.pairs,[]);
});
test('host validates selections and keeps replay separate from the live run', async () => {
  const Module = require('node:module'), original=Module._load;
  let handler,clock=100,loads=0,host;
  const electron={
    ipcMain:{handle:(_,fn)=>handler=fn},
    session:{fromPartition:()=>({setPermissionRequestHandler(){}})},
    BrowserWindow:class {
      constructor({webPreferences:p}) {
        assert.ok(p.sandbox && p.contextIsolation && !p.nodeIntegration);
        this.webContents={mainFrame:{},session:p.session,on(){},setWindowOpenHandler(){}};
      }
      isDestroyed(){return false}
      on(){} focus(){} async loadFile(){loads++}
    }
  };
  const file={run:'live',workspace:'w',path:'p',digest:'d',generation:1,epoch:'a',invocation:'i'};
  const live={run:'live',head:'2',files:[file]};
  const events=Array.from({length:260},(_,i)=>({run:'live',seq:String(i+1)}));
  try {
    Module._load=function(name,...args){return name==='electron'?electron:original.call(this,name,...args)};
    host=require('../../src/main/throughway/window').createAtlasHost({dataDir:'.',now:()=>clock,
      runs:{observerOf:()=>({snapshot:({cursor})=>({...live,observe:events.slice(Number(cursor),Number(cursor)+256)})})}});
  } finally {Module._load=original}
  await host.openAtlas({runId:'live'});
  await host.openAtlas({runId:'live'});
  assert.equal(loads,1);
  const sender=host.window().webContents;
  const request=(overrides={},frame=sender.mainFrame)=>handler({sender,senderFrame:frame},'select',{...file,head:'2',replay:false,...overrides});
  assert.equal((await request()).data.invocation,'i');
  const page=()=>handler({sender,senderFrame:sender.mainFrame},'observe','256');
  assert.deepEqual((await page()).data.events.map(e=>e.seq),['257','258','259','260']);
  for(const delta of [{digest:'x'},{head:'1'},{run:'foreign'},{invocation:'z'},{generation:2},{epoch:'b'},{replay:true}])
    assert.equal((await request(delta)).ok,false);
  assert.equal((await request({},{})).ok,false);
  await host.openAtlas({runId:'live',recording:{checkpoint:{...live,displayed:'258'},events}});
  assert.deepEqual((await page()).data.events.map(e=>e.seq),['257','258']);
  assert.equal(loads,2);
  assert.equal((await request()).ok,false);
  assert.ok((await request({replay:true})).ok);
  clock=host.currentGrant().expires;
  assert.equal((await request({replay:true})).error,'grant expired');
});
