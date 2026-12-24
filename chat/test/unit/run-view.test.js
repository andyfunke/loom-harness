const test = require('node:test');
const assert = require('node:assert/strict');
const { view } = require('../../src/main/make/runview');

const done = { status: 'engine-ended', error: null, stopped: false, engine_result: { admissions: 3 },
  run_report: { inference: { calls: 2, retries: 0, refused: 0, errors: 0 }, time: { total_ms: 900 }, fixes: { mechanical_fired: 'not measured', model_fired: 'not measured' }, tests: 'not measured', canaries: 'not measured', gaps: ['g1'],
    telemetry: { summary: { run: { calls: 2, input_tokens: 10, output_tokens: 20, total_tokens: 30, duration_ms: 400 } } } } };

test('T-V1 view of a finished run', () => {
  const v = view(done, [{ code: 'horus.epochs', by: 'code', outcome: 'answered' }, { code: 'hecate.enumerate', by: 'model', outcome: 'answered' }]);
  assert.equal(v.headline, 'finished');
  assert.equal(v.counts.answered_by_code + v.counts.answered_by_model + v.counts.not_filled, v.positions.length);
  assert.equal(v.canaries, 'not placed');
  assert.equal(v.receipts, 'not computed');
  assert.equal(v.tokens.input, 10);
});
test('T-V2 view of a run held at an unfilled position', () => {
  const r = { ...done, engine_result: null, stopped: true, error: 'horus.zzz: horus.zzz is not filled yet (no module for it)' };
  const v = view(r, [{ code: 'horus.zzz', by: 'nobody', outcome: 'stopped: horus.zzz is not filled yet (no module for it)' }]);
  assert.equal(v.headline, 'held at horus.zzz: not filled');
  assert.deepEqual(v.notFilled, ['horus.zzz']);
  assert.equal(v.counts.not_filled, 1);
  assert.equal(v.positions[0].by, 'not filled');
});
test('T-V3 view with no telemetry says not measured and never throws', () => {
  for (const input of [{}, undefined, null]) {
    const v = view(input, undefined);
    assert.equal(v.tokens.input, 'not measured');
    assert.equal(v.speed.tps, 'not measured');
    assert.equal(v.time.total_ms, 'not measured');
    assert.equal(v.canaries, 'not placed');
  }
});
test('a stop by the user and a failure have their own headlines', () => {
  assert.equal(view({ stopped: true, error: null }, []).headline, 'stopped by the user');
  assert.equal(view({ error: 'boom' }, []).headline, 'failed: boom');
});
test('T-V4 an engine that ends holding its work is held, never finished', () => {
  const r = { ...done, exit: 1, engine_result: { held: 'partial: 2 residuals; Testgen/ROOT: born marks refused' } };
  assert.equal(view(r, [{ code: 'horus.born', by: 'code', outcome: 'answered' }]).headline, 'held: partial: 2 residuals; Testgen/ROOT: born marks refused');
  assert.equal(view({ ...done, exit: 2, engine_result: {} }, []).headline, 'failed: the engine ended with exit 2');
});
test('T-V5 a held release check is held, never finished', () => {
  const r = { ...done, exit: 1, engine_result: { held: 'false-battery: changed battery file judge.py' } };
  assert.match(view(r, [{ code: 'horus.deliver', by: 'code', outcome: 'answered' }]).headline, /^held: false-battery/);
});
