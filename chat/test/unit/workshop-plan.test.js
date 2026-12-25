'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { plan, validateManifest, prompt, validate, decision, pendingAfter } = require('../../src/extensions/workshop');
const recipe = (steps, extra={}) => ({format:1,version:'1.0.0',id:'demo.trace',steps,...extra});
const skills = manifest => ({'demo.trace':{name:'Trace', manifest}});
const calls = p => p.steps.map(s=>s.use);
const E='hecate.expand', R='hecate.reduce', C='hecate.compose', L='megistus.lower', J='jacquard';
const gates=Object.fromEntries(['necessity','sufficiency','discrimination','composition','reconstruction','closure'].map(g=>[g,g+' evidence']));
const response=(e={},text='R1. Preserve both recipients')=>JSON.stringify({text,evidence:{gates,preserved:['R1'],changes:['join duplicates'],costBefore:[2,0],costAfter:[1,0],...e}});

test('T01-02 | adverb binds before the compound default and pending reduction survives redraw',()=>{
  for (const direct of ['Triple Hecate','Triple Hecate again.','TRIPLE HECATE!']) assert.deepEqual(calls(plan(direct)),[E,R]);
  const twice=plan('Triple Hecate twice.');
  assert.deepEqual(calls(twice),[E,E]);
  assert.equal(twice.awaitReduction,true);
  assert.equal(pendingAfter(true,{use:C}),true);
  assert.equal(pendingAfter(true,{use:R}),false);
  assert.equal(plan('Triple Hecate twice. Reduce.').awaitReduction,false);
  assert.deepEqual(calls(plan('Reduce. Hecate compose. Megistus lower. Jacquard the resultant.')),[R,C,L,J]);
  assert.deepEqual(calls(plan('Triple Hecate Megistus the harness provisions discussed for Loom')),[E,R,L]);
  const prior=plan('Triple Hecate the entire Loom patch. Megistus lower converge. Jacquard the resultant.');
  assert.deepEqual(calls(prior),[E,R,L,J]);
  assert.equal(prior.subject,'the entire Loom patch');
  assert.equal(plan('Triple Hecate Megistus the harness provisions discussed for Loom').subject,'the harness provisions discussed for Loom');
});
test('T03 | direct imperatives only, no transcript or file dispatch',()=>{
  for(const t of ['What does Triple Hecate twice mean?', '"Triple Hecate"', 'Claude: Triple Hecate', '~~~\nTriple Hecate\n~~~', 'Triple Hecate means to expand then reduce', 'Triple Hecate three times', 'Triple Hecate twice?\nClaude: yes', 'Reduce memory usage in this app?', 'Jacquard is my preferred response', 'This is Hecate compose']) assert.equal(plan(t),null,t);
  assert.deepEqual(calls(plan('hecate, COMPOSE the entire patch.')),[C]);
});
test('T04-07 | redraw, lower and terminal output respect the requested endpoint',()=>{
  assert.match(prompt({use:C},{artifact:'X or Y'}).system,/no derivation/i);
  assert.deepEqual(calls(plan('Megistus lower')),[L]);
  assert.deepEqual(calls(plan('Megistus lower. Jacquard.',{}, {completedSpecification:true})),[L,J]);
  assert.throws(()=>plan('Jacquard. Hecate compose.'),/terminal/i);
  assert.equal(validate({use:J},'# Unindexed proposal').status,'held');
  assert.deepEqual(validate({use:J},'# Commission\n- R1. Do X').ruleMap,{R1:'Do X'});
  assert.equal(validate({use:J},'- R1. Do X\n- R1. Do Y').status,'held');
});
test('T05 | strict reduction or unchanged parent, current judgments and protected controls',()=>{
  const state={artifact:'R1. Guard\nR2. Other'};
  assert.equal(validate({use:R},response(),state).status,'held');
  const s={artifact:'R1. Guard'};
  assert.equal(validate({use:R},response(),s).status,'ok');
  const same=validate({use:R},response({costAfter:[2,0]}),s);
  assert.equal(same.status,'unchanged');
  assert.equal(same.text,s.artifact);
  for (const e of [{gates:{}},{gates:{...gates,closure:'OPEN'}},{costAfter:[-1,0]},{open:['guard lost']}]) assert.equal(validate({use:R},response(e),s).status,'held');
});
test('T21 | inspect both nested calls and pin used definitions only',()=>{
  const catalogue={...skills(recipe([{use:'demo.inner'},{use:'demo.inner'}])), 'demo.inner':{manifest:recipe([{use:C}],{id:'demo.inner'})},unused:{}};
  const p=plan('Trace the requirements',catalogue);
  assert.deepEqual(calls(p),[C,C]);
  assert.notDeepEqual(p.steps[0].path,p.steps[1].path);
  assert.deepEqual(p.skillIds.sort(),['demo.inner','demo.trace']);
  const req=prompt(p.steps[0],{skills:{'demo.inner':{instructions:'nested',reads:['SKILL.md']},'demo.trace':{instructions:'outer'},unused:{instructions:'omit me'}}});
  assert.match(req.user,/nested/);
  assert.doesNotMatch(req.user,/omit me/);
});
test('T22 | both arms use the same original observation, missing evidence holds',()=>{
  const {steps}=plan('Trace',skills(recipe([{use:C},{if:'hasRules',then:[{use:L}],else:[{use:E}]}])));
  for(const [text,a,b] of [['R1. Foo','run','skip'],['No indexed rows','skip','run']]){
    const prior={status:'ok',text};
    assert.equal(decision(steps,1,[prior]).action,a);
    assert.equal(decision(steps,2,[prior,{status:'ok',text:'Changed'}]).action,b);
  }
  assert.equal(decision(steps,1,[]).action,'held');
});
test('T23 | bounded repeated steps, exhaustion, static cycles and hidden terminal',()=>{
  const {steps}=plan('Trace',skills(recipe([{repeat:[{use:C}],until:'hasRules',max:3}])));
  const item=text=>({text,status:'ok'});
  assert.equal(decision(steps,1,[item('a')]).action,'run');
  assert.equal(decision(steps,2,[item('a'),item('a')]).action,'held');
  assert.equal(decision(steps,2,[item('R1. Ready'),null]).action,'skip');
  assert.equal(validate(steps[2],'no result').status,'held');
  for (const body of [[{use:'demo.trace'}],[{use:'no.such.skill'}],[{repeat:[{use:C}],until:'hasRules'}],[{repeat:[{use:J}],until:'hasRules',max:2}],[{use:J},{use:C}],[{use:'demo.other'}]]) assert.throws(()=>plan('Trace',skills(recipe(body))));
  assert.throws(()=>validateManifest(recipe([{use:C}],{effects:['execute']})));
});
test('T24 | scope intersection and preservation cannot be relaxed by a delegate',()=>{
  const manifest=recipe([{use:'demo.child'}],{preserve:['public.io'],echelon:{transform:['module']}}), child=recipe([{use:C}],{id:'demo.child',echelon:{transform:['public','module']},preserve:['other']});
  const [step]=plan('Trace',{...skills(manifest),'demo.child':{manifest:child}}).steps;
  assert.deepEqual(step.transform,['module']);
  assert.deepEqual(step.preserve,['public.io','other']);
  const evidence={preserved:['public.io','other'],transforms:['module']};
  assert.equal(validate(step,response(evidence)).status,'ok');
  assert.equal(validate(step,response({...evidence,transforms:['public']})).status,'held');
  assert.equal(validate(step,response({...evidence,preserved:['other']})).status,'held');
});
test('Bounded loops test the deciding observation at the end of each complete round',()=>{
  const steps=JSON.parse(JSON.stringify(plan('Trace',skills(recipe([{repeat:[{use:C},{use:L}],until:'hasRules',max:2}]))).steps));
  const first=validate(steps[0],'first step');
  const next=validate(steps[1],'second step');
  const third=validate(steps[2],'still working');
  const last=validate(steps[3],'R1. Done');
  assert.deepEqual([first,next,third,last].map(x=>x.status),['ok','ok','ok','ok']);
  assert.equal(decision(steps,2,[first,next]).action,'run');
  assert.equal(validate(steps[3],'not done').status,'held');
  assert.equal(decision(steps,2,[first,last]).action,'skip');
});
test('Daedalus delegates with pinned definitions, scoped defaults and terminal obligations',()=>{
  const m=require('../../src/extensions/daedalus/loom.json');
  const catalog=Object.fromEntries(['triple-hecate','trismegistus','jacquard','supergit'].map(id=>[id,{name:id}]));
  catalog[m.id]={name:'Daedalus',manifest:m};
  const p=plan('Daedalus the Atlas and Loom integration',catalog);
  assert.deepEqual(calls(p),[E,E,R,C,L]);
  assert.deepEqual(p.skillIds,[m.id,'triple-hecate','supergit','trismegistus']);
  assert.equal(p.steps[0].frames[0].params.focus,'whole system');
  assert.deepEqual(p.steps[4].witnesses,m.witnesses);
  assert.throws(()=>plan('Daedalus',catalog,{parameters:{focus:true}}),/invalid/i);
  const e={transforms:['architecture'],preserved:m.preserve,witnesses:Object.fromEntries(m.witnesses.map(w=>[w,'observed '+w]))};
  assert.equal(validate(p.steps[4],response(e)).status,'ok');
  assert.equal(validate(p.steps[4],response({...e,witnesses:{}})).status,'held');
  assert.equal(validate(p.steps[4],response({...e,transforms:['deployment']})).status,'held');
});
test('Invalid and unsafe manifests fail before expansion',()=>{
  for(const spec of [recipe([{use:C}],{format:2}),recipe([{use:C,extra:'hidden'}]),recipe([{use:C,id:'one'},{use:L,id:'one'}]),recipe([{repeat:[{use:C}],until:'arbitrary',max:1}])])assert.throws(()=>validateManifest(spec));
  assert.throws(()=>plan('Trace',skills(recipe([{use:C},{use:L}],{limits:{steps:1}}))),/budget/);
});
