// The six judgments of a gate. The model judges from the report; code only checks the answer is complete
// and writes a record for each guard the model passed. It never passes a guard itself.
const fs = require('fs');
const path = require('path');

const GUARDS = ['G1', 'G2', 'G3', 'G4', 'G5', 'G6'];
const VERDICTS = ['PASS', 'FAIL', 'UNAFFECTED'];
const schema = { type: 'object', properties: Object.fromEntries([...GUARDS.map((g) => [g, { type: 'string', enum: VERDICTS }]), ['notes', { type: 'string' }],
  ['spec_gaps', { type: 'array', items: { type: 'object', properties: { judgment: { type: 'string' }, note: { type: 'string' } }, required: ['judgment', 'note'], additionalProperties: false } }]]),
required: GUARDS, additionalProperties: false };

// The report lists every file by full path, which can fill the whole window before the test rows. Shorten each path
// to its last two parts and keep every other field whole, so the judge sees the rows and not only the list.
const compactReport = (text, limit) => {
  let v;
  try { v = JSON.parse(text); } catch { return text.slice(0, limit); }
  if (v && Array.isArray(v.files)) { v.file_count = v.files.length; delete v.files; }
  if (v && Array.isArray(v.rows)) {
    // One short line per test: its name, status and the spec lines it checks. A row that is not green keeps its error whole.
    const by = {};
    for (const r of v.rows) by[r.status] = (by[r.status] || 0) + 1;
    v.row_counts = by;
    v.rows = v.rows.map((r) => (r.status === 'green' ? `${r.test} green ${(r.spec_keys || []).join(',')}` : { test: r.test, status: r.status, error: r.error, line: r.line, spec_keys: r.spec_keys }));
  }
  for (const k of ['tombstone_log', 'graves', 'model_calls']) if (v && v[k] !== undefined && JSON.stringify(v[k]).length > 600) delete v[k];
  const out = JSON.stringify(v);
  return out.length <= limit ? out : out.slice(0, limit);
};
const readRef = (f, ref, limit) => { try { return compactReport(fs.readFileSync(path.join(f.reference_store, ref.sha256), 'utf8'), limit); } catch { return ''; } };
const procedure = (f) => { try { return fs.readFileSync(f.procedure, 'utf8').slice(0, 5000); } catch { return ''; } };

// A FAIL whose own notes cite nothing the report shows (no row that is red, hollow or not run) contradicts its evidence.
// It is sent back once with the contradiction named; both replies stay in the receipts. Never more than once, and code
// never turns a FAIL into a PASS.
const seen = new Map();
const nonGreenOf = (text) => { try { const v = JSON.parse(text); const c = v.row_counts || v.summary || {}; return Object.entries(c).filter(([k]) => k !== 'green').reduce((n, [, x]) => n + (Number(x) || 0), 0); } catch { return null; } };

function gate(code) {
  return {
    kind: 'model',
    request: (f, ctx) => {
      const report = f.report && f.report.sha256 && f.reference_store ? readRef(f, f.report, 9000) : '';
      seen.set(`${f.ticket}|${f.revision}`, { nonGreen: nonGreenOf(report), asked: (seen.get(`${f.ticket}|${f.revision}`) || {}).asked || false });
      return {
        system: 'You are Megistus, judging one gate. You change no file. Reply with one JSON object only.',
        user: `${ctx.direction(code) || ''}\n${f.read_only || ''}\n${f.judge_from || ''}\n\nReply {"G1":..,"G2":..,"G3":..,"G4":..,"G5":..,"G6":..,"notes":"what failed, naming the test, file and line, for each judgment that is not PASS","spec_gaps":[]} with each G a PASS, FAIL or UNAFFECTED. UNAFFECTED is only for a judgment carried from an earlier pass (carried here: ${(f.carried || []).join(', ') || 'none'}); every other judgment is PASS or FAIL, and the engine counts only PASS.\n` +
          `\nREPORT:\n${report || '(no report in this frame)'}\n\nPROCEDURE:\n${procedure(f)}\n\nSPEC:\n${ctx.specText}`,
        maxTokens: 700, schema };
    },
    parse: (text, f) => {
      let v;
      try { v = JSON.parse(text); } catch { return { ok: false, reason: 'the reply is not JSON', kind: 'shape' }; }
      const bad = GUARDS.filter((g) => !VERDICTS.includes(v && v[g]));
      if (bad.length) return { ok: false, reason: 'each of G1 to G6 must be PASS, FAIL or UNAFFECTED; missing or wrong: ' + bad.join(', '), kind: 'shape' };
      const loose = GUARDS.filter((g) => v[g] === 'UNAFFECTED' && !((f && f.carried) || []).includes(g));
      if (loose.length) return { ok: false, kind: 'content', reason: `${loose.join(', ')} cannot be UNAFFECTED: nothing was carried for it. Answer PASS or FAIL.` };
      const st = f && seen.get(`${f.ticket}|${f.revision}`);
      const fails = GUARDS.filter((g) => v[g] === 'FAIL');
      if (st && st.nonGreen === 0 && fails.length && !st.asked) {
        st.asked = true;
        return { ok: false, kind: 'content', reason: `The report shows no row that is red, hollow or not run (row counts are in the report), yet you judged ${fails.join(', ')} FAIL. Name the row or the spec line behind each FAIL. If you cannot, say which evidence is missing. The verdict stays yours.` };
      }
      return { ok: true, value: v };
    },
    fill: (v, f, ctx, actor) => {
      const out = { value: GUARDS.map((g) => v[g]).join(','), notes: v.notes || '', spec_gaps: v.spec_gaps || [] };
      const gateRecords = {};
      for (const g of GUARDS) {
        out[g] = v[g];
        if (v[g] === 'PASS') gateRecords[g] = ctx.store('gate', { kind: 'gate', ticket: f.ticket, revision: f.revision, gate: g, verdict: 'PASS', actor });
      }
      out.gateRecords = gateRecords;
      out.records = true;
      return out;
    },
  };
}

module.exports = { gate, GUARDS, compactReport };
