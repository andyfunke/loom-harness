// The ship step. After the engine ends, whatever it produced is shipped: the code, the kept tests, one plain page
// (what works, what is flawed, which spec line each flaw belongs to, what healing tried, what the spec left open),
// the raw receipts, and an AST of every node with its hashkey, parent, time, state, canary and receipt.
// A flawed result is shipped and labelled flawed. It is never called passed.
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { spawnSync } = require('child_process');

const sha = (s) => crypto.createHash('sha256').update(s).digest('hex');
const readJson = (p, d) => { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return d; } };
const listFiles = (d) => { try { return fs.readdirSync(d); } catch { return []; } };

// Run each kept test file on its own against the shipped code. Returns one row per file and per test method.
function runKept(testsDir, codeFile, module, python = 'python3') {
  const rows = [];
  for (const f of listFiles(testsDir).filter((x) => /^test_.*\.py$/.test(x)).sort()) {
    const tmp = fs.mkdtempSync(path.join(require('os').tmpdir(), 'ship-'));
    fs.copyFileSync(path.join(testsDir, f), path.join(tmp, f));
    fs.copyFileSync(codeFile, path.join(tmp, module + '.py'));
    const r = spawnSync(python, ['-m', 'unittest', '-v', f.replace(/\.py$/, '')], { cwd: tmp, encoding: 'utf8', timeout: 120000 });
    const out = (r.stdout || '') + (r.stderr || '');
    const src = fs.readFileSync(path.join(testsDir, f), 'utf8');
    const methods = [];
    for (const m of out.matchAll(/^(test\w*) \(([^)]*)\)[^\n]*? \.\.\. (ok|FAIL|ERROR)/gm)) {
      const body = (src.match(new RegExp(`def ${m[1]}\\(self\\):\\n((?:        .*\\n?|\\n)*)`)) || [, ''])[1];
      methods.push({ name: m[1], state: m[3] === 'ok' ? 'green' : 'red', body: sha(body) });
    }
    rows.push({ file: f, methods, receipt: sha(out), ran: r.status !== null, exit: r.status, out });
    try { fs.rmSync(tmp, { recursive: true, force: true }); } catch { /* scratch */ }
  }
  return rows;
}

// Healing changes code. A reply is a whole new file; it is kept only when it compiles and leaves fewer red methods.
// It stops when everything is green, or when a full pass turns no red method green (it records which).
async function heal({ outDir, codeFile, testsDir, module, specText, ask, python = 'python3', maxPasses = 4 }) {
  const heals = [];
  let kept = runKept(testsDir, codeFile, module, python);
  const redOf = (rows) => rows.flatMap((k) => k.methods.filter((m) => m.state === 'red').map((m) => `${k.file}:${m.name}`));
  let red = redOf(kept);
  let ended = red.length ? 'max passes' : 'all green';
  for (let pass = 1; red.length && pass <= maxPasses; pass++) {
    const failing = kept.filter((k) => k.methods.some((m) => m.state === 'red' || !m.state) || k.exit !== 0).slice(0, 6).map((k) => k.out.slice(-1500)).join('\n---\n');
    const code = fs.readFileSync(codeFile, 'utf8');
    let text = '';
    try { text = await ask({ system: 'You repair one Python module so its tests pass. You change only the module, never a test. Reply with the whole new module in one fenced code block and nothing else.', user: `SPEC:\n${specText}\n\nCURRENT ${module}.py:\n${code}\n\nFAILING TEST OUTPUT:\n${failing}`, maxTokens: 4000 }); } catch (e) { heals.push({ id: `heal-${pass}`, t_ms: Date.now(), landed: false, note: 'model call failed: ' + e.message, red_before: red.length, red_after: red.length }); ended = 'model unavailable'; break; }
    const m = /```(?:python)?\n([\s\S]*?)```/.exec(text || '');
    const t0 = Date.now();
    if (!m) { heals.push({ id: `heal-${pass}`, t_ms: t0, landed: false, note: 'reply had no code block', red_before: red.length, red_after: red.length }); ended = 'no turn made'; break; }
    const tmp = path.join(outDir, `.cand-${pass}.py`);
    fs.writeFileSync(tmp, m[1]);
    const ok = spawnSync(python, ['-c', 'import sys;compile(open(sys.argv[1]).read(),"c","exec")', tmp]).status === 0;
    const rows = ok ? runKept(testsDir, tmp, module, python) : null;
    const after = rows ? redOf(rows) : red;
    const turned = red.filter((x) => !after.includes(x)).length;
    const landed = ok && after.length < red.length;
    heals.push({ id: `heal-${pass}`, t_ms: t0, landed, note: ok ? `${red.length} red before, ${after.length} after, ${turned} turned green` : 'candidate did not compile', red_before: red.length, red_after: after.length, candidate_sha: sha(m[1]) });
    if (landed) { fs.copyFileSync(tmp, codeFile); kept = rows; red = after; }
    try { fs.unlinkSync(tmp); } catch { /* scratch */ }
    if (!red.length) { ended = 'all green'; break; }
    if (!landed) { ended = 'a full pass turned no red method green'; break; }
  }
  return { heals, kept, ended };
}

async function ship({ jobDir, specText, module, engineResult, python, ask, planted = process.env.LOOM_RUN_LABEL === 'planted' }) {
  const outDir = path.join(jobDir, 'ship');
  fs.mkdirSync(path.join(outDir, 'tests'), { recursive: true });
  const report = readJson(path.join(jobDir, 'testgen', 'report.json'), null);
  const box = (() => { try { return fs.readFileSync(path.join(jobDir, 'testgen', 'canarybox.jsonl'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)); } catch { return []; } })();
  const stage = (s) => { const laid = box.find((b) => b.stage === s && b.phase === 'laid'); const end = box.find((b) => b.stage === s && b.phase === 'end'); return { laid: laid ? laid.t_ms : null, fired: end ? end.t_ms : null }; };
  const deliverFile = path.join(jobDir, 'deliver', module + '.py');
  const builtFile = path.join(jobDir, 'build', module, 'src', module + '.py');
  const delivered = fs.existsSync(deliverFile);
  const codeFile = delivered ? deliverFile : (fs.existsSync(builtFile) ? builtFile : null);
  const now = Date.now();

  const testsSrc = path.join(jobDir, 'build', module, 'tests');
  for (const f of listFiles(testsSrc)) fs.copyFileSync(path.join(testsSrc, f), path.join(outDir, 'tests', f));
  if (codeFile) fs.copyFileSync(codeFile, path.join(outDir, module + '.py'));
  let kept = codeFile ? runKept(testsSrc, codeFile, module, python) : [];
  let healEnd = null;
  const heals = [];
  if (codeFile && ask && kept.some((k) => k.methods.some((m) => m.state === 'red'))) {
    const shipped = path.join(outDir, module + '.py');
    const h = await heal({ outDir, codeFile: shipped, testsDir: testsSrc, module, specText, ask, python });
    heals.push(...h.heals); kept = h.kept; healEnd = h.ended;
    fs.mkdirSync(path.join(jobDir, 'heal'), { recursive: true });
    fs.writeFileSync(path.join(jobDir, 'heal', 'heals.json'), JSON.stringify(heals, null, 2));
  }
  const all = kept.flatMap((k) => k.methods.map((m) => ({ ...m, file: k.file })));
  const unique = new Set(all.map((m) => m.body)).size;
  const red = all.filter((m) => m.state === 'red');
  const rootTests = listFiles(path.join(jobDir, 'build', 'ROOT', 'tests')).filter((x) => /\.py$/.test(x)).length;

  const central = readJson(path.join(jobDir, 'build', 'report', 'report.json'), null);
  const pc = (central && central.flow && central.flow.counts) || null;
  const mut = readJson(path.join(jobDir, 'mutation', 'study.json'), null);
  const nodes = [];
  const add = (kind, id, parent, state, t, receipt, extra = {}) => {
    const key = sha(`${kind}|${id}|${parent || ''}`).slice(0, 12);
    nodes.push({ key, kind, id, parent: parent || null, t_ms: t.fired ?? t.laid ?? now, state, canary: { laid_ms: t.laid ?? now, fired_ms: t.fired ?? null }, receipt, ...extra });
    return key;
  };
  const root = add('spec', module, null, 'read', { laid: stage('obligations').laid, fired: stage('obligations').fired }, sha(specText || ''));
  const ruleKey = {};
  for (const m of (specText || '').matchAll(/^- ([A-Z]\d+)\.\s*(.*)$/gm)) ruleKey[m[1]] = add('spec_line', m[1], root, 'read', stage('obligations'), sha(m[0]), { text_sha: sha(m[2]) });
  const obl = (report && report.obligations) || [];
  const closedBy = {};
  for (const t of (report && report.tests) || []) for (const k of t.closed || []) (closedBy[k] = closedBy[k] || []).push(t.id);
  const openKeys = new Set(((report && report.open) || []).map((o) => o.key || o));
  const askedKeys = new Set(((report && report.asked) || []).map((o) => o.key));
  for (const o of obl) add('obligation', o.key, ruleKey[o.rule] || root, openKeys.has(o.key) ? 'open' : askedKeys.has(o.key) ? 'asked' : (closedBy[o.key] ? 'closed' : 'open'), stage('raw'), sha(JSON.stringify(o)), { closed_by: closedBy[o.key] || [] });
  const testKeys = {};
  for (const t of (report && report.tests) || []) testKeys[t.id] = add('test', t.id, root, 'written', stage('raw'), sha(JSON.stringify(t)), { basis: t.basis, source: t.source });
  const fileKeys = {};
  for (const k of kept) fileKeys[k.file] = add('test_file', k.file, root, k.methods.every((m) => m.state === 'green') && k.methods.length ? 'green' : 'red', { laid: now, fired: now }, k.receipt);
  const fn = codeFile ? add('function', module + '.py', root, 'written', { laid: stage('raw').fired, fired: fs.statSync(codeFile).mtimeMs | 0 }, sha(fs.readFileSync(codeFile, 'utf8'))) : null;
  for (const h of heals) add('heal', h.id, fn || root, h.landed ? 'landed' : 'tried', { laid: h.t_ms, fired: h.t_ms }, sha(JSON.stringify(h)));

  const engineDone = engineResult && /finished|delivered/.test(String(engineResult.headline || engineResult.status || '')) || delivered;
  const openCount = nodes.filter((n) => n.kind === 'obligation' && n.state === 'open').length;
  const askedCount = nodes.filter((n) => n.kind === 'obligation' && n.state === 'asked').length;
  const questions = (report && report.questions) || [];
  const flaws = [];
  if (!codeFile) flaws.push({ what: 'the engine produced no code', spec_line: 'all' });
  if (!delivered && codeFile) flaws.push({ what: 'the engine did not deliver; the built code is shipped as it stands', spec_line: 'all' });
  for (const m of red) flaws.push({ what: `test ${m.file} ${m.name} is still red after healing`, spec_line: 'see the test file' });
  if (openCount) flaws.push({ what: `${openCount} obligations are still open`, spec_line: 'see ast.jsonl' });
  const flawed = flaws.length > 0;
  const shipKey = add('ship', module, root, flawed ? 'flawed' : 'shipped', { laid: now, fired: now }, sha(JSON.stringify({ flaws, unique, total: all.length })));
  const unfinished = nodes.filter((n) => n.canary.fired_ms === null).length;

  fs.writeFileSync(path.join(outDir, 'ast.jsonl'), nodes.map((n) => JSON.stringify(n)).join('\n') + '\n');
  const receipts = { planted, engine: engineResult ? { headline: engineResult.headline || engineResult.status } : null, testgen: report ? { counts: report.counts, obligationsHash: report.obligationsHash } : null,
    kept: kept.map((k) => ({ file: k.file, receipt: k.receipt })), mutation_study: mut ? { total: mut.total, survived: mut.survived, killed: mut.killed, timed_out: mut.timed_out, ms: mut.ms, code_sha256: mut.code_sha256 } : null, canaries: { product_code: pc, nodes: nodes.length, laid: nodes.length, fired: nodes.length - unfinished, unfinished }, heals };
  fs.writeFileSync(path.join(outDir, 'receipts.json'), JSON.stringify(receipts, null, 2));
  const by = (k) => nodes.filter((n) => n.kind === k).length;
  const page = [
    `# ${module}: ${flawed ? 'shipped FLAWED' : 'shipped, no flaw found by its own tests'}`,
    ...(planted ? ['', 'PLANTED RUN: the code was replaced with a known flawed build before the tests ran. This is not a clean run and is not counted as one.'] : []),
    '',
    flawed ? 'This result is flawed. It is shipped anyway, with the flaws listed below.' : 'Every kept test is green on the shipped code. That says the tests do not catch a flaw. It does not say there is none.',
    '',
    '## What works',
    `- ${all.length - red.length} of ${all.length} test methods are green on the shipped code (${unique} are distinct by body; the rest repeat a check the engine asks each case to carry, for example the signature check).`,
    `- ${by('obligation') - openCount - askedCount} of ${by('obligation')} obligations are closed by a test; ${askedCount} are asked of the person because the spec does not say.`,
    '',
    '## What is flawed',
    ...(flaws.length ? flaws.map((f) => `- ${f.what} (spec line: ${f.spec_line})`) : ['- Nothing found.']),
    '',
    '## What healing tried',
    ...(heals.length ? [...heals.map((h) => `- ${h.id}: ${h.landed ? 'landed' : 'tried, did not land'}${h.note ? ': ' + h.note : ''}`), `- Healing ended: ${healEnd}.`] : ['- Healing did not run: nothing was red, or no model was given.']),
    '',
    '## Questions the spec left open',
    ...(questions.length ? [...new Map(questions.map((q) => { const t = q && q.args ? (q.args.find((a) => typeof a === 'string') ?? JSON.stringify(q.args)) : JSON.stringify(q); return [`${t}|${q && q.reason}`, `- ${JSON.stringify(t)}: ${q && q.reason ? q.reason : JSON.stringify(q)}`]; })).values()] : ['- None.']),
    '',
    '## Mutation study',
    ...(mut ? [`- ${mut.total} mutants of the built function by a fixed operator list, no model: ${mut.survived} survived, ${mut.killed} killed, ${mut.timed_out} timed out, ${mut.not_valid_code} not valid code (${mut.ms} ms). Canary lines were not mutated (${mut.instrumentation_mutants_not_run} skipped).`, ...mut.mutants.filter((m) => m.result !== 'killed').map((m) => `- ${m.result}: line ${m.line}, ${m.kind}, ${m.change}`), `- Replay of the kept tests on the same code bytes: ${mut.replay.same ? 'same result' : 'RESULTS DIFFER'}.`] : ['- Not run.']),
    '',
    '## Counts',
    `- Test files kept: ${kept.length}. Root-level copies the engine asks for: ${rootTests} files, not shipped.`,
    `- Nodes on the AST: ${nodes.length} (spec lines ${by('spec_line')}, obligations ${by('obligation')}, tests ${by('test')}, test files ${by('test_file')}, functions ${by('function')}, heals ${by('heal')}, ship 1).`,
    `- Canaries on AST nodes: laid ${nodes.length}, fired ${nodes.length - unfinished}, unfinished ${unfinished}.`,
    pc ? `- Canaries in product code: laid ${pc.laid}, fired ${pc.fired}, unfinished ${pc.never_fired}, red ${pc.red}, not run ${pc.not_run}, changed tests ${pc.changed_tests}.` : '- Canaries in product code: no central report was written.',
    `- Engine ended: ${engineDone ? 'yes' : 'no'}.`,
    '',
    'Raw receipts: receipts.json. AST: ast.jsonl.',
    '' ].join('\n');
  fs.writeFileSync(path.join(outDir, 'SHIP.md'), page);
  return { dir: outDir, planted, heals: heals.length, healEnd, flawed, nodes: nodes.length, unfinished, methods: all.length, unique, red: red.length, shipKey };
}

module.exports = { ship, runKept };
