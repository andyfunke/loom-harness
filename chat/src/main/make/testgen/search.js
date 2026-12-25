'use strict';
// The code search for separating inputs. A cell is an obligation whose shape some input shows but for which no input made
// a broken calculator of its spec line answer differently from the two agreeing reference functions. Haiku failing to find
// such an input never closes the cell. Code generates inputs (targeted at each cell's shape, and general), runs the two
// reference functions and every broken calculator of the cell's line on each, and reports:
//   closed           an input shows the cell and separates a broken calculator from the references: it becomes a test
//   not separated    no input among N did; the cell is accepted only with that count and is never added to the closed count
// It runs in a child process: a calculator that loops forever costs the search, never the run, and the parent keeps the
// position alive while it works.
const { fork } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

// ---- parent -------------------------------------------------------------------------------------------------------
function runSearch({ spec, cells = [], A, B, breaks, specText, N = 1000000, alive, wallMs = 15 * 60 * 1000, mode = 'search', all = false }) {
  return new Promise((resolve) => {
    const job = { spec: { fn: spec.fn, rules: spec.rules, examples: spec.examples, text: spec.text }, cells, A, B, mode, breaks: breaks.filter((b) => b.src && (all || b.status === 'used')).map((b) => ({ line: b.line, mode: b.mode, src: b.src })), specText, N };
    const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'search-')), 'job.json'); fs.writeFileSync(file, JSON.stringify(job));
    const child = fork(__filename, [file], { stdio: ['ignore', 'ignore', 'ignore', 'ipc'] });
    let done = false; let last = null;
    const finish = (r) => { if (done) return; done = true; clearInterval(tick); clearTimeout(wall); try { child.kill(); } catch { /* gone */ } resolve(r); };
    const tick = setInterval(() => { if (alive) { try { alive(); } catch { /* the position may already be over */ } } }, 4000);
    const wall = setTimeout(() => finish({ error: 'search did not finish in ' + Math.round(wallMs / 1000) + ' s', partial: last }), wallMs);
    child.on('message', (m) => { if (m.progress) last = m.progress; else if (m.result) finish(m.result); });
    child.on('exit', (c) => finish({ error: 'search process ended with code ' + c, partial: last }));
  });
}

// ---- worker -------------------------------------------------------------------------------------------------------
function worker(file) {
  const job = JSON.parse(fs.readFileSync(file, 'utf8'));
  const { fastRunner, canon, unsettled } = require('./calculator');
  const { KINDS, wrongTypeValues } = require('./catalogue');
  const { closes, valuesFor, elementsFrom, itemCount } = require('./plan');
  const spec = job.spec; const params = spec.fn.params;
  const refA = fastRunner(job.A), refB = fastRunner(job.B);
  const runs = job.breaks.map((b) => ({ ...b, run: fastRunner(b.src), sep: 0, first: null }));
  let rs = 20261225; const rnd = () => { rs = (Math.imul(rs, 1664525) + 1013904223) >>> 0; return rs / 4294967296; };
  const pick = (a) => a[Math.floor(rnd() * a.length)];
  const cells = job.cells.map((c) => ({ ...c, closedBy: null }));
  const lineHasOpen = (line) => cells.some((c) => !c.closedBy && c.rule === line);
  // pools
  const strPool = []; for (const k of KINDS.str || []) for (const v of k.values) if (typeof v === 'string' && !v.startsWith('$') && v.length < 200) strPool.push(v);
  const alphabet = [...new Set([...strPool.join('')].concat([...'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789   '.repeat(1)]))];
  const seps = [' ', '', ',', '\n', '\t', ' ', ' '];
  const wrong = (t) => wrongTypeValues(t);
  const witness = (i, kindId) => { const base = kindId.split(/[#+]/)[0]; const k = (KINDS[params[i].type] || []).find((x) => x.id === base); if (!k) return []; return valuesFor(spec, params[i], i, k).map((v) => v.value); };
  const elems = params.map((p, i) => (p.type === 'list' ? elementsFrom(spec, i) : []));
  // string values taken from the worked examples, with the variants a rule may care about (case, padding, empty)
  const leaves = []; const walkL = (v) => { if (typeof v === 'string') leaves.push(v); else if (Array.isArray(v)) v.forEach(walkL); else if (v && typeof v === 'object') Object.values(v).forEach(walkL); };
  walkL(spec.examples.map((e) => e.args));
  const leafPool = [...new Set(leaves.flatMap((x) => [x, x.toUpperCase(), ' ' + x + ' ', x.slice(0, 1).toUpperCase() + x.slice(1)]).concat(['', ' ', 'a@x.test', 'B@X.TEST', ' c@x.test']))].filter((x) => x.length < 80);
  const mutate = (v) => {
    if (typeof v === 'string') return rnd() < 0.35 && leafPool.length ? pick(leafPool) : v;
    if (typeof v === 'boolean') return rnd() < 0.2 ? !v : v;
    if (typeof v === 'number' && Number.isInteger(v)) return rnd() < 0.1 ? v + (rnd() < 0.5 ? 1 : -1) : v;
    if (Array.isArray(v)) return v.map(mutate);
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, mutate(x)]));
    return v;
  };
  const genParam = (i) => {
    const p = params[i]; const r = rnd();
    if (p.type === 'str') {
      if (r < 0.04) return pick(wrong('str'));
      if (r < 0.09) { const K = 5 + Math.floor(rnd() * 300); const w = []; for (let k = 0; k < K; k++) { let t = ''; const L = 1 + Math.floor(rnd() * 4); for (let j = 0; j < L; j++) t += 'abcdefghijklmnopqrstuvwxyz'[Math.floor(rnd() * 26)]; w.push(t); } return w.join(' '); }
      if (r < 0.2 && leafPool.length) return pick(leafPool);
      if (r < 0.34) return pick(strPool);
      if (r < 0.64) { const n = 1 + Math.floor(rnd() * 4); let s = pick(strPool); for (let k = 1; k < n; k++) s += pick(seps) + pick(strPool); return s; }
      const L = Math.floor(rnd() * 12); let s = ''; for (let k = 0; k < L; k++) s += pick(alphabet); return s;
    }
    if (p.type === 'int') {
      if (r < 0.06) return pick(wrong('int'));
      if (r < 0.46) return Math.floor(rnd() * 16) - 3;
      if (r < 0.66) return pick([0, 1, 2, 3, 10, 11, 100, 1000, 1000000]);
      return Math.floor(rnd() * 2000);
    }
    if (p.type === 'list') {
      if (r < 0.05) return pick(wrong('list'));
      const el = elems[i]; if (!el.length) return [];
      const n = Math.floor(rnd() * 6); const out = []; for (let k = 0; k < n; k++) out.push(out.length && rnd() < 0.2 ? mutate(JSON.parse(JSON.stringify(pick(out)))) : mutate(JSON.parse(JSON.stringify(pick(el))))); return out;
    }
    return null;
  };
  if (job.mode === 'measure') {
    // how often does each broken calculator separate from the references? on general inputs, and on inputs aimed at the edge
    // of a limit (a limit one below, equal to and one above the item count, and the small limits)
    const gsep = runs.map(() => 0), esep = runs.map(() => 0); let gN = 0, eN = 0;
    const intIdx = params.findIndex((p) => p.type === 'int');
    for (let t = 0; t < job.N * 4 && (gN < job.N || eN < job.N); t++) {
      const args = params.map((_, i) => genParam(i)); const edge = gN >= job.N || (eN < job.N && rnd() < 0.5);
      if (edge && intIdx >= 0) {
        const big = args.slice(); big[intIdx] = 1000000; const u = refA(big);
        if ('ok' in u) { const c = itemCount(u); args[intIdx] = pick([c - 1, c, c + 1, c, 0, 1, 2]); if (args[intIdx] < 0) args[intIdx] = 0; }
      }
      const a = refA(args), b = refB(args);
      if (!(('ok' in a) || ('raises' in a)) || canon(a) !== canon(b) || unsettled(job.specText, args).length) continue;
      if (edge) eN++; else gN++;
      runs.forEach((r, k) => { const x = r.run(args); if (x.open !== undefined || ((('ok' in x) || ('raises' in x)) && canon(x) !== canon(a))) { if (edge) esep[k]++; else gsep[k]++; } });
    }
    process.send({ result: { general: gN, edge: eN, calcs: runs.map((r, k) => ({ line: r.line, mode: r.mode, general: gsep[k], edge: esep[k] })) } });
    process.exit(0);
  }
  const sizeCells = cells.filter((c) => /_count$/.test(String(c.kind)));
  const sizeIdx = sizeCells.length ? params.findIndex((p) => p.name === sizeCells[0].param) : -1;
  const hash = (t) => { let h1 = 0x811c9dc5, h2 = 0x1b873593; for (let i = 0; i < t.length; i++) { const c = t.charCodeAt(i); h1 = Math.imul(h1 ^ c, 16777619) >>> 0; h2 = Math.imul(h2 + c, 2246822519) >>> 0; h2 ^= h2 >>> 13; } return (h1 >>> 0) * 2097152 + (h2 >>> 11); };
  const seen = new Set(); let examined = 0, skipped = 0, tried = 0, rr = 0;
  const N = job.N; const maxTries = N * 6;
  let allDone = false;
  for (; tried < maxTries && examined < N; tried++) {
    const args = params.map((_, i) => genParam(i));
    // targeted: put a witness of one open cell's shape into its parameter
    if (rnd() < 0.5) {
      const open = cells.filter((c) => !c.closedBy); if (open.length) {
        const c = open[rr++ % open.length]; const i = params.findIndex((p) => p.name === c.param);
        if (i >= 0) { const w = witness(i, String(c.kind)); if (w.length) args[i] = JSON.parse(JSON.stringify(pick(w))); }
      }
    }
    const key = hash(canon(args)); if (seen.has(key)) continue; seen.add(key);
    const a = refA(args), b = refB(args);
    if (!(('ok' in a) || ('raises' in a)) || canon(a) !== canon(b)) { skipped++; continue; }
    if (unsettled(job.specText, args).length) { skipped++; continue; }
    examined++;
    const open = cells.filter((c) => !c.closedBy);
    let meta;
    if (sizeIdx >= 0 && Number.isInteger(args[sizeIdx])) { const big = args.slice(); big[sizeIdx] = 1000000; const u = refA(big); if ('ok' in u) { const d = args[sizeIdx] - itemCount(u); if (d >= -1 && d <= 1) meta = { delta: d }; } }
    const lineSep = new Set();
    for (const r of runs) {
      if (r.sep && !lineHasOpen(r.line)) continue;
      const t = r.run(args); const sep = t.open !== undefined || ((('ok' in t) || ('raises' in t)) && canon(t) !== canon(a));
      if (sep) { r.sep++; if (!r.first) r.first = { args, answer: a }; lineSep.add(r.line); }
    }
    if (open.length) {
      const got = closes(spec, open, { args, source: 'search', meta }, a);
      for (const k of got) { const c = open.find((x) => x.key === k); if (c && lineSep.has(c.rule)) c.closedBy = { args, answer: a, meta: meta || null }; }
    }
    if (!cells.some((c) => !c.closedBy) && runs.every((r) => r.sep)) { allDone = true; break; }
    if (examined % 20000 === 0) process.send({ progress: { examined, tried, closed: cells.filter((c) => c.closedBy).length } });
  }
  process.send({ result: { examined, skipped, tried, N, stoppedEarly: allDone, exhausted: !allDone && examined < N,
    lines: runs.map((r) => ({ line: r.line, mode: r.mode, separated: r.sep, first: r.first })),
    closed: cells.filter((c) => c.closedBy).map((c) => ({ key: c.key, ...c.closedBy })), notSeparated: cells.filter((c) => !c.closedBy).map((c) => c.key) } });
  process.exit(0);
}
if (require.main === module) worker(process.argv[2]);

module.exports = { runSearch };
