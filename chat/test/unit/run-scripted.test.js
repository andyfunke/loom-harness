const test = require('node:test');
const assert = require('node:assert/strict');
const { reply } = require('../fixtures/scripted-model');

test('the scripted judges are labelled, pass by default and refuse when told to', () => {
  const gate = 'You are Megistus, judging one gate. You change no file. Reply with one JSON object only.';
  assert.equal(JSON.parse(reply(gate, '', 'pass')).G1, 'PASS');
  assert.match(JSON.parse(reply(gate, '', 'pass')).notes, /SCRIPTED STAND-IN/);
  assert.equal(JSON.parse(reply(gate, '', 'refuse')).G1, 'FAIL');
  const ex = 'You are an independent examiner. x';
  assert.equal(JSON.parse(reply(ex, '', 'pass')).no_material_defect, true);
  assert.equal(JSON.parse(reply(ex, '', 'refuse')).no_material_defect, false);
});
test('a checkpoint dispatches what the frame names and an unknown position gets no scripted reply', () => {
  const lov = 'You are Lovelace, the checkpoint between steps of a build. x';
  const sel = JSON.parse(reply(lov, 'Phase: select.\nSelect: when eligible reply {"decision":"dispatch","imminent":"out","epochal":"job1"}.', 'pass'));
  assert.deepEqual(sel, { decision: 'dispatch', imminent: 'out', epochal: 'job1' });
  assert.equal(JSON.parse(reply(lov, 'Phase: review.', 'refuse')).decision, 'repeat');
  assert.match(reply('Something else', '', 'pass'), /^ERR: no scripted reply/);
});
