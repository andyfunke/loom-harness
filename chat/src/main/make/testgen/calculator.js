'use strict';
// The answer calculator. For a spec it has never seen, the app asks the model twice, separately, for a small reference
// function written from the spec alone. Code runs both, checks both on the spec's worked examples and on the direct checks
// below, and trusts an answer only where both agree. A disagreement goes to a referee request; if that cannot settle it
// from a named spec line, the point is a question for the user. The reference function is used only to compute expected
// answers; it is never shown to the code-writing step and never shipped.
const vm = require('vm');

const canon = (v) => {
  if (v === null || typeof v !== 'object') return JSON.stringify(v === undefined ? null : v);
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  return '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
};

// Run source text defining solve(args) on one input. -> { ok: v } | { raises: Name } | { open: reason } | { crash: text }
function runSolve(source, args) {
  try {
    const unfloat = (v) => (Array.isArray(v) ? v.map(unfloat) : v && typeof v === 'object' ? (Object.keys(v).length === 1 && '$float' in v ? { float: v.$float } : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, unfloat(x)]))) : v);
    const ctx = vm.createContext({ args: unfloat(JSON.parse(JSON.stringify(args))), result: null, console: {}, module: { exports: {} }, exports: {} });
    vm.runInContext(source + '\n;result = (() => { try { return { ok: solve(args) }; } catch (e) { const m = String(e && e.message || e); return /^OPEN:/.test(m) ? { open: m.slice(5).trim() } : { raises: /^[A-Z]\\w*Error$|^[A-Z]\\w*Exception$/.test(m) ? m : "ValueError" }; } })();', ctx, { timeout: 2000 });
    const r = JSON.parse(JSON.stringify(ctx.result));
    return r;
  } catch (e) { return { crash: String(e.message).slice(0, 200) }; }
}

// The same run as runSolve, for many inputs: the source is compiled once in one context. Each call still gets a fresh
// copy of the arguments (no time limit per call: a caller that cannot trust the source runs it in a child process); an answer is the same value runSolve would give.
function fastRunner(source) {
  let ctx, run;
  try {
    ctx = vm.createContext({ console: {}, module: { exports: {} }, exports: {}, __in: '' });
    vm.runInContext(source + '\n;var __u = (v) => (Array.isArray(v) ? v.map(__u) : v && typeof v === "object" ? (Object.keys(v).length === 1 && "$float" in v ? { float: v.$float } : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, __u(x)]))) : v);' +
      'var __run = () => { try { return JSON.stringify({ ok: solve(__u(JSON.parse(__in))) }); } catch (e) { const m = String(e && e.message || e); return JSON.stringify(/^OPEN:/.test(m) ? { open: m.slice(5).trim() } : { raises: /^[A-Z]\\w*Error$|^[A-Z]\\w*Exception$/.test(m) ? m : "ValueError" }); } };', ctx, { timeout: 2000 });
    run = ctx.__run;
  } catch (e) { return () => ({ crash: String(e.message).slice(0, 200) }); }
  return (args) => {
    try { ctx.__in = JSON.stringify(args); const t = run(); return t === undefined ? { crash: 'no answer' } : JSON.parse(t); } catch (e) { return { crash: String(e.message).slice(0, 200) }; }
  };
}

function calcRequest(spec, rules, which, feedback) {
  const params = spec.fn.params.map((p) => p.name).join(', ');
  const user = `Write a JavaScript function solve(args) that computes the answer of ${spec.fn.name}(${params}) exactly as the specification below says. ` +
    `A Python float arrives as an object {"float": value}; a whole number arrives as a plain number. `+
    `args is an array holding the parameters in order${spec.fn.params.some((p) => 'default' in p) ? ' (an omitted parameter with a default arrives already filled with that default)' : ''}. ` +
    `Return the answer as plain JSON data (lists, objects, strings, numbers, booleans, null; a Python tuple is a list). ` +
    `To raise an exception of the specification, write: throw new Error("ExceptionName") using its Python name, for example "ValueError" or "TypeError". ` +
    `Where the specification does not settle the answer for an input, write: throw new Error("OPEN: what is not settled"). Do not guess. Write plain code with no module.exports and no imports. ` +
    `Put a comment such as // R3 before the code for each numbered rule you implement. Reply with one file block only:\n=== FILE calc.js ===\n...\n=== END ===\n` +
    (which === 'B' ? 'Work rule by rule from the last rule to the first, then check your function against the worked examples in your head. ' : 'Work rule by rule from the first rule to the last, then check your function against the worked examples in your head. ') +
    (feedback ? `\n\nYOUR EARLIER FUNCTION WAS REFUSED:\n${feedback}\n` : '') + `\nSPEC:\n${spec.text}`;
  return { system: 'You write a small reference function from a specification. Reply with one file block only.', user, maxTokens: 4000, thinking: 'on' };
}
function calcParse(text) {
  const m = /=== FILE calc\.js ===\n([\s\S]*?)(?:\n=== END ===|$)/.exec(String(text).replace(/\r\n/g, '\n'));
  if (!m) return { ok: false, reason: 'no calc.js file block' };
  const src = m[1].replace(/^```[a-z]*\n/, '').replace(/\n?```\s*$/, '');
  if (!/function\s+solve\s*\(/.test(src)) return { ok: false, reason: 'no function solve(args)' };
  if (/\b(require|process|import|eval|Function|fetch|setTimeout)\b/.test(src)) return { ok: false, reason: 'the function must use no require, process, import, eval, Function or timers' };
  return { ok: true, value: src };
}

// Does an answer match an example's expectation?
const matchesExample = (r, ex) => (ex.raises ? r.raises === ex.raises : 'ok' in r && canon(r.ok) === canon(ex.expected));

// Direct checks on an answer: spec lines that code can verify without any reference function.
function directChecks(spec, args, r) {
  const checked = [], violations = [];
  if (!('ok' in r)) return { checked, violations };
  const named = Object.fromEntries(spec.fn.params.map((p, i) => [p.name, args[i]]));
  const lists = Array.isArray(r.ok) ? { '': r.ok } : r.ok && typeof r.ok === 'object' ? Object.fromEntries(Object.entries(r.ok).filter(([, v]) => Array.isArray(v))) : {};
  for (const rule of spec.rules) {
    const t = rule.text;
    let m;
    const most = /\bat most\s+`?([A-Za-z_]\w*)`?/.exec(t);
    if (most && Number.isInteger(named[most[1]])) {
      for (const [k, list] of Object.entries(lists)) {
        if (k !== '' && !new RegExp('\\b' + k + '\\b').test(t)) continue;
        checked.push(`${rule.id}:length<=${most[1]}`);
        if (list.length > named[most[1]]) violations.push(`${rule.id}: ${k || 'answer'} holds ${list.length} items, more than ${most[1]}=${named[most[1]]}`);
      }
    }
    const sorted = /\bsorted by\s+`?([A-Za-z_]\w*)`?(?:\s+then\s+`?([A-Za-z_]\w*)`?)?/g;
    while ((m = sorted.exec(t))) {
      for (const [k, list] of Object.entries(lists)) {
        if (k !== '' && !new RegExp('\\b' + k + '\\b').test(t)) continue;
        if (!list.every((x) => x && typeof x === 'object' && m[1] in x)) continue;
        checked.push(`${rule.id}:sorted by ${m[1]}${m[2] ? ' then ' + m[2] : ''}`);
        const key = (x) => [x[m[1]], m[2] ? x[m[2]] : 0];
        for (let i = 1; i < list.length; i++) { const a = key(list[i - 1]), b = key(list[i]); if (a[0] > b[0] || (a[0] === b[0] && a[1] > b[1])) { violations.push(`${rule.id}: ${k} not sorted by ${m[1]}`); break; } }
      }
    }
  }
  const o = r.ok;
  if (o && typeof o === 'object' && Array.isArray(o.nodes) && Array.isArray(o.edges) && o.nodes.every((n) => n && 'addr' in n) && o.edges.every((e) => e && 'source' in e && 'target' in e)) {
    const have = new Set(o.nodes.map((n) => n.addr)); checked.push('edges only between listed nodes');
    if (o.edges.some((e) => !have.has(e.source) || !have.has(e.target))) violations.push('an edge links a node that is not in the answer');
  }
  return { checked, violations };
}

// Two calculators from a model. ask(request, parse) -> value (throws when refused for good).
async function buildCalculators({ spec, ask, retries = 2, note = () => {} }) {
  const one = async (which) => {
    let feedback = '';
    for (let attempt = 0; attempt <= retries; attempt++) {
      const cand = await ask(calcRequest(spec, spec.rules, which, feedback), calcParse, `calc-${which}`);
      const bad = [];
      for (const [i, ex] of spec.examples.entries()) {
        const r = runSolve(cand, ex.args);
        if (!matchesExample(r, ex)) bad.push(`example ${i + 1} (${JSON.stringify(ex.args).slice(0, 200)}): expected ${ex.raises ? 'raise ' + ex.raises : JSON.stringify(ex.expected).slice(0, 200)}, got ${JSON.stringify(r).slice(0, 200)}`);
      }
      note({ calculator: which, attempt: attempt + 1, failedExamples: bad.length });
      if (!bad.length) return cand;
      feedback = bad.join('\n');
    }
    return null;
  };
  const [A, B] = await Promise.all([one('A'), one('B')]);
  return { A, B };
}

// Settle disagreements and compute answers. -> per input { answer, basis, checks, open }
// basis: 'agreement' | 'agreement+checks' | 'check' (one calculator broke a direct check) | 'referee'; or open with reason.
// Characters whose treatment a spec rarely settles: typographic quotes, numeric characters that are not decimal digits,
// format and combining marks. Code decides before any calculator runs whether an input carries one the spec text does
// not name, so the same inputs are left open every time, whatever the calculators happen to say.
const UNSETTLED = /[\p{Pi}\p{Pf}\p{No}\p{Nl}\p{Cf}\p{Mn}]/u;
function unsettled(specText, args) {
  const seen = [];
  const walk = (v) => { if (typeof v === 'string') for (const ch of v) { if (UNSETTLED.test(ch) && !specText.includes(ch) && !specText.includes('U+' + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')) && !seen.includes(ch)) seen.push(ch); } else if (Array.isArray(v)) v.forEach(walk); else if (v && typeof v === 'object') Object.values(v).forEach(walk); };
  walk(args); return seen;
}

async function answerAll({ spec, calc, inputs, referee }) {
  const results = [];
  for (const args of inputs) {
    const odd = unsettled(spec.text || '', args);
    if (odd.length) { results.push({ args, open: `the spec does not say how ${odd.map((c) => 'U+' + c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')).join(', ')} counts` }); continue; }
    const a = calc.A ? runSolve(calc.A, args) : { crash: 'no calculator A' };
    const b = calc.B ? runSolve(calc.B, args) : { crash: 'no calculator B' };
    const ca = directChecks(spec, args, a), cb = directChecks(spec, args, b);
    const bothOk = ('ok' in a || 'raises' in a) && ('ok' in b || 'raises' in b);
    if (bothOk && canon(a) === canon(b)) {
      if (ca.violations.length) { results.push({ args, open: 'both calculators break a spec line: ' + ca.violations[0] }); continue; }
      results.push({ args, answer: a, basis: ca.checked.length ? 'agreement+checks' : 'agreement', checks: ca.checked }); continue;
    }
    if (bothOk && ca.violations.length !== cb.violations.length) {
      const good = ca.violations.length ? b : a; const chk = ca.violations.length ? cb : ca;
      results.push({ args, answer: good, basis: 'check', checks: chk.checked, note: 'the other calculator broke: ' + (ca.violations[0] || cb.violations[0]) }); continue;
    }
    if (referee) {
      const v = await referee({ args, a, b });
      if (v && (v.pick === 'A' || v.pick === 'B')) { results.push({ args, answer: v.pick === 'A' ? a : b, basis: 'referee', line: v.line, checks: [] }); continue; }
      results.push({ args, open: (v && v.reason) || 'the calculators disagree and the spec lines do not settle it', a, b }); continue;
    }
    results.push({ args, open: 'the calculators disagree' + ('open' in a ? ': A says open (' + a.open + ')' : '') + ('open' in b ? ': B says open (' + b.open + ')' : ''), a, b });
  }
  return results;
}

// A referee request: name the spec line that decides, or say the spec does not.
function refereeRequest(spec, item) {
  const show = (r) => ('ok' in r ? 'returns ' : 'raises ') + JSON.stringify('ok' in r ? r.ok : r.raises).slice(0, 600);
  return { system: 'You settle a disagreement between two reference functions using only the specification. Reply with JSON only.',
    user: `Input: ${spec.fn.name}(${JSON.stringify(item.args).slice(0, 1500)})\nAnswer A ${show(item.a)}\nAnswer B ${show(item.b)}\n\nDoes the literal text of one numbered rule decide which answer is right? Reply {"pick":"A"|"B"|"neither"|"open","line":"<rule id>","reason":"<one sentence>"}. Use "open" only when no rule's words decide it; "line" must be a rule id that decides.\n\nSPEC:\n${spec.text}`,
    maxTokens: 400 };
}
function refereeParse(spec) {
  return (text) => {
    let v; try { v = JSON.parse(String(text).trim().replace(/^```json\n?|```$/g, '')); } catch { return { ok: false, reason: 'the reply is not JSON' }; }
    if (!v || !['A', 'B', 'neither', 'open'].includes(v.pick)) return { ok: false, reason: 'pick must be A, B, neither or open' };
    if ((v.pick === 'A' || v.pick === 'B') && !spec.rules.some((r) => r.id === v.line)) return { ok: false, reason: 'line must be a rule id of the spec' };
    return { ok: true, value: v };
  };
}

module.exports = { runSolve, fastRunner, calcRequest, calcParse, buildCalculators, answerAll, refereeRequest, refereeParse, directChecks, canon, matchesExample, unsettled };
