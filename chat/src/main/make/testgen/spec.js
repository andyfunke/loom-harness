'use strict';
// Reads what the test step needs out of a specification: the function and its parameters, the numbered rules,
// and the worked examples. Pure code; the same bytes always give the same result.
const crypto = require('crypto');
const { parseLiteral, parseCall } = require('./pyliteral');

const sha = (t) => crypto.createHash('sha256').update(t).digest('hex');

function splitTop(s) {
  const out = []; let depth = 0, q = null, cur = '';
  for (const ch of s) {
    if (q) { cur += ch; if (ch === q) q = null; continue; }
    if (ch === '"' || ch === "'") { q = ch; cur += ch; continue; }
    if ('([{'.includes(ch)) depth++; if (')]}'.includes(ch)) depth--;
    if (ch === ',' && depth === 0) { out.push(cur); cur = ''; } else cur += ch;
  }
  if (cur.trim()) out.push(cur);
  return out;
}

function parseSignature(text) {
  for (const line of text.split('\n')) {
    const m = /^\s*(?:`)?(?:def\s+)?([A-Za-z_]\w*)\(([^()]*)\)\s*->\s*([A-Za-z_][\w\[\], ]*)(?:`)?\s*$/.exec(line);
    if (!m) continue;
    const params = [];
    for (const p of splitTop(m[2])) {
      const pm = /^\s*([A-Za-z_]\w*)\s*(?::\s*([A-Za-z_][\w\[\]]*))?\s*(?:=\s*(.+?))?\s*$/.exec(p);
      if (!pm) return null;
      let def; if (pm[3] !== undefined) { try { def = parseLiteral(pm[3]); } catch { return null; } }
      params.push({ name: pm[1], type: (pm[2] || 'any').replace(/\[.*$/, ''), ...(def !== undefined ? { default: def } : {}) });
    }
    return { name: m[1], params, returns: m[3].trim().replace(/\[.*$/, '') };
  }
  return null;
}

function parseRules(text) {
  const rules = [];
  for (const line of text.split('\n')) {
    const m = /^\s*[-*]\s*\**([A-Z]\d+)[.:)]\**\s+(.*\S)\s*$/.exec(line);
    if (m && !rules.some((r) => r.id === m[1])) rules.push({ id: m[1], text: m[2] });
  }
  return rules;
}

// Worked examples: a line holding a backticked call of the function and, after "gives"/"returns", a backticked value.
function parseExamples(text, fn) {
  const out = [];
  for (const line of text.split('\n')) {
    const spans = [...line.matchAll(/`([^`]+)`/g)].map((m) => ({ s: m[1], at: m.index }));
    const callAt = spans.findIndex((x) => new RegExp('^\\s*' + fn.name + '\\(').test(x.s));
    if (callAt < 0) continue;
    const call = parseCall(spans[callAt].s); if (!call || call.name !== fn.name) continue;
    const tail = line.slice(spans[callAt].at + spans[callAt].s.length + 2);
    const gm = /^\s*(?:gives|returns|->|→|is)\s*`([^`]+)`/.exec(tail);
    const rm = /^\s*(?:raises|gives an error|fails with)\s*`?([A-Za-z_]\w*)`?/.exec(tail);
    const args = fn.params.map((p, i) => (i < call.args.length ? call.args[i] : p.name in call.kwargs ? call.kwargs[p.name] : p.default));
    if (args.some((a, i) => a === undefined && !('default' in fn.params[i]))) continue;
    if (gm) { try { out.push({ args, expected: parseLiteral(gm[1]) }); } catch { /* an example the reader cannot parse is not used */ } } else if (rm) out.push({ args, raises: rm[1] });
  }
  return out;
}

// -> { ok, hash, fn, rules, examples, module } or { ok: false, reason }
function readSpec(text, extra = '') {
  const full = extra ? text + '\n\n' + extra : text;
  const fn = parseSignature(full);
  if (!fn) return { ok: false, reason: 'no function signature line such as name(a: str, n: int = 10) -> list' };
  const rules = parseRules(full);
  if (!rules.length) return { ok: false, reason: 'no numbered rules such as "- R1. ..."' };
  const examples = parseExamples(full, fn);
  const mm = /`([A-Za-z_]\w*\.py)`/.exec(full);
  return { ok: true, hash: sha(full), fn, rules, examples, module: mm ? mm[1] : null };
}

module.exports = { readSpec, parseSignature, parseRules, parseExamples, sha };
