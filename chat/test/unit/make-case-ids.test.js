const test = require('node:test');
const assert = require('node:assert/strict');
const { positions } = require('../../src/main/make/patrons');
const { reply } = require('../fixtures/scripted-model');

const ID1 = 'a'.repeat(64), ID2 = 'b'.repeat(64);
const spec = '# wordfreq 0.1\n\nOne Python module `wordfreq.py`.\n\n- R1. x\n';
const ctx = () => ({ cases: {}, direction: () => '', bornDoc: 'FORMAT-TEXT', specText: spec, cards: ['wordfreq'], work: '/tmp/unused' });
const archimedes = { source: 's', scope: 'card:wordfreq', cuts: [], cases: {
  [ID1]: ['card:wordfreq', 'root/0/0', '"R1"', 'test_r1_words_are_lowercased_runs'],
  [ID2]: ['card:wordfreq', 'root/0/1', '"R4"', 'test_r4_zero'] } };
const frame = (extra) => ({ phase: 'execute', address: 'Testgen/card:wordfreq/02', scope: 'card:wordfreq', operator: 'megistus.testgen', ticket: 't1', revision: 'v1', ...extra });
const files = (text) => Object.fromEntries([...text.matchAll(/=== FILE (\S+) ===\n([\s\S]*?)=== END ===/g)].map((m) => [m[1], m[2]]));

test('the testgen request lists every case hash with its title', () => {
  const r = positions['megistus.testgen'].request(frame({ archimedes }), ctx());
  assert.match(r.user, /CASES \(JSON\):/);
  assert.match(r.user, /END OF CASES/);
  assert.ok(r.user.includes(ID1) && r.user.includes(ID2));
  assert.ok(r.user.includes('test_r4_zero'));
});

test('without hashes the request keeps the tree of titles', () => {
  const c = ctx();
  c.cases['card:wordfreq'] = { title: 'wordfreq', children: [{ title: 'test_r4_zero', spec: 'R4' }] };
  const r = positions['megistus.testgen'].request(frame({}), c);
  assert.doesNotMatch(r.user, /CASES \(JSON\)/);
  assert.ok(r.user.includes('test_r4_zero'));
});

test('the root writer is told to use its own file names', () => {
  const r = positions['megistus.root_integration_testgen'].request(frame({ scope: 'ROOT', operator: 'megistus.root_integration_testgen', archimedes }), ctx());
  assert.match(r.user, /test_NAME_root\.py/);
  assert.match(r.user, /root integration tests/);
  const card = positions['megistus.testgen'].request(frame({ archimedes }), ctx());
  assert.doesNotMatch(card.user, /test_NAME_root/);
});

test('the stand-in names the hash of each test\'s own case', () => {
  const q = positions['megistus.testgen'].request(frame({ archimedes }), ctx());
  const out = files(reply(q.system, q.user));
  const w = JSON.parse(out['tests/test_wordfreq.witness.json']).tests;
  assert.equal(w['test_wordfreq.WordFreq.test_r1_words_are_lowercased_runs'].case, ID1);
  assert.equal(w['test_wordfreq.WordFreq.test_r4_zero'].case, ID2);
  assert.equal(w['test_wordfreq.WordFreq.test_r2_counts'].case, 'test_r2_counts');
  assert.ok(out['tests/test_wordfreq.py'].includes('def test_r4_zero'));
});

test('the stand-in\'s root writer uses its own names', () => {
  const q = positions['megistus.root_integration_testgen'].request(frame({ scope: 'ROOT', operator: 'megistus.root_integration_testgen', archimedes }), ctx());
  const out = files(reply(q.system, q.user));
  assert.deepEqual(Object.keys(out).sort(), ['tests/test_wordfreq_root.py', 'tests/test_wordfreq_root.witness.json']);
  const w = JSON.parse(out['tests/test_wordfreq_root.witness.json']).tests;
  assert.ok(Object.keys(w).every((k) => k.startsWith('test_wordfreq_root.WordFreq.')));
  assert.equal(w['test_wordfreq_root.WordFreq.test_r4_zero'].case, ID2);
});

test('with no hashes in the request the stand-in answers as before (case = method name)', () => {
  const q = positions['megistus.testgen'].request(frame({}), ctx());
  const w = JSON.parse(files(reply(q.system, q.user))['tests/test_wordfreq.witness.json']).tests;
  assert.equal(w['test_wordfreq.WordFreq.test_r4_zero'].case, 'test_r4_zero');
});
