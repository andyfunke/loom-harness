const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { runJob } = require('../../src/main/make/job');
const { startEngine } = require('../../src/main/make/line');

process.env.VIA_BOX = 'none';
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'run-hooks-'));
const SPEC = 'One Python module `wordfreq.py` with one public function.\n\n    top_words(text: str) -> list\n\n- R1. x\n';
const FRAME = { ticket: 't', revision: 'v', address: 'A/1', output: 'o', scope: 'ROOT' };
const quiet = () => ({ signal: new AbortController().signal, activity() {} });

function setup(extra = {}) {
  const dir = tmp();
  const spec = path.join(dir, 'spec.md');
  fs.writeFileSync(spec, SPEC);
  const job = { mode: 'engine', specPath: spec, jobDir: path.join(dir, 'j'), engineDir: path.join(dir, 'eng'), box: 'none', python: 'python3', baseUrl: 'http://127.0.0.1:1234/v1', maxCalls: 10, preflight: false, ...extra };
  const file = path.join(dir, 'job.json');
  fs.writeFileSync(file, JSON.stringify(job));
  const ensurePackage = async () => ({ chironDir: path.join(dir, 'eng/chiron/skills/chiron-constellation'), pkgDir: path.join(dir, 'eng/pkg') });
  return { dir, file, ensurePackage };
}

test('engine mode reports each position through deps.onPosition as it is answered', async () => {
  const { file, ensurePackage } = setup();
  const seen = [];
  const r = await runJob(file, {
    resolveModel: async () => 'gemma', contextOf: async () => 8192, ensurePackage,
    onPosition: (p) => seen.push(p),
    startEngine: (o) => ({ stop() {}, finished: (async () => {
      await o.handler({ kind: 'frame', id: 2, code: 'horus.epochs', frame: FRAME, ...quiet() });
      await o.handler({ kind: 'frame', id: 3, code: 'horus.settle', frame: FRAME, ...quiet() });
      return { exit: 0, result: { admissions: 1 }, ignored: 0, stopped: false, error: null };
    })() }),
  });
  const ended = seen.filter((p) => p.outcome === 'answered');
  assert.deepEqual(ended.map((p) => [p.code, p.by, p.outcome]), r.positions.map((p) => [p.code, p.by, p.outcome]));
  assert.deepEqual(seen.filter((p) => p.outcome === 'working').map((p) => p.code), ['horus.epochs', 'horus.settle']);
});

test('an unfilled position is reported as not filled and the run ends held, never passed', async () => {
  const { file, ensurePackage } = setup();
  const seen = [];
  const r = await runJob(file, {
    resolveModel: async () => 'gemma', contextOf: async () => 8192, ensurePackage,
    onPosition: (p) => seen.push(p),
    startEngine: (o) => ({ stop() {}, finished: (async () => {
      try { await o.handler({ kind: 'frame', id: 2, code: 'horus.zzz', frame: FRAME, ...quiet() }); } catch (e) {
        return { exit: null, result: null, ignored: 0, stopped: true, error: `horus.zzz: ${e.message}` };
      }
      return { exit: 0, result: { admissions: 1 }, ignored: 0, stopped: false, error: null };
    })() }),
  });
  const p = r.positions.find((x) => x.code === 'horus.zzz');
  assert.equal(p.by, 'nobody');
  assert.match(p.outcome, /^stopped:/);
  assert.equal(r.status, 'engine-ended');
  assert.match(r.error, /horus\.zzz/);
  assert.equal(r.run_report.steps.unfilled, 1);
  assert.equal(seen.filter((x) => x.outcome !== 'working').length, 1);
});

test('deps.conn replaces the local connection and no model lookup happens', async () => {
  const { file, ensurePackage } = setup();
  let got = null;
  await runJob(file, {
    conn: { provider: 'openai', model: 'm', baseUrl: 'http://127.0.0.1:1/v1', key: 'K' },
    resolveModel: async () => { throw new Error('model lookup must not happen'); },
    contextOf: async () => 8192, ensurePackage,
    call: async (o) => { got = o; return { text: JSON.stringify({ title: 't', children: [{ title: 'g', children: [{ title: 'c', spec: 'R1' }] }] }), usage: { input: 1, output: 1 }, cut: false, stop: null, error: null, ms: 1, startAt: 1, endAt: 2 }; },
    startEngine: (o) => ({ stop() {}, finished: (async () => {
      await o.handler({ kind: 'frame', id: 2, code: 'hecate.enumerate', frame: FRAME, ...quiet() });
      return { exit: 0, result: { admissions: 1 }, ignored: 0, stopped: false, error: null };
    })() }),
  });
  assert.equal(got.conn.key, 'K');
  assert.equal(got.conn.provider, 'openai');
});

test('a connection with no thinking control drops thinking and records that; a local one keeps it', async () => {
  const run = async (conn) => {
    const { file, ensurePackage } = setup();
    const calls = [];
    const r = await runJob(file, {
      ...(conn ? { conn } : { resolveModel: async () => 'gemma' }), contextOf: async () => 8192, ensurePackage,
      // the stream is what the model call goes through, so the test stands in at that level
      streamFor: () => async () => ({ usage: { input: 1, output: 1 }, cut: false }),
      call: async (o) => { calls.push(o); return { text: '```\n=== FILE tests/test_wordfreq.py ===\nx\n=== END ===\n```', usage: { input: 1, output: 1 }, cut: false, stop: null, error: null, ms: 1, startAt: 1, endAt: 2 }; },
      startEngine: (o) => ({ stop() {}, finished: (async () => {
        try { await o.handler({ kind: 'frame', id: 2, code: 'megistus.testgen', frame: { ...FRAME, archimedes: { cases: { sample: [FRAME.scope, 'root/0', 'R1', 'a case'] } } }, ...quiet() }); } catch { /* the reply may be refused; the call is what is checked */ }
        return { exit: 0, result: { admissions: 1 }, ignored: 0, stopped: false, error: null };
      })() }),
    });
    return { calls, r };
  };
  const frontier = await run({ provider: 'openai', model: 'm', baseUrl: 'http://127.0.0.1:1/v1', key: 'K' });
  assert.ok(frontier.calls.length >= 1);
  assert.equal(frontier.calls[0].thinking, undefined);
  assert.equal(frontier.r.run_report.telemetry.records[0].thinking_note, 'not controllable on this endpoint');
  const local = await run(null);
  assert.equal(local.calls[0].thinking, 'on');
  assert.equal(local.r.run_report.telemetry.records[0].thinking_note, undefined);
});

test('stop ends the engine, the result says stopped, and its process is gone', async () => {
  const { file, ensurePackage } = setup();
  let eng = null;
  const fixture = path.join(__dirname, '..', 'fixtures', 'fake-dispatch.js');
  const pending = runJob(file, {
    resolveModel: async () => 'gemma', contextOf: async () => 8192, ensurePackage,
    onEngine: (e) => { eng = e; },
    startEngine: (o) => startEngine({ ...o, file: process.execPath, args: [fixture, 'silent'] }),
  });
  for (let i = 0; i < 100 && !eng; i++) await new Promise((r) => setTimeout(r, 20));
  assert.ok(eng, 'onEngine was called with the engine handle');
  const pid = eng.child.pid;
  eng.stop();
  const r = await pending;
  assert.equal(r.stopped, true);
  await new Promise((res) => setTimeout(res, 100));
  assert.throws(() => process.kill(pid, 0));
});
