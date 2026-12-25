'use strict';
// Run with Electron against an isolated journal. No model, user profile or network needed.
const {app}=require('electron');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'loom-join-'));
app.setPath('userData',temp);
app.on('browser-window-created',(_,w)=>w.hide());
const wait=ms=>new Promise(r=>setTimeout(r,ms));
app.whenReady().then(async()=>{
 const {createObserver}=require('../../src/main/throughway/observe');
 const {createAtlasHost}=require('../../src/main/throughway/window');
 const observers=new Map();
 for(const runId of ['alpha','beta']){
   const runDir=path.join(temp,runId);
   fs.mkdirSync(runDir);
   const o=createObserver({runId,runDir});
   observers.set(runId,o);
   o.emit('file.written',{path:runId+'.js',invocation:'test-'+runId,digest:'d',epoch:'build'});
   o.emit('healing.fire',{payload:{module_id:'mechanical',fire_id:'f1',tests_after:'pass'}});
 }
 const host=createAtlasHost({dataDir:temp,runs:{observerOf:id=>observers.get(id)}});
 const js=expr=>host.window().webContents.executeJavaScript(expr);
 const until=async expr=>{
   for(let i=0;i<60;i++){if(await js(expr))return;await wait(150)}
   throw Error(expr+' '+await js('document.body.innerText.slice(-350)'));
 };
 for(const runId of ['alpha','beta']){
   await host.openAtlas({runId});
   await until(`document.querySelector('[data-path="${runId}.js"]')!==null`);
   await js('document.querySelector("[data-path]").click()');
   await until(`document.querySelector('[data-tw=selection]').textContent.includes('test-${runId}')`);
   assert.equal(await js('typeof window.via'),'undefined');
   assert.equal(await js('typeof Throughway.capture'),'function');
   assert.equal(await js('window.throughway.select({run:"wrong"}).then(r=>r.ok)'),false);
   assert.equal(await js('window.throughway.exportRecording().then(r=>r.ok)'),false);
   assert.equal(await js(`(()=>{
      const d=document.querySelector('iframe').contentDocument;
      d.querySelector('#lens button:nth-child(2)').click();
      const menu=[...d.querySelectorAll('select')].find(s=>s.querySelector('option[value="Telemetry"]'));
      menu.value='Telemetry';menu.dispatchEvent(new Event('change'));
      return d.querySelector('.healingLog')?.innerText.includes('1 distinct fire')
   })()`),true);
   console.log('PASS live selection and healing',runId);
 }
 const checkpoint=host.liveSnapshot();
 await host.openAtlas({runId:'beta',recording:{checkpoint,events:[]}});
 await until("document.querySelector('[data-tw=state]')?.textContent.includes('Replay')");
 assert.equal(await js('window.throughway.manifest().then(r=>r.data.replay)'),true);
 console.log('PASS replay isolated');
 app.exit(0);
}).catch(err=>{console.error(err);app.exit(1)});
