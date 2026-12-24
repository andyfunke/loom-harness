// Black-box pilot requirements. Copy this file unchanged to chat/test/unit/throughway.test.js.
'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const {createBuffer,strictPair}=require('../../src/main/throughway/contract.js');
const event=(i,patch={})=>({workspace:'demo',run:'wf',epoch:'wordfreq',seq:String(i),event_id:'id'+i,kind:'position.started',...patch});
const take=batch=>batch.map(e=>e.seq);
test('TW1 contiguous prefix, duplicate, EOF',()=>{
 const b=createBuffer({lag:2,idleMs:100});
 for(const i of [1,2,4])assert.deepEqual(take(b.push(event(i),i)),[]);
 assert.deepEqual(take(b.push(event(3),5)),['1','2']);
 assert.deepEqual(take(b.push(event(4),6)),[]);
 assert.deepEqual(take(b.end('4')),['3','4']);
 assert.deepEqual(take(b.end('4')),[]);
});
test('TW2 idle tail cannot jump a gap',()=>{
 const b=createBuffer({lag:2,idleMs:100});
 b.push(event(1),0);b.push(event(3),1);
 assert.deepEqual(take(b.tick(99)),[]);
 assert.deepEqual(take(b.tick(101)),['1']);
 assert.deepEqual(take(b.end('3')),[]);
 assert.deepEqual(b.missing(),[['2','2']]);
});
test('TW3 conflicting replays stop the projection',()=>{
 const b=createBuffer({lag:2,idleMs:100});
 b.push(event(1),0);
 assert.throws(()=>b.push(event(1,{kind:'position.failed'}),1),/conflict/i);
});
test('TW4 a one-event buffer orders decimal strings numerically',()=>{
 const b=createBuffer({lag:1,idleMs:100});
 const rows=Array.from({length:12},(_,i)=>event(i+1));
 const out=rows.flatMap((r,i)=>b.push(r,i));
 assert.deepEqual(take(out),take(rows.slice(0,-1)));
 assert.deepEqual(take(b.end('12')),['12']);
});
test('TW5 strict pairs require a direct independent witness for this exact occurrence',()=>{
 const a=event(12,{kind:'route.produced',producer:'writer',occurrence:'case1',attempt:1,route:'R012',source_revision:'r1',rail_revision:'268f0c4',parents:[]});
 const b={...a,seq:'15',event_id:'id15',kind:'route.received',producer:'reader',parents:[a.event_id]};
 assert.equal(strictPair(a,b),true);
 for(const patch of [{event_id:a.event_id},{workspace:'x'},{run:'x'},{epoch:'x'},{occurrence:'x'},{attempt:2},{attempt:undefined},{route:'R021'},{source_revision:'x'},{rail_revision:'x'},{producer:a.producer},{parents:[]},{kind:'file.written'}])assert.equal(strictPair(a,{...b,...patch}),false,JSON.stringify(patch));
 assert.equal(strictPair({...a,occurrence:undefined},{...b,occurrence:undefined}),false);
});
