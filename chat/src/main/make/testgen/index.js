'use strict';
// The test step of a run, done by the app. See ../patrons/index.js for how a position is answered.
//   1 read the spec            -> function, rules, worked examples (code)
//   2 obligation list          -> spec line x input kind x way it can break, hashkeyed (code)
//   3 calculators              -> two model-written reference functions, checked on the worked examples (model, validated)
//   4 close by raw firing, then grammar variants, then model blanks only for what is still open
//   5 write test files and witness files with the engine's exact keys
// Spec lines the calculators cannot settle are questions for the user, never guesses.
const fs = require('fs');
const path = require('path');
const { readSpec } = require('./spec');
const { buildObligations } = require('./obligations');
const { candidates, variants, closes, sentence, choose, sizeNeighbours } = require('./plan');
const canon = (v) => calc.canon(v);
const calc = require('./calculator');
const { fitCases } = require('./maker');

const now = () => Date.now();
const sha8 = (s) => require('crypto').createHash('sha256').update(s).digest('hex').slice(0, 8);

function box(dir, spec) {
  fs.mkdirSync(dir, { recursive: true });
  const f = path.join(dir, 'canarybox.jsonl'); const open = new Map(); let n = 0;
  const w = (o) => fs.appendFileSync(f, JSON.stringify(o) + '\n');
  return {
    lay(stage, item = '') { const key = sha8(`${spec}|${stage}|${item}|${now()}|${n++}`); const t = now(); open.set(key, { stage, item, t }); w({ t_ms: t, phase: 'laid', stage, item, key }); return key; },
    land(key, result = 'ok') { const o = open.get(key); if (!o) return; open.delete(key); w({ t_ms: now(), phase: 'end', stage: o.stage, item: o.item, key, result, ms: now() - o.t }); },
    unfinished: () => [...open.values()],
  };
}

function blanksRequest(spec, openObs, rules) {
  const lines = openObs.slice(0, 12).map((o) => `- ${o.key}: rule ${o.rule}${rules[o.rule] ? ' ("' + rules[o.rule].slice(0, 160) + '")' : ''}; ${o.param} should be: ${o.meaning}`);
  return { system: 'You propose test inputs. Reply with JSON only.',
    user: `For each open item, give one input for ${spec.fn.name}(${spec.fn.params.map((p) => p.name + ': ' + p.type).join(', ')}) that shows the item. Give the arguments only; the expected answers are computed elsewhere.\nReply {"inputs":[{"obligation":"<key>","args":[...one value per parameter in order...]}]}.\n\nOPEN ITEMS:\n${lines.join('\n')}\n\nSPEC:\n${spec.text}`, maxTokens: 2500 };
}

const brk = require('./breaks');
const search = require('./search');
const calstore = require('./calstore');

async function runTestgen(frame, ctx, files) {
  const t0 = now();
  const work = path.join(ctx.work, 'testgen'); fs.mkdirSync(work, { recursive: true });
  const spec0 = readSpec(ctx.specText);
  const cb = box(work, ctx.specText.slice(0, 40));
  const report = { engine: 'testgen-1', stages: [], questions: [], open: [], flaws: [], calls: 0 };
  const stage = async (name, fn) => { const k = cb.lay(name); const s = now(); try { return await fn(); } finally { cb.land(k); report.stages.push({ stage: name, ms: now() - s }); } };
  if (!spec0.ok) { report.fallback = 'spec not readable by code: ' + spec0.reason; return { report, fallback: true, cb }; }
  const spec = { ...spec0, text: ctx.specText };
  const module = (spec.module || ctx.moduleName).replace(/\.py$/, '');
  const ob = await stage('obligations', async () => buildObligations(spec));
  report.obligations = ob.list; report.obligationsHash = ob.hash;
  const rulesText = Object.fromEntries(spec.rules.map((r) => [r.id, r.text]));
  // calculators
  let cal;
  try { cal = await stage('calculators', () => calc.buildCalculators({ spec, ask: (req, parse, label) => ctx.askModel(req, parse, label), note: (n) => report.stages.push({ note: n }) })); } catch (e) { report.fallback = 'calculator step failed: ' + e.message; return { report, fallback: true, cb }; }
  if (!cal.A || !cal.B) { report.fallback = 'a reference function did not reproduce the spec examples after retries (' + (cal.A ? '' : 'A ') + (cal.B ? '' : 'B') + ')'; return { report, fallback: true, cb }; }
  // broken calculators, one per spec line and way of breaking it
  let breaks = [];
  const askBreak = (req, parse, label) => ctx.askModel(req, parse, label);
  const lineText = (id) => (spec.rules.find((r) => r.id === id) || {}).text || '';
  const FLOOR = 100; // separations per 100,000 inputs: general inputs for an ignore calculator, edge-aimed inputs for an edge calculator
  const measureN = ctx.measureN || 100000;
  const measure = async (list) => { const r = await search.runSearch({ spec, A: cal.A, B: cal.B, breaks: list, specText: ctx.specText, N: measureN, alive: ctx.alive, mode: 'measure', all: true }); return r.error ? null : r.calcs; };
  const floorMet = (b) => b.measure && (b.mode === 'edge' ? b.measure.edge : b.measure.general) >= FLOOR * measureN / 100000;
  try {
    // frozen calculators from earlier runs are reused for an unchanged spec line; only missing ones are written
    const need = [];
    for (const line of spec.rules.map((r) => r.id)) for (const mode of Object.keys(brk.MODES)) {
      const st = calstore.load(lineText(line), mode);
      if (st && st.src) breaks.push({ line, mode, src: st.src, status: 'used', frozen: true, reused: true, measure: st.measure });
      else need.push({ line, mode });
    }
    if (need.length) breaks = breaks.concat(await stage('breaks', () => brk.buildBreaks({ spec, ask: askBreak, only: need })));
    // each new calculator must separate from the references often enough; below the floor it is written again, up to twice
    let fresh = breaks.filter((b) => !b.frozen && b.src);
    for (let round = 0; round <= 2 && fresh.length; round++) {
      const m = await stage('breaks-measure', () => measure(fresh));
      if (!m) break;
      fresh.forEach((b, k) => { b.measure = { general: m[k].general, edge: m[k].edge, of: measureN }; });
      const low = fresh.filter((b) => !floorMet(b));
      if (round === 2 || !low.length) break;
      const again = await stage('breaks-rewrite', () => brk.buildBreaks({ spec, ask: askBreak, only: low.map((b) => ({ line: b.line, mode: b.mode, feedback: `it differed from the correct function on only ${b.mode === 'edge' ? b.measure.edge : b.measure.general} of ${measureN} ${b.mode === 'edge' ? 'inputs near the edge of a limit' : 'ordinary inputs'}; make the break show on more inputs where the line applies, and keep everything else exactly as the specification says` })) }));
      report.breakRewrites = (report.breakRewrites || 0) + low.length;
      for (const a of again) { const at = breaks.findIndex((b) => b.line === a.line && b.mode === a.mode); if (at >= 0 && a.src) breaks[at] = a; }
      fresh = breaks.filter((b) => !b.frozen && b.src && low.some((l) => l.line === b.line && l.mode === b.mode));
    }
  } catch (e) { report.flaws.push({ stage: 'breaks', reason: String(e.message).slice(0, 300) }); }
  report.breakCalls = breaks.filter((b) => !b.reused).length;
  // closure
  const open = new Set(ob.list.map((o) => o.key)); const picked = new Map(); const byKey = Object.fromEntries(ob.list.map((o) => [o.key, o]));
  const referee = async (item) => { if (report.calls >= 6) return null; report.calls++; try { return await ctx.askModel(calc.refereeRequest(spec, item), calc.refereeParse(spec), 'referee'); } catch { return null; } };
  const answerPool = async (pool) => calc.answerAll({ spec, calc: cal, inputs: pool.map((c) => c.args), referee });
  const record = (answers, pool) => answers.forEach((a, i) => { if (a.open) report.questions.push({ args: pool[i].args, reason: a.open }); });
  const pool1 = candidates(spec);
  const ans1 = await stage('raw', () => answerPool(pool1)); record(ans1, pool1);
  // limit neighbours: one below, equal to, one above the number of items
  const seenPool = [];
  const sizeIdx = spec.fn.params.map((p, i) => i).filter((i) => ob.list.some((o) => o.param === spec.fn.params[i].name && /_count$/.test(String(o.kind))));
  let poolA = pool1, ansA = ans1;
  if (sizeIdx.length) {
    const nb = sizeIdx.flatMap((i) => sizeNeighbours(spec, pool1, ans1, i));
    const ansNb = await stage('size', () => answerPool(nb)); record(ansNb, nb);
    poolA = pool1.concat(nb); ansA = ans1.concat(ansNb);
  }
  const vetPool = poolA.map((c) => c.args), vetAns = ansA;
  const ruleShown = new Map(); poolA.forEach((c, i) => { const a = ansA[i]; ruleShown.set(canon(c.args), new Set(a && a.answer ? [...closes(spec, ob.list, c, a.answer)].map((k) => byKey[k] && byKey[k].rule) : [])); });
  const applies = (line, args) => { const r = ruleShown.get(canon(args)); return !!r && r.has(line); };
  brk.vet(breaks, vetPool, vetAns, applies);
  // a calculator refused for being broken in other ways is written again once, told why; a calculator that cannot be vetted is not used
  const refused = breaks.filter((b) => /^discarded: broken in other ways/.test(b.status || ''));
  if (refused.length) {
    try {
      const again = await stage('breaks-retry', () => brk.buildBreaks({ spec, ask: (req, parse, label) => ctx.askModel(req, parse, label), only: refused.map((b) => ({ line: b.line, mode: b.mode, feedback: b.status.replace(/^discarded: /, '') })) }));
      brk.vet(again, vetPool, vetAns, applies);
      for (const a of again) { const at = breaks.findIndex((b) => b.line === a.line && b.mode === a.mode); if (at >= 0 && a.status === 'used') breaks[at] = a; }
      report.breakRetries = refused.length; report.breakCalls += refused.length;
    } catch (e) { report.flaws.push({ stage: 'breaks-retry', reason: String(e.message).slice(0, 300) }); }
  }
  const usable = brk.usableLines(breaks);
  const sepCache = new Map();
  const gate = (c, answer, got) => {
    if (!usable.size) return got;
    const k = canon([c.args, c.call ?? null]); if (!sepCache.has(k)) sepCache.set(k, brk.separates(breaks, c.args, answer));
    const sep = sepCache.get(k);
    return new Set([...got].filter((key) => { const o = byKey[key]; return !o || o.rule === 'example' || !usable.has(o.rule) || sep.has(o.rule); }));
  };
  seenPool.push([poolA, ansA]);
  choose(spec, ob.list, poolA, ansA, open, picked, gate);
  report.closedRaw = ob.list.length - open.size;
  if (open.size) {
    const pool2 = [...picked.values()].map((p) => p.cand).concat(pool1).flatMap((c) => variants(spec, c));
    const ans2 = await stage('grammar', () => answerPool(pool2));
    seenPool.push([pool2, ans2]); const before = open.size; choose(spec, ob.list, pool2, ans2, open, picked, gate); report.closedGrammar = before - open.size;
  }
  if (open.size && ctx.askModel) {
    for (let round = 0; round < 2 && open.size; round++) {
      const openObs = [...open].map((k) => byKey[k]).filter((o) => o.rule !== 'example');
      if (!openObs.length) break;
      let inputs = [];
      try {
        const got = await stage('blanks', () => ctx.askModel(blanksRequest(spec, openObs, rulesText), (text) => {
          let v; try { v = JSON.parse(String(text).trim().replace(/^```json\n?|```$/g, '')); } catch { return { ok: false, reason: 'the reply is not JSON' }; }
          if (!v || !Array.isArray(v.inputs)) return { ok: false, reason: 'reply must be {"inputs":[...]}' };
          const why = [], good = [];
          for (const x of v.inputs.slice(0, 12)) {
            if (!x || !byKey[x.obligation] || !open.has(x.obligation)) { why.push(`unknown or already closed obligation ${x && x.obligation}`); continue; }
            if (!Array.isArray(x.args) || x.args.length !== spec.fn.params.length) { why.push(`${x.obligation}: args must have ${spec.fn.params.length} values`); continue; }
            const c = { args: x.args, source: 'model-blank', want: x.obligation };
            const r = calc.runSolve(cal.A, c.args), r2 = calc.runSolve(cal.B, c.args);
            if (calc.canon(r) !== calc.canon(r2) || !('ok' in r || 'raises' in r)) { why.push(`${x.obligation}: the reference functions do not agree on this input`); continue; }
            if (!closes(spec, ob.list, c, r).has(x.obligation)) { why.push(`${x.obligation}: this input does not show: ${byKey[x.obligation].meaning}`); continue; }
            if (!gate(c, r, new Set([x.obligation])).has(x.obligation)) { why.push(`${x.obligation}: every broken version of rule ${byKey[x.obligation].rule} gives the same answer on this input, so it would not go red; choose an input where the broken rule changes the answer`); continue; }
            good.push(c);
          }
          report.blankRefusals = (report.blankRefusals || []).concat(why.slice(0, 12)); return { ok: true, value: good };
        }, 'blanks'));
        inputs = got;
      } catch (e) { report.flaws.push({ stage: 'blanks', reason: String(e.message).slice(0, 300) }); break; }
      const ans = await answerPool(inputs); seenPool.push([inputs, ans]); choose(spec, ob.list, inputs, ans, open, picked, gate);
      report.closedBlanks = (report.closedBlanks || 0) + inputs.length;
    }
  }
  // An obligation about a character the spec never names is asked of the person, not counted as an unclosed gap.
  const askedKinds = new Set(['curly_quote']);
  // The code search: a cell that no input has separated yet is open, and Haiku not finding an input never closes it. Code searches.
  const searchCells = [...open].map((k) => byKey[k]).filter((o) => o.rule !== 'example' && usable.has(o.rule) && !askedKinds.has(String(o.kind).split('#')[0]));
  report.search = { cells: searchCells.length };
  if (searchCells.length) {
    const res = await stage('search', () => search.runSearch({ spec, cells: searchCells.map((o) => ({ key: o.key, rule: o.rule, param: o.param, kind: o.kind })), A: cal.A, B: cal.B, breaks, specText: ctx.specText, N: ctx.searchN || 1000000, alive: ctx.alive }));
    if (res.error) { report.flaws.push({ stage: 'search', reason: res.error }); report.search.error = res.error; }
    else {
      Object.assign(report.search, { examined: res.examined, skippedNoAgreement: res.skipped, tried: res.tried, stoppedEarly: res.stoppedEarly, lines: res.lines.map((l) => ({ line: l.line, mode: l.mode, separated: l.separated })) });
      const found = res.closed.map((c) => ({ args: c.args, source: 'search', meta: c.meta || undefined }));
      if (found.length) { const ans = await answerPool(found); seenPool.push([found, ans]); choose(spec, ob.list, found, ans, open, picked, gate); }
      report.search.closedBySearch = res.closed.filter((c) => !open.has(c.key)).length;
      report.lineQuestions = [];
      for (const l of res.lines) if (!l.separated) {
        const other = res.lines.some((o) => o.line === l.line && o.mode !== l.mode && o.separated);
        if (other) report.lineQuestions.push({ line: l.line, mode: l.mode, reason: `the calculator for rule ${l.line} (${l.mode}) answered like the reference functions on all ${res.examined} inputs although another calculator of the same rule separates; the rule may be implied by other rules; a question for the owner, left out of the closed count` });
        else report.flaws.push({ stage: 'search', reason: `no broken calculator of rule ${l.line} separated from the reference functions in ${res.examined} inputs: a bad calculator, or a rule no input can show` });
      }
      // accepted calculators are frozen for later runs
      for (const b of breaks) { if (b.frozen || !b.src || b.status !== 'used') continue; const l = res.lines.find((x) => x.line === b.line && x.mode === b.mode); if (l && l.separated && floorMet(b)) calstore.save(lineText(b.line), b.mode, { src: b.src, measure: b.measure, searchSeparated: l.separated, of: res.examined }); }
    }
  }
  for (const r of spec.rules) if (!usable.has(r.id)) report.flaws.push({ stage: 'breaks', reason: `no usable broken calculator for rule ${r.id}: its obligations were closed by input shape alone` });
  report.asked = [...open].filter((k) => askedKinds.has(String(byKey[k].kind).split('#')[0])).map((k) => ({ key: k, ...byKey[k], reason: 'the spec does not say how this character counts; asked of the person' }));
  const askedKeys = new Set(report.asked.map((a) => a.key));
  // an obligation shown by some input but never separated from a broken calculator is "cannot be told apart", not closed
  const shownSet = new Set(); for (const [pl, an] of seenPool) pl.forEach((c, i) => { if (an[i] && an[i].answer) for (const k of closes(spec, ob.list, c, an[i].answer)) shownSet.add(k); });
  const shown = (k) => shownSet.has(k);
  const rest = [...open].filter((k) => !askedKeys.has(k));
  report.undiscriminated = rest.filter((k) => usable.has(byKey[k].rule) && shown(k)).map((k) => ({ key: k, ...byKey[k], reason: `not separated in ${(report.search && report.search.examined) || 0} inputs searched by code: no input made a broken version of rule ${byKey[k].rule} answer differently (${breaks.filter((b) => b.line === byKey[k].rule && b.status === 'used').map((b) => b.mode).join(', ')})` }));
  const undKeys = new Set(report.undiscriminated.map((u) => u.key));
  report.open = rest.filter((k) => !undKeys.has(k)).map((k) => ({ key: k, ...byKey[k], reason: 'no input shown to close it that the reference functions agree on' }));
  report.breaks = breaks.map((b) => ({ line: b.line, mode: b.mode, status: b.status, agree: b.agree, differ: b.differ, of: b.of, off_line: b.offLine, off_agree: b.offAgree, src_sha: b.src ? sha8(b.src) : null, reused: !!b.reused, measured: b.measure || null }));
  // tests
  const tests = [...picked.values()].map((p, i) => ({ id: 't' + String(i).padStart(3, '0') + '_' + sha8(calc.canon(p.cand.args)), args: p.cand.args, call: p.cand.call, answer: p.answer, closed: [...p.closed], source: p.cand.source, sentence: sentence(spec, ob.list, p.cand, p.answer.answer, new Set(p.closed)), basis: p.answer.basis, checks: p.answer.checks }));
  report.tests = tests.map((t) => ({ id: t.id, sentence: t.sentence, source: t.source, basis: t.basis, closed: t.closed, answer: t.answer.answer }));
  report.counts = { obligations: ob.list.length, closed: ob.list.length - open.size, open: report.open.length, undiscriminated: report.undiscriminated.length, not_separated: report.undiscriminated.length, vacuous_proven: 0, closed_by_search: (report.search && report.search.closedBySearch) || 0, asked: report.asked.length, tests: tests.length, questions: report.questions.length };
  ob.byKey = byKey;
  return { report, tests, spec, module, cb, work, ob, rulesText };
}

// Which engine cases get which tests: every case gets at least one test.
function assignCases(cases, tests, rules) {
  const per = new Map(cases.map((c) => [c.id, []])); const ruleOf = (t) => new Set(t.closed.map((k) => k)); void ruleOf;
  const caseRules = (c) => new Set((String(c.spec || '') + ' ' + String(c.title || '')).match(/\b[A-Z]\d+\b/g) || []);
  const testRules = (t, ob) => new Set(t.closed.map((k) => ob.byKey[k] && ob.byKey[k].rule).filter(Boolean));
  const load = (c) => per.get(c.id).length;
  for (const t of tests) {
    const tr = testRules(t, rules); const fit = cases.filter((c) => [...caseRules(c)].some((r) => tr.has(r)));
    const pool = fit.length ? fit : cases; const c = pool.slice().sort((a, b) => load(a) - load(b))[0]; if (c) per.get(c.id).push(t);
  }
  for (const c of cases) if (!per.get(c.id).length && tests.length) { const tr = caseRules(c); const t = tests.slice().sort((a, b) => [...testRules(b, rules)].filter((r) => tr.has(r)).length - [...testRules(a, rules)].filter((r) => tr.has(r)).length)[0]; per.get(c.id).push(t); }
  return per;
}

function toCases(tests) {
  return tests.map((t) => ('ok' in t.answer.answer ? { args: t.args, expected: t.answer.answer.ok, ...(t.call != null ? { call: t.call } : {}) } : { args: t.args, exception: t.answer.answer.raises, ...(t.call != null ? { call: t.call } : {}) }));
}

function casesOf(frame, ctx) {
  const ids = frame.archimedes && frame.archimedes.cases && typeof frame.archimedes.cases === 'object' && !Array.isArray(frame.archimedes.cases) ? frame.archimedes.cases : null;
  if (ids) return Object.keys(ids).sort().map((id) => ({ id, title: Array.isArray(ids[id]) ? ids[id][3] : '', spec: Array.isArray(ids[id]) ? ids[id][2] : '' }));
  if (frame.born && Array.isArray(frame.born.cases)) return frame.born.cases.map((t) => ({ id: t, title: t, spec: t }));
  const leaves = (t) => (t && Array.isArray(t.children) ? t.children.flatMap(leaves) : t && t.title && !t.cut ? [{ id: t.title, title: t.title, spec: t.spec || '' }] : []);
  return leaves(ctx.cases[frame.scope]).slice(0, 40);
}

module.exports = { runTestgen, assignCases, toCases, casesOf, blanksRequest, box };
