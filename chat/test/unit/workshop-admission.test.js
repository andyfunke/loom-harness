const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { admit } = require('../../src/main/make/admission');
const { sha256 } = require('../../src/main/make/receipt');
const { createRuns } = require('../../src/main/make/runs');
const { modes } = require('../../src/main/make/job');
const { positions } = require('../../src/main/make/patrons');
const { moduleOf } = require('../../src/main/make/patrons/files');

const source = 'One Python module `offset.py`\n\n    offset(x: int) -> int\n\n- R1. Add 1.\n- R2. Negative inputs are legal.\n';
const delivery = { revision: 'v1', digest: sha256(source), ruleMap: { R1: 'A', R2: 'B' } };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'loom-admission-'));

test('T09/T27 declared module survives unrelated file references across users of the target', () => {
  for (const name of ['offset', 'shift']) for (const prefix of ['', 'Avoid `legacy.py`.\n']) {
    const specText = prefix + source.replaceAll('offset', name);
    const meta = admit(specText);
    const ctx = { meta, specText, cards: [meta.module], cases: { card: { children: [{ spec: 'R1' }, { spec: 'R2' }] } }, direction: () => '', work: tmp() };
    assert.equal(moduleOf(ctx), name + '.py');
    for (const key of ['testgen', 'root_integration_testgen', 'lower_code', 'lower_plan']) {
      const prompt = positions['megistus.' + key].request({ scope: 'card' }, ctx).user.split('SPEC:')[0];
      assert.ok(prompt.includes(name + '.py'), key);
      assert.ok(!prompt.includes('legacy.py'));
    }
    assert.equal(positions['megistus.lower_code'].parse('=== FILE legacy.py ===\nx=1\n=== END ===', {}, ctx).ok, false);
  }
});

test('T10/T28 unsupported crossings are held before provider, download or job', async () => {
  const file = { id: 3, name: 'complete.md', text: source + source.replaceAll('offset','other') };
  const store = { projectFiles: () => [file], defaultModel() { throw Error('provider opened'); } };
  const runs = createRuns({ store, dataDir: tmp(), runEngineJob: () => assert.fail('started') });
  await assert.rejects(runs.start({ projectId: 1, fileId: 3 }), /crossing.*other\.py/i);
  assert.ok(file.text.includes('other.py'));
  assert.deepEqual(runs.list(1), []);
});

test('T11 invalid or unrepresented rule and signature shapes are held', () => {
  for (const bad of [source.replace('R2.', 'R1.'), source.replace('R2.', 'R2'), source.replace('R2.', 'R3.'),
    source.replace('x: int', 'x, x'), source.replace('x: int', '**x'), source + '    second(y) -> int\n']) {
    assert.throws(() => admit(bad));
  }
  assert.throws(() => admit(source, { ...delivery, ruleMap: { R1: 'A' } }), /R2/);
  assert.throws(() => admit(source, { ...delivery, ruleMap: { ...delivery.ruleMap, R9: 'C' } }), /R9/);
  assert.throws(() => admit(source, { ...delivery, hold: 'missing guard' }), /missing guard/);
  assert.deepEqual(admit(source.replace('x: int', 'x: dict[str, int], y: int = 2')).params, ['x', 'y=2']);
});

test('T12 rule revisions change selectively and stale bytes fail before model resolution', async () => {
  const before = admit(source, delivery), after = admit(source.replace('Add 1', 'Add 2'));
  assert.notEqual(before.ruleDigests.R1, after.ruleDigests.R1);
  assert.equal(before.ruleDigests.R2, after.ruleDigests.R2);
  const specPath = path.join(tmp(), 'spec.md');
  fs.writeFileSync(specPath, source + ' ');
  await assert.rejects(modes.engine({ specPath, admission: before }, { resolveModel: () => assert.fail('provider opened') }), /digest|changed/i);
});

test('T11 case IDs come from the admitted rules and cover the complete population', () => {
  const ctx = { meta: admit(source), cases: {}, store: () => 'ok', direction: () => '' };
  const pos = positions['hecate.enumerate'];
  const tree = (...rules) => ({ title: 'group', children: rules.map((spec, i) => ({ title: 'test_' + i, spec })) });
  const f = { scope: 'card:offset', case_limit: 2 };
  assert.equal(pos.parse(JSON.stringify(tree('R999')), f, ctx).ok, false);
  assert.equal(pos.parse(JSON.stringify(tree('R1','R1')), f, ctx).ok, true);
  pos.fill(tree('R1','R1'), f, ctx);
  assert.throws(() => positions['megistus.testgen'].request(f, ctx), /R2/);
  pos.fill(tree('R2'), f, ctx);
  const prompt = positions['megistus.testgen'].request(f,ctx).user;
  assert.match(prompt,/R1/);
  assert.match(prompt,/R2/);
  const roster = { archimedes: { cases: { hash: ['scope','path','"R999"','bad'] } } };
  assert.throws(() => positions['megistus.testgen'].request({ ...f, ...roster }, ctx), /R999/);
});

test('T09 terminal delivery binds project file, view and rule map to the running job', async () => {
  let sent;
  const store = { projectFiles: () => [{ id: 2, name: 'a.md', text: source }], defaultModel: () => ({ id: 3, provider: 'local' }) };
  const runs = createRuns({ store, dataDir: tmp(), deliveryFor: () => delivery,
    runEngineJob: async job => { sent = job; return { engine_result: {} }; } });
  await runs.start({ projectId: 1, fileId: 2, approveDownload: true });
  assert.equal(sent.admission.digest, sha256(fs.readFileSync(sent.specPath)));
  assert.deepEqual(sent.admission.ruleMap, delivery.ruleMap);
  assert.equal(sent.admission.fileId, 2);
  assert.equal(sent.admission.revision, 'v1');
});

test('T11 every supplied case needs its own witness even when two refer to R1', () => {
  const ctx = { meta: admit(source) };
  const f = { archimedes: { cases: { a: ['c','0','"R1"','zero'], b: ['c','1','R1','one'], c: ['c','2','R2','negative'] } } };
  const parse = tests => positions['megistus.testgen'].parse('=== FILE tests/test_offset.py ===\n# generated\n=== END ===\n' +
    '=== FILE tests/test_offset.witness.json ===\n' + JSON.stringify({ tests }) + '\n=== END ===', f, ctx);
  const tests = { 'C.test_r1_zero': { case: 'a' }, 'C.test_r2_negative': { case: 'c' } };
  assert.match(parse(tests).reason, /missing witness for b/);
  assert.match(parse({ ...tests, 'C.test_r2_one': { case: 'b' } }).reason, /wrong rule/);
  assert.equal(parse({ ...tests, 'C.test_r1_one': { case: 'b' } }).ok, true);
});

test('T15 offset through the legacy runner rejects the identity function and exercises a negative input', async (t) => {
  const original = process.env.VIA_BOX;
  process.env.VIA_BOX = 'none';
  t.after(() => { if (original === undefined) delete process.env.VIA_BOX; else process.env.VIA_BOX = original; });
  const previous = process.env.VIA_BOX;
  process.env.VIA_BOX = 'none'; // This fixture runs only the literal Python samples below.
  t.after(() => { if (previous === undefined) delete process.env.VIA_BOX; else process.env.VIA_BOX = previous; });
  const { runMake } = require('../../src/main/make/loop');
  const jobDir = tmp(), specPath = path.join(jobDir, 'offset.md');
  fs.writeFileSync(specPath, source);
  const block = (file, body) => '=== FILE ' + file + ' ===\n' + body + '\n=== END ===';
  const replies = [
    block('tests/test_offset.py', 'import unittest\nfrom offset import offset\nclass Offset(unittest.TestCase):\n    def test_r1_zero(self):\n        self.assertEqual(offset(0), 1)\n    def test_r2_negative(self):\n        self.assertEqual(offset(-1), 0)'),
    block('src/offset.py', 'def offset(x):\n    return x'),
    // Three separately mutable terms exercise the legacy runner's minimum mutation count.
    block('src/offset.py', 'def offset(x):\n    return (x + 1) + 1 - 1'),
  ];
  const prompts = [];
  const result = await runMake({ specPath, jobDir, box: 'none', conn: { provider: 'local' },
    call: async ({ user }) => { prompts.push(user); return { text: replies.shift() }; } });
  assert.equal(result.status, 'shipped', result.reason);
  assert.equal(result.receipt.spec_sha256, delivery.digest);
  assert.equal(result.receipt.green.passed, 2);
  assert.match(prompts[2], /AssertionError/);
});
