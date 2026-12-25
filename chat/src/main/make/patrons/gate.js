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

// Facts the host computed itself, handed to the judge as facts and not as a verdict: the born marks (each test green on the
// right code and red on a decoy), what the test step closed, and why root copies of card tests exist.
function hostFacts(work) {
  if (!work) return '';
  const out = [];
  try {
    for (const feature of fs.readdirSync(path.join(work, 'build'))) {
      const f = path.join(work, 'build', feature, 'born-out', `born-${feature}.json`);
      if (!fs.existsSync(f)) continue;
      const b = JSON.parse(fs.readFileSync(f, 'utf8'));
      out.push(`born ${feature}: ${JSON.stringify(b.summary)}; marks ${(b.marks || []).length}, cases ${(b.cases || []).length}`);
    }
  } catch { /* none */ }
  try {
    const r = JSON.parse(fs.readFileSync(path.join(work, 'testgen', 'report.json'), 'utf8'));
    out.push(`test step: ${JSON.stringify(r.counts)}; open obligations ${(r.open || []).length}; obligations asked of the person because the spec does not settle them ${(r.asked || []).length}; spec questions ${(r.questions || []).length}; expected answers by basis: ${JSON.stringify((r.tests || []).reduce((a, t) => { a[t.basis] = (a[t.basis] || 0) + 1; return a; }, {}))} (agreement means two independent reference functions gave the same answer)`);
  } catch { /* none */ }
  try {
    const m = JSON.parse(fs.readFileSync(path.join(work, 'mutation', 'study.json'), 'utf8'));
    out.push(`MUTATION STUDY (run by code, fixed operator list, no model; survivors first; a timeout is not a kill): ${m.total} mutants of the built function: ${m.survived} survived, ${m.killed} killed, ${m.timed_out} timed out, ${m.not_valid_code} not valid code; ${m.instrumentation_mutants_not_run} mutants of canary instrumentation lines were not run; took ${m.ms} ms; code sha256 ${m.code_sha256.slice(0, 12)}, kept tests sha256 ${m.tests_sha256.slice(0, 12)}`);
    for (const x of m.mutants.filter((r) => r.result !== 'killed')) out.push(`  ${x.result}: line ${x.line}, ${x.kind}, ${x.change}`);
    out.push(`REPLAY (same tests, same code bytes, run twice): first ${m.replay.first.slice(0, 12)}, second ${m.replay.second.slice(0, 12)}, ${m.replay.same ? 'same result' : 'RESULTS DIFFER'}; mutants killed per kept test file: ${JSON.stringify(m.kills_by_test_file)}`);
  } catch { out.push('mutation study: not run'); }
  try {
    const r = JSON.parse(fs.readFileSync(path.join(work, 'testgen', 'report.json'), 'utf8'));
    {
      const c = r.counts || {}; const se = r.search || {};
      out.push(`how the obligations ended (three numbers, never added together): closed ${c.closed} (an input shows it and a broken version of its own spec line answers differently from the two agreeing reference functions; ${c.closed_by_search || 0} of these were found by the code search); vacuous, proven by complete enumeration ${c.vacuous_proven || 0}; not separated ${(r.undiscriminated || []).length}. The code search tried ${se.examined || 0} distinct inputs the reference functions agree on${se.error ? '; the search failed: ' + se.error : ''}; each line and way of breaking it was separated by some input this many times: ${(se.lines || []).map((l) => l.line + ' ' + l.mode + ' ' + l.separated).join(', ')}. Broken calculators reused from earlier runs (frozen, unchanged spec line): ${(r.breaks || []).filter((b) => b.reused).length}; new this run: ${(r.breaks || []).filter((b) => !b.reused && b.src_sha).length}; rewritten for separating too rarely: ${r.breakRewrites || 0}.${(r.lineQuestions || []).length ? ' Questions for the owner (a calculator that never separated while another of the same rule did; the rule may be implied by other rules; left out of the closed count): ' + r.lineQuestions.map((q) => q.line + ' ' + q.mode).join(', ') + '.' : ''}`);
    }
    if ((r.undiscriminated || []).length) {
      out.push(`NOT SEPARATED (defined here): ${(r.undiscriminated || []).length} obligations are each shown by at least one input, but in the inputs the code searched no input made any broken version of the obligation's own spec line answer differently from the two agreeing reference functions. They are not closed and not red rows; they stand with the count of inputs searched, and are not proven vacuous. The step wrote ${(r.breaks || []).filter((b) => b.status === 'used').length} usable broken versions (one per spec line and way of breaking it) from the spec alone; ${(r.breaks || []).filter((b) => b.status !== 'used').length} were thrown out as broken in other ways.`);
      for (const u of (r.undiscriminated || []).slice(0, 80)) out.push(`not separated: obligation ${u.key}, rule ${u.rule}, ${u.param} ${u.meaning}; ${u.reason}`);
    }
    for (const a of r.asked || []) out.push(`asked of the person (not closed, not a failure of a test): obligation ${a.key}, rule ${a.rule}, ${a.meaning}; ${a.reason}`);
  } catch { /* none */ }
  try {
    const caseOf = (dir) => { const m = {}; for (const f of fs.readdirSync(dir).filter((x) => /\.witness\.json$/.test(x))) { const w = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); for (const t of Object.values(w.tests || {})) if (t.case) (m[t.case] = m[t.case] || []).push(f.replace(/\.witness\.json$/, '')); } return m; };
    const root = caseOf(path.join(work, 'build', 'ROOT', 'tests'));
    const cases = Object.keys(root);
    const per = cases.map((c) => `${root[c].filter((f) => !/_root_/.test(f)).length} card-writer + ${root[c].filter((f) => /_root_/.test(f)).length} root-writer`);
    out.push(`root cases ${cases.length}; test files per case, each with a matching witness file naming the case: ${per.join('; ')}`);
  } catch { /* none */ }
  out.push('root_ test files are copies of card tests: the engine requires tests from both writers for every root case, so each root case carries one copy.');
  return out.length ? `\nHOST FACTS (computed by code, not a verdict):\n- ${out.join('\n- ')}\n` : '';
}

function gate(code) {
  return {
    kind: 'model',
    request: (f, ctx) => {
      const report = f.report && f.report.sha256 && f.reference_store ? readRef(f, f.report, 9000) : '';
      seen.set(`${f.ticket}|${f.revision}`, { nonGreen: nonGreenOf(report), asked: (seen.get(`${f.ticket}|${f.revision}`) || {}).asked || false });
      return {
        system: 'You are Megistus, judging one gate. You change no file. Reply with one JSON object only.',
        user: `${ctx.direction(code) || ''}\n${f.read_only || ''}\n${f.judge_from || ''}\n\nReply {"G1":..,"G2":..,"G3":..,"G4":..,"G5":..,"G6":..,"notes":"what failed, naming the test, file and line, for each judgment that is not PASS","spec_gaps":[]} with each G a PASS, FAIL or UNAFFECTED. UNAFFECTED is only for a judgment carried from an earlier pass (carried here: ${(f.carried || []).join(', ') || 'none'}); every other judgment is PASS or FAIL, and the engine counts only PASS.\n` +
          `${hostFacts(ctx.work)}\nREPORT:\n${report || '(no report in this frame)'}\n\nPROCEDURE:\n${procedure(f)}\n\nSPEC:\n${ctx.specText}`,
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

module.exports = { gate, GUARDS, compactReport, hostFacts };
