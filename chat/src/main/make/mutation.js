// The mutation study. Code only, no model, nothing random: a fixed list of small changes is applied one at a time, in
// source order, to the built function, and the kept tests are run on each changed copy. A mutant is killed when a test
// goes red, survived when every test stays green, and timed out when the tests do not finish in time. A timeout is its
// own category and is never counted as a kill. Survivors are listed first and are never dropped or explained away here:
// a survivor may be an equivalent change, and the judge or the page may say so, but the count stays.
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { spawn } = require('child_process');

const sha = (s) => crypto.createHash('sha256').update(s).digest('hex');

// Which characters of a Python source are code, not strings or comments.
function codeMask(src) {
  const mask = new Array(src.length).fill(true);
  let i = 0;
  while (i < src.length) {
    const c = src[i];
    if (c === '#') { while (i < src.length && src[i] !== '\n') mask[i++] = false; continue; }
    const m = /^([rRbBuUfF]{0,2})('''|"""|'|")/.exec(src.slice(i, i + 6));
    if (m && (i === 0 || !/\w/.test(src[i - 1]) || m[1] === '')) {
      const q = m[2], start = i;
      i += m[1].length + q.length;
      while (i < src.length) {
        if (src[i] === '\\') { i += 2; continue; }
        if (src.startsWith(q, i)) { i += q.length; break; }
        if (q.length === 1 && src[i] === '\n') break;
        i++;
      }
      for (let k = start; k < Math.min(i, src.length); k++) mask[k] = false;
      continue;
    }
    i++;
  }
  return mask;
}

const SWAPS = [
  ['comparison', '==', '!='], ['comparison', '!=', '=='], ['boundary', '<=', '<'], ['boundary', '>=', '>'],
  ['boundary', '<', '<='], ['boundary', '>', '>='], ['comparison', '<', '>'], ['comparison', '>', '<'],
];

// -> [{ id, kind, line, before, after, source }] in source order; the same bytes give the same list.
function mutants(src) {
  const mask = codeMask(src);
  const out = [];
  const add = (kind, start, len, repl) => {
    const source = src.slice(0, start) + repl + src.slice(start + len);
    const line = src.slice(0, start).split('\n').length;
    out.push({ id: sha(`${kind}|${start}|${repl}`).slice(0, 10), kind, line, before: src.slice(start, start + len), after: repl, source });
  };
  const free = (a, n) => { for (let k = a; k < a + n; k++) if (!mask[k]) return false; return true; };
  for (let i = 0; i < src.length; i++) {
    if (!mask[i]) continue;
    const two = src.slice(i, i + 2), one = src[i];
    let done = false;
    for (const [kind, from, to] of SWAPS) {
      if (src.startsWith(from, i) && free(i, from.length)) {
        // do not split a longer operator: <<, >>, ->, <=, >=, ==, !=, //
        const before = src[i - 1], after = src[i + from.length];
        if (from.length === 1 && (after === '=' || after === from || before === from || before === '-' || before === '=' || before === '!')) continue;
        if (from.length === 2 && src[i - 1] === from[0] && '<>='.includes(from[0])) continue;
        if (from === '==' && (before === '=' || before === '!' || before === '<' || before === '>' || after === '=')) continue;
        add(kind, i, from.length, to); done = true; break;
      }
    }
    if (done) { i += (SWAPS.find(([, f]) => src.startsWith(f, i)) || ['', '', ' '])[1].length - 1; continue; }
    if (one === '+' && two !== '+=' && /[\w)\]]\s*$/.test(src.slice(Math.max(0, i - 20), i))) add('arithmetic', i, 1, '-');
    else if (one === '-' && two !== '-=' && src[i + 1] !== '>' && /[\w)\]]\s*$/.test(src.slice(Math.max(0, i - 20), i))) add('arithmetic', i, 1, '+');
    else if (one === '*' && src[i - 1] !== '*' && src[i + 1] !== '*' && /[\w)\]]\s*$/.test(src.slice(Math.max(0, i - 20), i))) add('arithmetic', i, 1, '+');
    for (const [kind, from, to] of [['boolean', ' and ', ' or '], ['boolean', ' or ', ' and '], ['boolean', 'True', 'False'], ['boolean', 'False', 'True']]) {
      if (src.startsWith(from, i) && free(i, from.length) && (from[0] === ' ' || !/\w/.test(src[i - 1] || ' ')) && (from[0] === ' ' || !/\w/.test(src[i + from.length] || ' '))) add(kind, i, from.length, to);
    }
    if (src.startsWith('not ', i) && free(i, 4) && !/\w/.test(src[i - 1] || ' ')) add('boolean', i, 4, '');
    const num = /^\d+/.exec(src.slice(i));
    if (num && !/[\w.]/.test(src[i - 1] || ' ') && src[i + num[0].length] !== '.' && !/[\w]/.test(src[i + num[0].length] || ' ') && free(i, num[0].length)) {
      add('constant', i, num[0].length, String(Number(num[0]) + 1));
      i += num[0].length - 1;
    }
  }
  // dropped statement: a one-line simple statement becomes `pass`
  const lines = src.split('\n');
  let pos = 0, depth = 0;
  for (let n = 0; n < lines.length; n++) {
    const L = lines[n];
    const startDepth = depth;
    for (let k = 0; k < L.length; k++) if (mask[pos + k]) { if ('([{'.includes(L[k])) depth++; else if (')]}'.includes(L[k])) depth--; }
    const body = L.trim();
    if (startDepth === 0 && depth === 0 && body && !/[:\\]$/.test(body) && !/^(def|class|if|elif|else|for|while|try|except|finally|with|import|from|@|#|pass|raise|\)|\]|\})/.test(body) && mask[pos + L.indexOf(body)] && !/^["']/.test(body)) {
      const ind = L.length - L.trimStart().length;
      add('dropped statement', pos + ind, body.length, 'pass');
    }
    pos += L.length + 1;
  }
  return out.sort((a, b) => a.line - b.line || a.id.localeCompare(b.id)).filter((m, i, a) => a.findIndex((x) => x.id === m.id) === i);
}

function runTests(dir, ms) {
  return new Promise((resolve) => {
    const p = spawn('python3', ['-m', 'unittest', 'discover', '-s', '.', '-p', 'test_*.py', '-v'], { cwd: dir });
    let out = '';
    const t = setTimeout(() => { p.kill('SIGKILL'); resolve({ timeout: true, out }); }, ms);
    p.stdout.on('data', (d) => { out += d; }); p.stderr.on('data', (d) => { out += d; });
    p.on('close', (code) => { clearTimeout(t); resolve({ timeout: false, code, out }); });
    p.on('error', () => { clearTimeout(t); resolve({ timeout: false, code: -1, out: 'could not start python3' }); });
  });
}
const redRows = (out) => [...out.matchAll(/^(test\w*) \(([^)]*)\) .*? \.\.\. (FAIL|ERROR)/gm)].map((m) => m[2]);
const normal = (out) => out.replace(/Ran \d+ tests? in [\d.]+s/, 'Ran').replace(/\(.*?\) \.\.\./g, (x) => x);

async function study({ codeFile, testsDir, module, limitMs = 30000, parallel = 4 }) {
  const t0 = Date.now();
  const src = fs.readFileSync(codeFile, 'utf8');
  const all0 = mutants(src);
  const lines = src.split('\n');
  // The canary lines the build step lays are instrumentation, not product logic. They are not mutated; the count is recorded.
  const list = all0.filter((m) => !/#~f:/.test(lines[m.line - 1] || ''));
  const excluded = all0.length - list.length;
  const files = fs.readdirSync(testsDir).filter((x) => /\.py$/.test(x));
  const work = (code) => {
    const d = fs.mkdtempSync(path.join(os.tmpdir(), 'mut-'));
    for (const f of files) fs.copyFileSync(path.join(testsDir, f), path.join(d, f));
    fs.writeFileSync(path.join(d, module + '.py'), code);
    return d;
  };
  const base = work(src); const baseRun = await runTests(base, limitMs); fs.rmSync(base, { recursive: true, force: true });
  // The replay: the same kept tests on the same code bytes, run a second time, must give the same result lines.
  const base2 = work(src); const baseRun2 = await runTests(base2, limitMs); fs.rmSync(base2, { recursive: true, force: true });
  const replay = { first: sha(normal(baseRun.out)), second: sha(normal(baseRun2.out)), same: sha(normal(baseRun.out)) === sha(normal(baseRun2.out)) };
  const killsByFile = {};
  const rows = new Array(list.length);
  let next = 0;
  await Promise.all(Array.from({ length: parallel }, async () => {
    while (next < list.length) {
      const i = next++; const m = list[i];
      const d = work(m.source); const r = await runTests(d, limitMs); fs.rmSync(d, { recursive: true, force: true });
      const red = redRows(r.out);
      for (const name of new Set(red)) { const f = name.split('.')[0]; killsByFile[f] = (killsByFile[f] || 0) + 1; }
      const syntax = !r.timeout && /SyntaxError|IndentationError/.test(r.out) && !red.length;
      rows[i] = { id: m.id, kind: m.kind, line: m.line, change: `${JSON.stringify(m.before)} -> ${JSON.stringify(m.after)}`, result: r.timeout ? 'timed out' : syntax ? 'not valid code' : (red.length || r.code !== 0) ? 'killed' : 'survived', red_rows: red.slice(0, 5), red_count: red.length };
    }
  }));
  const order = { survived: 0, 'timed out': 1, 'not valid code': 2, killed: 3 };
  rows.sort((a, b) => order[a.result] - order[b.result] || a.line - b.line);
  const count = (k) => rows.filter((r) => r.result === k).length;
  return { name: 'mutation study', code_sha256: sha(src), tests_sha256: sha(files.sort().map((f) => sha(fs.readFileSync(path.join(testsDir, f)))).join('')), base_green: !baseRun.timeout && baseRun.code === 0, replay, instrumentation_mutants_not_run: excluded, kills_by_test_file: killsByFile,
    total: rows.length, survived: count('survived'), killed: count('killed'), timed_out: count('timed out'), not_valid_code: count('not valid code'), ms: Date.now() - t0, mutants: rows };
}

module.exports = { mutants, study, codeMask };
