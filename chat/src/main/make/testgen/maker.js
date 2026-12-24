'use strict';
// Test maker: writes a Python unittest file and its witness file from finished cases. No model is called.
const crypto = require('crypto');
const MAX_CASES = 4096, MAX_DEPTH = 16, MAX_VALUE = Number(process.env.TESTGEN_MAX_VALUE) || 4000000, MAX_INT = 1000000000;
class Refuse extends Error {}

// A JSON value whose objects keep order; ints are JS numbers, so floats with a zero fraction are not supported (refused).
function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
function canon(v) {
  if (v === null || typeof v === 'boolean' || typeof v === 'string') return JSON.stringify(v);
  if (typeof v === 'number') { if (!Number.isFinite(v)) throw new Refuse('nonfinite'); return JSON.stringify(v); }
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  return '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
}
function bounded(v) {
  if (typeof v === 'number' && Number.isInteger(v) && Math.abs(v) > MAX_INT) throw new Refuse('int');
  if (Array.isArray(v)) v.forEach(bounded); else if (isObj(v)) Object.values(v).forEach(bounded);
  if (Buffer.byteLength(canon(v), 'utf8') > MAX_VALUE) throw new Refuse('size');
  return v;
}
function parseCard(text) {
  // Limit of this port: a repeated key inside one object is not detected (cards are written by code, not by hand).
  if (/NaN|Infinity/.test(text.replace(/"(?:[^"\\]|\\.)*"/g, '""'))) throw new Refuse('nonfinite');
  return JSON.parse(text);
}
const TYPES = {
  int: (v) => typeof v === 'number' && Number.isInteger(v), bool: (v) => typeof v === 'boolean', str: (v) => typeof v === 'string',
  list: (v) => Array.isArray(v), object: isObj, null: (v) => v === null, number: (v) => typeof v === 'number',
};
const KEYWORDS = new Set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '));
const OBS = {
  graph_reachable(o) { const nb = {}; for (const [a, b] of o.edges) (nb[a] = nb[a] || []).push(b); const seen = new Set([o.start]); const todo = [o.start]; while (todo.length) { const x = todo.pop(); if (x === o.goal) return true; for (const y of nb[x] || []) if (!seen.has(y)) { seen.add(y); todo.push(y); } } return false; },
  permutation_preserves(o) { const a = o.original.map(canon).sort(), b = o.transformed.map(canon).sort(); return a.length === b.length && a.every((x, i) => x === b[i]); },
  digest_integrity(o) { return crypto.createHash('sha256').update(Buffer.from(o.bytes)).digest('hex') === o.digest; },
};
const ARITY = { graph_reachable: 1, permutation_preserves: 1, digest_integrity: 1, add: 2, sub: 2, mul: 2, div: 2, mod: 2, lt: 2, le: 2, gt: 2, ge: 2, at: 2, eq: 2, ne: 2, contains: 2, count: 2, and: 2, or: 2, len: 1, sum: 1, sorted: 1, abs: 1, not: 1, all: 1, any: 1, unique: 1, raise: 1, if: 3 };
class Raise { constructor(n) { this.name = n; } }
function checkTree(e, params, d = 0) {
  if (d > MAX_DEPTH) throw new Refuse('depth');
  if (isObj(e)) {
    const k = Object.keys(e);
    if (k.length === 1 && k[0] === 'literal') { bounded(e.literal); return; }
    if (k.length === 1 && k[0] === 'ref') { if (!params.includes(e.ref)) throw new Refuse('unbound'); return; }
    if (k.length !== 2 || !('op' in e) || !Array.isArray(e.args)) throw new Refuse('shape');
    const n = e.op, a = e.args;
    if (!(n in ARITY) && !['list', 'record', 'select'].includes(n)) throw new Refuse('op ' + n);
    if ((n in ARITY && a.length !== ARITY[n]) || (n === 'record' && a.length % 2)) throw new Refuse('arity');
    if (n === 'select') {
      const labs = a.filter((_, i) => i % 2 === 1 && i > 0);
      if (a.length < 3 || a.length % 2 !== 1 || labs.some((l) => typeof l !== 'string') || new Set(labs).size !== labs.length) throw new Refuse('select');
    }
    a.forEach((x) => checkTree(x, params, d + 1));
  } else bounded(e);
}
function ev(e, env, d = 0) { const r = evRaw(e, env, d); return r instanceof Raise ? r : bounded(r); }
function evRaw(e, env, d) {
  if (d > MAX_DEPTH) throw new Refuse('depth');
  if (!isObj(e)) { canon(e); return e; }
  const k = Object.keys(e);
  if (k.length === 1 && k[0] === 'literal') return bounded(e.literal);
  if (k.length === 1 && k[0] === 'ref') { if (!(e.ref in env)) throw new Refuse('unbound'); return env[e.ref]; }
  const n = e.op, a = e.args; const c = (x) => ev(x, env, d + 1);
  if (n === 'select') {
    const s = c(a[0]);
    for (let i = 1; i + 1 < a.length; i += 2) if (canon(s) === canon(a[i])) return c(a[i + 1]);
    throw new Refuse('nomatch');
  }
  if (n === 'if') { const g = c(a[0]); if (typeof g !== 'boolean') throw new Refuse('guard'); return c(g ? a[1] : a[2]); }
  if (n === 'and' || n === 'or') {
    const l = c(a[0]); if (typeof l !== 'boolean') throw new Refuse('bool');
    if ((n === 'and' && !l) || (n === 'or' && l)) return l;
    const r = c(a[1]); if (typeof r !== 'boolean') throw new Refuse('bool'); return r;
  }
  const v = a.map(c);
  const num = (x) => typeof x === 'number';
  switch (n) {
    case 'add': case 'sub': case 'mul': case 'div': case 'mod': {
      if (!num(v[0]) || !num(v[1])) throw new Refuse('undefined ' + n);
      if (n === 'add') return v[0] + v[1]; if (n === 'sub') return v[0] - v[1]; if (n === 'mul') return v[0] * v[1];
      if (v[1] === 0) throw new Refuse('undefined ' + n);
      if (n === 'div') throw new Refuse('division gives a float; this port does not carry the int and float kinds');
      return ((v[0] % v[1]) + v[1]) % v[1];
    }
    case 'sum': if (!Array.isArray(v[0]) || v[0].some((x) => typeof x !== 'number')) throw new Refuse('undefined sum'); return v[0].reduce((p, q) => p + q, 0);
    case 'abs': if (!num(v[0])) throw new Refuse('undefined abs'); return Math.abs(v[0]);
    case 'sorted': if (!Array.isArray(v[0])) throw new Refuse('undefined sorted'); return v[0].slice().sort((p, q) => (p < q ? -1 : p > q ? 1 : 0));
    case 'all': case 'any': if (!Array.isArray(v[0]) || v[0].some((x) => typeof x !== 'boolean')) throw new Refuse('quant'); return n === 'all' ? v[0].every(Boolean) : v[0].some(Boolean);
    case 'graph_reachable': case 'permutation_preserves': case 'digest_integrity': if (!isObj(v[0])) throw new Refuse('obs'); return OBS[n](v[0]);
    case 'lt': return v[0] < v[1]; case 'le': return v[0] <= v[1]; case 'gt': return v[0] > v[1]; case 'ge': return v[0] >= v[1];
    case 'at': {
      if (Array.isArray(v[0]) && Number.isInteger(v[1])) { const i = v[1] < 0 ? v[0].length + v[1] : v[1]; if (i < 0 || i >= v[0].length) throw new Refuse('undefined at'); return v[0][i]; }
      if (isObj(v[0]) && typeof v[1] === 'string' && v[1] in v[0]) return v[0][v[1]];
      throw new Refuse('undefined at');
    }
    case 'eq': return canon(v[0]) === canon(v[1]); case 'ne': return canon(v[0]) !== canon(v[1]);
    case 'not': if (typeof v[0] !== 'boolean') throw new Refuse('not'); return !v[0];
    case 'len': if (typeof v[0] === 'string') return [...v[0]].length; if (Array.isArray(v[0])) return v[0].length; if (isObj(v[0])) return Object.keys(v[0]).length; throw new Refuse('undefined len');
    case 'contains':
      if (Array.isArray(v[0])) return v[0].some((x) => canon(x) === canon(v[1]));
      if (typeof v[0] === 'string' && typeof v[1] === 'string') return v[0].includes(v[1]);
      if (isObj(v[0]) && typeof v[1] === 'string') return v[1] in v[0];
      throw new Refuse('contains');
    case 'count': if (!Array.isArray(v[0])) throw new Refuse('undefined count'); return v[0].filter((x) => canon(x) === canon(v[1])).length;
    case 'unique': { const m = new Map(); v[0].forEach((x) => { if (!m.has(canon(x))) m.set(canon(x), x); }); return [...m.values()]; }
    case 'list': return v;
    case 'record': { const ks = v.filter((_, i) => i % 2 === 0); if (ks.some((x) => typeof x !== 'string') || new Set(ks).size !== ks.length) throw new Refuse('record'); const o = {}; for (let i = 0; i < v.length; i += 2) o[v[i]] = v[i + 1]; return o; }
    case 'raise': if (['ValueError', 'TypeError', 'IndexError', 'KeyError', 'ZeroDivisionError'].includes(v[0])) return new Raise(v[0]); throw new Refuse('raise');
    default: throw new Refuse('unsupported ' + n);
  }
}
function compileCard(text) {
  if (Buffer.byteLength(text) > MAX_VALUE) throw new Refuse('size');
  const c = parseCard(text);
  const req = ['card_version', 'domains', 'function', 'parameters', 'oracle'];
  const ks = Object.keys(c);
  if (!isObj(c) || !req.every((r) => ks.includes(r)) || ks.some((x) => ![...req, 'require', 'witnesses', 'preserve_args'].includes(x)) || c.card_version !== 1) throw new Refuse('fields');
  const P = c.parameters;
  if (!isObj(P) || Object.keys(P).length > 8) throw new Refuse('params');
  for (const n of [c.function, ...Object.keys(P)]) if (typeof n !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(n) || KEYWORDS.has(n) || n.startsWith('_')) throw new Refuse('ident');
  let size = 1;
  for (const [n, dm] of Object.entries(P)) {
    if (!isObj(dm) || Object.keys(dm).some((x) => !['type', 'values', 'open'].includes(x)) || !(dm.type in TYPES)) throw new Refuse('ptype');
    if (!Array.isArray(dm.values) || !dm.values.length || dm.values.some((v) => !TYPES[dm.type](v))) throw new Refuse('values');
    dm.values.forEach(bounded);
    size *= dm.values.length; if (size > MAX_CASES) throw new Refuse('product');
  }
  checkTree(c.oracle, Object.keys(P)); checkTree('require' in c ? c.require : true, Object.keys(P));
  return c;
}
function makeCases(c) {
  const names = Object.keys(c.parameters); const lists = names.map((n) => c.parameters[n].values);
  const cases = []; const seen = new Set();
  const walk = (i, acc) => {
    if (i === lists.length) {
      const args = acc.slice(); const k = canon(args); if (seen.has(k)) return; seen.add(k);
      const env = {}; names.forEach((n, j) => { env[n] = args[j]; });
      const r = ev('require' in c ? c.require : true, env); if (typeof r !== 'boolean') throw new Refuse('pred'); if (!r) return;
      const x = ev(c.oracle, env);
      cases.push(x instanceof Raise ? { args, exception: x.name } : { args, expected: x }); return;
    }
    for (const v of lists[i]) { acc.push(v); walk(i + 1, acc); acc.pop(); }
  };
  walk(0, []);
  if (!cases.length) throw new Refuse('no case');
  return cases;
}
// Python repr of a JSON value (ints, strings, booleans, null, lists, objects).
function pyStr(s) {
  const q = s.includes("'") && !s.includes('"') ? '"' : "'";
  let o = q;
  for (const ch of s) {
    const cp = ch.codePointAt(0);
    if (ch === '\\') o += '\\\\'; else if (ch === q) o += '\\' + q; else if (ch === '\n') o += '\\n'; else if (ch === '\r') o += '\\r'; else if (ch === '\t') o += '\\t';
    else if (cp < 32 || cp === 127) o += '\\x' + cp.toString(16).padStart(2, '0'); else o += ch;
  }
  return o + q;
}
function repr(v) {
  if (v === null) return 'None'; if (v === true) return 'True'; if (v === false) return 'False';
  if (typeof v === 'number') { if (!Number.isInteger(v)) throw new Refuse('float repr not supported'); return String(v); }
  if (typeof v === 'string') return pyStr(v);
  if (Array.isArray(v)) return '[' + v.map(repr).join(', ') + ']';
  if (isObj(v) && Object.keys(v).length === 1 && '$float' in v) { const x = Number(v.$float); if (!Number.isFinite(x)) throw new Refuse('nonfinite'); return Number.isInteger(x) ? x.toFixed(1) : String(x); }
  return '{' + Object.entries(v).map(([k, x]) => pyStr(k) + ': ' + repr(x)).join(', ') + '}';
}
function tupleRepr(names) { return names.length === 1 ? '(' + pyStr(names[0]) + ',)' : '(' + names.map(pyStr).join(', ') + ')'; }
function testFile(c, cases, opts = {}) {
  const f = c.function; const mod = opts.module || 'implementation'; const skipSig = opts.skipSignature === true;
  const L = ['import copy', 'import inspect', 'import json', 'import unittest', `import ${mod}`, 'def canonical(value):',
    "    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))", 'class GrammarCases(unittest.TestCase):'];
  if (!skipSig) L.push('    def test_public_signature(self):', `        self.assertEqual(tuple(inspect.signature(${mod}.${f}).parameters), ${tupleRepr(Object.keys(c.parameters))})`);
  cases.forEach((k, i) => {
    L.push(`    def test_case_${String(i).padStart(4, '0')}(self):`, `        args = ${repr(k.args)}`, '        before = copy.deepcopy(args)');
    if ('exception' in k) L.push(`        with self.assertRaises(${k.exception}):`, `            ${mod}.${f}(*args${k.call != null ? '[:' + k.call + ']' : ''})`);
    else L.push(`        expected = ${repr(k.expected)}`, `        self.assertEqual(canonical(${mod}.${f}(*args${k.call != null ? '[:' + k.call + ']' : ''})), canonical(expected))`);
    if (c.preserve_args !== false) L.push('        self.assertEqual(canonical(args), canonical(before))');
  });
  return L.join('\n') + '\n';
}
function casesRepr(cases) { return '[' + cases.map((k) => '{' + Object.entries(k).filter(([a]) => a !== 'call').map(([a, b]) => pyStr(a) + ': ' + repr(b)).join(', ') + '}').join(', ') + ']'; }
function fixture(c, cases, mut) {
  const names = Object.keys(c.parameters); const dflt = c.defaults || {}; const sig = names.map((n) => (n in dflt ? `${n}=${repr(dflt[n])}` : n));
  if (mut === 'signature') { if (sig.length) sig[0] = '_wrong'; else sig.push('_wrong=None'); }
  const L = ['import json']; if (mut === 'casewise') L.push('mutation_index = None');
  L.push(`def ${c.function}(${sig.join(', ')}):`);
  const bound = mut === 'signature' ? names.map((n, i) => (i === 0 ? '_wrong' : n)) : names;
  L.push(`    args = [${bound.join(', ')}]`, `    cases = ${casesRepr(cases)}`, '    for index, case in enumerate(cases):',
    "        if json.dumps(args, sort_keys=True) == json.dumps(case['args'], sort_keys=True):");
  if (mut === 'casewise') L.push('            if index == mutation_index:', "                return {'_wrong_marker': True} if case.get('expected') != {'_wrong_marker': True} else None");
  L.push("            if 'exception' in case:", "                raise getattr(__import__('builtins'), case['exception'])()", "            return case['expected']", "    raise AssertionError('unknown finite case')");
  return L.join('\n') + '\n';
}
// Python json.dumps default separators (', ' and ': ') with ensure_ascii.
function pyJson(v) {
  if (v === null || typeof v === 'boolean' || typeof v === 'number') return JSON.stringify(v);
  if (typeof v === 'string') return JSON.stringify(v).replace(/[\u007f-\uffff]/g, (ch) => '\\u' + ch.charCodeAt(0).toString(16).padStart(4, '0'));
  if (Array.isArray(v)) return '[' + v.map(pyJson).join(', ') + ']';
  return '{' + Object.entries(v).map(([k, x]) => pyJson(k) + ': ' + pyJson(x)).join(', ') + '}';
}
function witness(c, cases, opts = {}) {
  const mod = opts.module || 'implementation'; const file = mod + '.py'; const skipSig = opts.skipSignature === true;
  const base = `${opts.stem || 'test_' + c.function}.GrammarCases.`; const tag = (e) => (opts.caseId ? { kind: e.kind, case: opts.caseId, right: e.right, wrong: e.wrong } : e); const right = fixture(c, cases); const T = {};
  if (!skipSig) T[base + 'test_public_signature'] = tag({ kind: 'new', right: { [file]: right }, wrong: [{ why: 'first parameter renamed', files: { [file]: fixture(c, cases, 'signature') } }] });
  cases.forEach((_, i) => {
    const cw = fixture(c, cases, 'casewise').replace('mutation_index = None', `mutation_index = ${i}`);
    T[base + 'test_case_' + String(i).padStart(4, '0')] = tag({ kind: 'new', right: { [file]: right }, wrong: [{ why: `case ${i} answered wrongly`, files: { [file]: cw } }] });
  });
  return pyJson({ tests: T });
}
// Several finished cases for one engine case: files {path, text} for tests/ (test file and its witness file).
function fitCases({ fn, params, defaults, cases, module, stem, caseId, first }) {
  const c = { function: fn, parameters: Object.fromEntries(params.map((p) => [p, {}])), defaults: defaults || {}, preserve_args: true };
  const opts = { module, stem, caseId, skipSignature: !first };
  return [{ path: `tests/${stem}.py`, text: testFile(c, cases, opts) }, { path: `tests/${stem}.witness.json`, text: witness(c, cases, opts) }];
}
module.exports = { compileCard, makeCases, testFile, witness, fitCases, repr, Refuse, canon };
