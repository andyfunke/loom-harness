// What a finished or stopped run looks like in the window. Plain data; it never throws.
// A figure nothing recorded is the text "not measured", never 0 and never a guess.
const NM = 'not measured';
const num = (v) => (typeof v === 'number' ? v : NM);

function view(result, positions) {
  const r = result && typeof result === 'object' ? result : {};
  const list = Array.isArray(positions) ? positions : Array.isArray(r.positions) ? r.positions : [];
  const rep = r.run_report && typeof r.run_report === 'object' ? r.run_report : {};
  const rows = list.map((p) => ({ code: p.code, by: p.by === 'nobody' ? 'not filled' : p.by === 'model' ? 'model' : 'code', outcome: p.outcome || 'working' }));
  const notFilled = rows.filter((p) => p.by === 'not filled').map((p) => p.code);
  const counts = {
    answered_by_code: rows.filter((p) => p.by === 'code').length,
    answered_by_model: rows.filter((p) => p.by === 'model').length,
    not_filled: notFilled.length,
  };
  let headline;
  if (notFilled.length) headline = `held at ${notFilled[0]}: not filled`;
  else if (r.status === 'held') headline = `held: ${r.reason || 'a check did not pass'}`;
  else if (r.engine_result && r.engine_result.held && !(r.stopped && !r.error)) headline = `held: ${String(r.engine_result.held)}`;
  else if (r.stopped && !r.error) headline = 'stopped by the user';
  else if (r.error) headline = `failed: ${r.error}`;
  else if (r.engine_result && typeof r.engine_result === 'object' && !(r.exit > 0)) headline = 'finished';
  else if (r.engine_result && typeof r.engine_result === 'object') headline = `failed: the engine ended with exit ${r.exit}`;
  else headline = 'failed: the engine gave no result';
  const sum = rep.telemetry && rep.telemetry.summary && rep.telemetry.summary.run;
  const inf = rep.inference || {};
  const t = rep.time;
  const tps = sum && sum.duration_ms > 0 && typeof sum.output_tokens === 'number' ? Math.round((sum.output_tokens / (sum.duration_ms / 1000)) * 10) / 10 : NM;
  return {
    headline, positions: rows, counts, notFilled,
    inference: { calls: num(inf.calls), retries: num(inf.retries), refused: num(inf.refused), errors: num(inf.errors) },
    tokens: { input: sum ? num(sum.input_tokens) : NM, output: sum ? num(sum.output_tokens) : NM, reasoning: sum && typeof sum.reasoning_tokens === 'number' ? sum.reasoning_tokens : NM },
    speed: { tps },
    time: { total_ms: t && typeof t === 'object' ? num(t.total_ms) : NM },
    fixes: rep.fixes || NM,
    tests: rep.tests || NM,
    canaries: rep.canaries && typeof rep.canaries === 'object' ? rep.canaries : 'not placed',
    receipts: 'not computed',
    gaps: Array.isArray(rep.gaps) ? rep.gaps : [],
  };
}

module.exports = { view };
