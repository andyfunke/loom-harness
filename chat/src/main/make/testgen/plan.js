'use strict';
// Closing obligations. Candidate inputs are made by code from the catalogue (raw), then as grammar variants of them
// (only when something is still open), then asked of the model as blanks (only for what is still open).
// A test is written only if it closes an obligation that is still open. The choice is a fixed greedy order.
const { KINDS, OUT, wrongTypeValues } = require('./catalogue');
const isFloatMarker = (v) => v && typeof v === 'object' && !Array.isArray(v) && '$float' in v;
const { canon } = require('./calculator');

const clone = (v) => JSON.parse(JSON.stringify(v));
const typeOk = (type, v) => ({ str: typeof v === 'string', int: Number.isInteger(v) && typeof v === 'number', list: Array.isArray(v) }[type] ?? true);
const typeName = (v) => (v === null ? 'null' : Array.isArray(v) ? 'list' : typeof v === 'number' ? (Number.isInteger(v) ? 'int' : 'float') : typeof v);

function elementsFrom(spec, idx) {
  const items = [];
  for (const e of spec.examples) { const v = e.args[idx]; if (Array.isArray(v)) for (const x of v) if (!items.some((y) => canon(y) === canon(x))) items.push(x); }
  return items;
}

function valuesFor(spec, p, idx, k) {
  const out = [];
  for (const v of k.values) {
    if (v === '$default') { if ('default' in p) out.push({ value: p.default }); } else if (v === '$omit') { if ('default' in p) out.push({ value: p.default, omitted: true }); } else if (v === '$one') { const el = elementsFrom(spec, idx); if (el.length) out.push({ value: [clone(el[0])] }); } else if (v === '$several') { const el = elementsFrom(spec, idx); if (el.length >= 2) out.push({ value: clone(el.slice(0, 3)) }); } else if (v === '$twice') { const el = elementsFrom(spec, idx); if (el.length) out.push({ value: [clone(el[0]), clone(el[0])] }); } else if (v === '$reversed') { const el = elementsFrom(spec, idx); if (el.length >= 2) out.push({ value: clone(el.slice(0, 3)).reverse() }); } else if (typeof v === 'string' && v.startsWith('$')) { /* filled by another step */ } else out.push({ value: clone(v) });
  }
  return out;
}

// Typical value of each parameter, used where a candidate is about another parameter.
function baseline(spec) {
  return spec.fn.params.map((p, i) => {
    if (p.type === 'str') return 'beta alpha gamma';
    if (p.type === 'int') return 'default' in p ? p.default : 3;
    if (p.type === 'list') { const el = elementsFrom(spec, i); return el.length ? clone(el.slice(0, 2)) : []; }
    return null;
  });
}

function candidates(spec) {
  const base = baseline(spec); const out = []; const seen = new Set();
  const push = (args, source, call) => { const k = canon([args, call ?? null]); if (seen.has(k)) return; seen.add(k); out.push({ args, call, source }); };
  spec.examples.forEach((e) => push(clone(e.args), 'example'));
  const per = spec.fn.params.map((p, i) => [{ value: base[i] }, ...(KINDS[p.type] || []).flatMap((k) => valuesFor(spec, p, i, k).map((v) => ({ ...v })))]);
  spec.fn.params.forEach((p, i) => {
    for (const v of per[i]) { const a = clone(base); a[i] = clone(v.value); push(a, 'witness', v.omitted ? spec.fn.params.length - 1 : undefined); }
    for (const w of wrongTypeValues(p.type)) { const a = clone(base); a[i] = clone(w); push(a, 'wrong-type'); }
  });
  // combinations: two parameters at once, and two text kinds joined
  for (let i = 0; i < spec.fn.params.length; i++) for (let j = i + 1; j < spec.fn.params.length; j++) for (const a of per[i]) for (const b of per[j]) {
    const args = clone(base); args[i] = clone(a.value); args[j] = clone(b.value); push(args, 'combination', a.omitted || b.omitted ? spec.fn.params.length - 1 : undefined);
  }
  spec.fn.params.forEach((p, i) => { if (p.type !== 'str') return; for (let a = 0; a < per[i].length; a++) for (let b = a + 1; b < per[i].length; b++) {
    const x = per[i][a].value, y = per[i][b].value; if (typeof x !== 'string' || typeof y !== 'string' || !x || !y) continue;
    const args = clone(base); args[i] = x + ' ' + y; push(args, 'combination');
  } });
  return out;
}

// Grammar variants of a chosen input: reorder the words, change case, add trailing punctuation, step a number by one.
function variants(spec, cand) {
  const out = [];
  spec.fn.params.forEach((p, i) => {
    const v = cand.args[i];
    if (p.type === 'str' && typeof v === 'string') {
      const words = v.split(/\s+/).filter(Boolean);
      if (words.length >= 2) out.push({ ...cand, args: cand.args.map((x, k) => (k === i ? words.slice().reverse().join(' ') : x)), source: 'grammar:reorder' });
      out.push({ ...cand, args: cand.args.map((x, k) => (k === i ? v.toUpperCase() : x)), source: 'grammar:upper' });
      out.push({ ...cand, args: cand.args.map((x, k) => (k === i ? v + ' ...' : x)), source: 'grammar:trail_punct' });
    } else if (p.type === 'int' && Number.isInteger(v)) {
      out.push({ ...cand, args: cand.args.map((x, k) => (k === i ? v - 1 : x)), source: 'grammar:minus1' });
      out.push({ ...cand, args: cand.args.map((x, k) => (k === i ? v + 1 : x)), source: 'grammar:plus1' });
    }
  });
  return out;
}

// Which obligation keys does this input and answer close?
function closes(spec, obligations, cand, answer) {
  const got = new Set();
  const exhibits = (p, i, kindId) => {
    const v = cand.args[i];
    if (kindId === 'wrong_type') return !typeOk(p.type, v);
    const vm = /^wrong_type#(\d+)$/.exec(kindId);
    if (vm) return canon(wrongTypeValues(p.type)[Number(vm[1])]) === canon(v);
    const pm = /^(.*)\+many$/.exec(kindId);
    if (pm) {
      const k0 = (KINDS[p.type] || []).find((x) => x.id === pm[1]); const other = cand.args.some((a, j) => j !== i && ((Array.isArray(a) && a.length >= 3) || (typeof a === 'string' && new Set(a.toLowerCase().split(/\s+/).filter(Boolean)).size > 10)));
      return !!k0 && typeOk(p.type, v) && k0.test(v, p, { omitted: cand.call != null && cand.call <= i }) && other;
    }
    const vv = /^(.*)#(\d+)$/.exec(kindId);
    if (vv) {
      const k1 = (KINDS[p.type] || []).find((x) => x.id === vv[1]); if (!k1 || !typeOk(p.type, v)) return false;
      const want = k1.values[Number(vv[2])]; if (typeof want === 'string' && want.startsWith('$')) return false;
      return typeof want === 'string' ? (want === '' ? v === '' : v.includes(want)) : canon(want) === canon(v);
    }
    const k = (KINDS[p.type] || []).find((x) => x.id === kindId);
    if (!k || !typeOk(p.type, v)) return false;
    return k.test(v, p, { omitted: cand.call != null && cand.call <= i, meta: cand.meta });
  };
  for (const o of obligations) {
    if (o.rule === 'example') { if (cand.source === 'example' && o.kind === 'worked_example_' + (1 + spec.examples.findIndex((e) => canon(e.args) === canon(cand.args)))) got.add(o.key); continue; }
    if (o.param === '(answer)') { const k = OUT.find((x) => x.id === o.kind); if (k && k.test(answer)) got.add(o.key); continue; }
    const i = spec.fn.params.findIndex((p) => p.name === o.param);
    if (i >= 0 && exhibits(spec.fn.params[i], i, o.kind)) got.add(o.key);
  }
  return got;
}

const describeArgs = (spec, args, call) => spec.fn.name + '(' + args.slice(0, call ?? args.length).map((a) => { const s = JSON.stringify(a); return s.length > 90 ? s.slice(0, 80) + '...' : s; }).join(', ') + ')';
function sentence(spec, obligations, cand, answer, keys) {
  const mine = obligations.filter((o) => keys.has(o.key));
  const rules = [...new Set(mine.map((o) => o.rule).filter((r) => r !== 'example'))];
  const what = [...new Set(mine.filter((o) => o.rule !== 'example').map((o) => (o.param === '(answer)' ? 'the answer is ' : o.param + ' is ') + o.meaning))].slice(0, 5);
  const ans = 'ok' in answer ? JSON.stringify(answer.ok) : 'raises ' + answer.raises; const short = ans.length > 120 ? ans.slice(0, 110) + '...' : ans;
  return `${describeArgs(spec, cand.args, cand.call)} gives ${short}; it checks rule${rules.length === 1 ? '' : 's'} ${rules.join(', ') || 'the worked examples'} where ${what.join('; ') || 'the spec example is reproduced'}.`;
}

// Fixed greedy order: most open obligations closed first, ties by the input's canonical text.
function choose(spec, obligations, pool, answers, open, picked, gate) {
  const todo = pool.map((c, i) => ({ c, a: answers[i] })).filter((x) => x.a && x.a.answer);
  const scored = todo.map((x) => ({ ...x, got: gate ? gate(x.c, x.a.answer, closes(spec, obligations, x.c, x.a.answer)) : closes(spec, obligations, x.c, x.a.answer), key: canon([x.c.args, x.c.call ?? null]) }));
  for (;;) {
    let best = null, bestN = 0;
    for (const s of scored) { if (picked.has(s.key)) continue; const n = [...s.got].filter((k) => open.has(k)).length; if (n > bestN || (n === bestN && n > 0 && best && s.key < best.key)) { best = s; bestN = n; } }
    if (!best) break;
    const newly = new Set([...best.got].filter((k) => open.has(k)));
    picked.set(best.key, { cand: best.c, answer: best.a, closed: newly });
    for (const k of newly) open.delete(k);
  }
}

// Size neighbours: for a limit parameter, inputs whose limit is one below, equal to and one above the number of items the
// unlimited answer holds.
function itemCount(a) { if (!a || !('ok' in a)) return 0; const v = a.ok; if (Array.isArray(v)) return v.length; if (v && typeof v === 'object') return Math.max(0, ...Object.values(v).filter(Array.isArray).map((x) => x.length)); return 0; }
function sizeNeighbours(spec, pool, answers, paramIdx) {
  const seen = new Set(), out = [];
  const bases = pool.map((c, i) => ({ c, a: answers[i] })).filter((x) => x.a && x.a.answer && 'ok' in x.a.answer && x.c.call == null && typeof x.c.args[paramIdx] === 'number' && x.c.args[paramIdx] >= 100 && itemCount(x.a.answer) >= 2)
    .sort((p, q) => (canon(p.c.args) < canon(q.c.args) ? -1 : 1));
  for (const b of bases) {
    const rest = canon(b.c.args.filter((_, j) => j !== paramIdx)); if (seen.has(rest)) continue; seen.add(rest); if (seen.size > 8) break;
    const n = itemCount(b.a.answer);
    for (const d of [-1, 0, 1]) { const v = n + d; if (v < 1) continue; const args = clone(b.c.args); args[paramIdx] = v; out.push({ args, call: undefined, source: 'size-neighbour', meta: { delta: d, count: n, param: paramIdx } }); }
  }
  return out;
}

module.exports = { valuesFor, elementsFrom, baseline, sizeNeighbours, itemCount, candidates, variants, closes, sentence, choose, typeName, typeOk, describeArgs };
