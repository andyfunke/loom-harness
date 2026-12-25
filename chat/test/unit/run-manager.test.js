const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { openStore } = require('../../src/main/store');
const { createRuns } = require('../../src/main/make/runs');

const KEY = 'sk-WIRE-TEST-NOT-A-REAL-KEY';
const keys = { async seal(s) { return Buffer.from('sealed:' + s); }, async open(b) { return b.toString().replace('sealed:', ''); } };

function setup(job, extra = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-mgr-'));
  const store = openStore(dir);
  const p = store.createProject('p');
  const text = fs.readFileSync(path.join(__dirname, '../fixtures/wordfreq/spec.md'), 'utf8');
  const spec = store.addProjectFile(p, { name: 'spec.md', size: text.length, text });
  const local = store.saveModel({ provider: 'local', model: '', baseUrl: 'http://127.0.0.1:1234/v1', modelOptional: true });
  const events = [];
  // an engine folder that looks present, so the download approval is not asked
  if (!extra.noEngine) {
    const d = path.join(dir, 'engine');
    const lock = require('../../src/main/make/engine-lock.json');
    fs.mkdirSync(path.join(d, 'chiron', ...lock.root.split('/'), 'scripts'), { recursive: true });
    fs.writeFileSync(path.join(d, 'chiron', ...lock.root.split('/'), 'scripts', 'dispatch.py'), '');
    fs.mkdirSync(path.join(d, 'pkg'), { recursive: true });
  }
  const runs = createRuns({ store, keys, dataDir: dir, emit: (e) => events.push(e), runEngineJob: job });
  return { dir, store, p, spec, local, runs, events };
}
const until = async (f) => { for (let i = 0; i < 200; i++) { if (await f()) return; await new Promise((r) => setTimeout(r, 10)); } throw new Error('timed out'); };
const okResult = { status: 'engine-ended', positions: [{ code: 'horus.epochs', by: 'code', outcome: 'answered' }], run_report: {}, error: null, stopped: false, engine_result: { admissions: 1 } };
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);

test('T-M1 start runs the job, answers at once, and get reaches finished', async () => {
  const { runs, p, spec, local } = setup(async (job, deps) => { deps.onPosition({ code: 'horus.epochs', by: 'code', outcome: 'working' }); deps.onPosition({ code: 'horus.epochs', by: 'code', outcome: 'answered' }); return okResult; });
  const { id } = await runs.start({ projectId: p, fileId: spec, modelId: local });
  assert.ok(id);
  await until(() => runs.get(id).status === 'finished');
  assert.equal(runs.get(id).report.headline, 'finished');
  assert.equal(runs.list(p)[0].id, id);
});
test('T-M2 a second start while one runs is refused', async () => {
  let release; const gate = new Promise((r) => { release = r; });
  const { runs, p, spec, local } = setup(async () => { await gate; return okResult; });
  await runs.start({ projectId: p, fileId: spec, modelId: local });
  await assert.rejects(() => runs.start({ projectId: p, fileId: spec, modelId: local }), /a run is already running/);
  release();
});
test('T-M3 without an engine folder and without approval, nothing starts', async () => {
  let called = 0;
  const { runs, p, spec, local } = setup(async () => { called++; return okResult; }, { noEngine: true });
  await assert.rejects(() => runs.start({ projectId: p, fileId: spec, modelId: local }), /^Error: needs approval: the engine is downloaded from raw\.githubusercontent\.com, hash-checked against the pinned list/);
  assert.equal(called, 0);
  assert.equal(runs.engineStatus().present, false);
});
test('T-M4 the saved key reaches the job and appears nowhere else', async () => {
  let seen;
  const { runs, store, p, spec, dir, events } = setup(async (job, deps) => { seen = deps.conn; throw new Error('upstream said ' + KEY + ' is wrong'); });
  const m = store.saveModel({ provider: 'openai', model: 'gpt-x', baseUrl: 'https://api.openai.com/v1', keyBlob: await keys.seal(KEY) });
  const { id } = await runs.start({ projectId: p, fileId: spec, modelId: m });
  await until(() => runs.get(id).status === 'failed');
  assert.equal(seen.key, KEY);
  const half = KEY.slice(Math.floor(KEY.length / 2));
  const text = JSON.stringify([runs.get(id), runs.list(p), events]);
  assert.ok(!text.includes(KEY) && !text.includes(half));
  for (const f of walk(path.join(dir, 'runs'))) { const t = fs.readFileSync(f, 'utf8'); assert.ok(!t.includes(KEY) && !t.includes(half), f); }
});
test('T-M5 a saved frontier model without a key refuses', async () => {
  const { runs, store, p, spec } = setup(async () => okResult);
  const m = store.saveModel({ provider: 'openai', model: 'gpt-x', baseUrl: 'https://api.openai.com/v1' });
  await assert.rejects(() => runs.start({ projectId: p, fileId: spec, modelId: m }), /This model needs its key saved in Settings/);
});
test('T-M6 stop ends a running job and the state becomes stopped', async () => {
  let stopped = false;
  const { runs, p, spec, local } = setup((job, deps) => new Promise((resolve) => { deps.onEngine({ stop() { stopped = true; resolve({ ...okResult, stopped: true, engine_result: null }); }, child: { pid: 0 } }); }));
  const { id } = await runs.start({ projectId: p, fileId: spec, modelId: local });
  await until(() => runs.get(id).status === 'running');
  await until(() => true);
  runs.stop(id);
  await until(() => runs.get(id).status === 'stopped');
  assert.ok(stopped);
  assert.equal(runs.get(id).report.headline, 'stopped by the user');
});
test('T-M7 state.json and job.json hold no key and no key_blob', async () => {
  const { runs, store, p, spec, dir } = setup(async () => okResult);
  const m = store.saveModel({ provider: 'openai', model: 'gpt-x', baseUrl: 'https://api.openai.com/v1', keyBlob: await keys.seal(KEY) });
  const { id } = await runs.start({ projectId: p, fileId: spec, modelId: m });
  await until(() => runs.get(id).status === 'finished');
  for (const n of ['state.json', 'job.json']) {
    const t = fs.readFileSync(path.join(dir, 'runs', String(id), n), 'utf8');
    assert.ok(!t.includes(KEY) && !t.includes('key_blob') && !t.includes('sealed'), n);
  }
});
test('a run with no model chosen says so', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-mgr-'));
  const store = openStore(dir);
  const p = store.createProject('p');
  const text = fs.readFileSync(path.join(__dirname, '../fixtures/wordfreq/spec.md'), 'utf8');
  const spec = store.addProjectFile(p, { name: 'spec.md', size: text.length, text });
  const runs = createRuns({ store, keys, dataDir: dir, emit() {}, runEngineJob: async () => okResult });
  await assert.rejects(() => runs.start({ projectId: p, fileId: spec }), /no model chosen/);
});

test('T-M8 a job that ends with the engine holding its work is held, not finished', async () => {
  const { runs, p, spec, local } = setup(async () => ({ ...okResult, exit: 1, engine_result: { held: 'partial: 1 residuals' } }));
  const { id } = await runs.start({ projectId: p, fileId: spec, modelId: local });
  await until(() => runs.get(id).status !== 'running');
  assert.equal(runs.get(id).status, 'held');
  assert.match(runs.get(id).report.headline, /^held: partial/);
});
