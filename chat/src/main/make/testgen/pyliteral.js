'use strict';
// Reads a Python call or literal written in a spec, such as f("a", n=2) or [("a", 1)], into plain JSON values.
// Tuples become arrays. Anything else (names, operators, calls inside values) is refused with null.
function parseLiteral(src) {
  let i = 0;
  const ws = () => { while (i < src.length && /\s/.test(src[i])) i++; };
  const fail = () => { throw new Error('literal'); };
  const str = () => {
    const q = src[i++]; let o = '';
    while (i < src.length && src[i] !== q) {
      if (src[i] === '\\') {
        const n = src[++i];
        if (n === 'n') o += '\n'; else if (n === 't') o += '\t'; else if (n === 'r') o += '\r';
        else if (n === 'u') { o += String.fromCharCode(parseInt(src.slice(i + 1, i + 5), 16)); i += 4; } else o += n;
        i++;
      } else o += src[i++];
    }
    if (src[i] !== q) fail(); i++; return o;
  };
  const seq = (close) => {
    const out = []; ws();
    while (src[i] !== close) { out.push(value()); ws(); if (src[i] === ',') { i++; ws(); } else if (src[i] !== close) fail(); }
    i++; return out;
  };
  const value = () => {
    ws(); const c = src[i];
    if (c === '"' || c === "'") return str();
    if (c === '[') { i++; return seq(']'); }
    if (c === '(') { i++; return seq(')'); }
    if (c === '{') {
      i++; const o = {}; ws();
      while (src[i] !== '}') { const k = value(); ws(); if (src[i] !== ':') fail(); i++; o[k] = value(); ws(); if (src[i] === ',') { i++; ws(); } else if (src[i] !== '}') fail(); }
      i++; return o;
    }
    const m = /^-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?/.exec(src.slice(i));
    if (m) { i += m[0].length; return Number(m[0]); }
    const w = /^(None|True|False|null|true|false)\b/.exec(src.slice(i));
    if (w) { i += w[0].length; return { None: null, null: null, True: true, true: true, False: false, false: false }[w[1]]; }
    return fail();
  };
  const v = value(); ws(); if (i !== src.length) fail(); return v;
}
// "fn(a, b, n=3)" -> { name, args: [..], kwargs: {n: 3} } or null
function parseCall(src) {
  const m = /^\s*([A-Za-z_]\w*)\s*\(/.exec(src); if (!m || !/\)\s*$/.test(src)) return null;
  const inner = src.slice(m[0].length, src.lastIndexOf(')'));
  const parts = []; let depth = 0, q = null, cur = '';
  for (let k = 0; k < inner.length; k++) {
    const ch = inner[k];
    if (q) { cur += ch; if (ch === '\\') cur += inner[++k]; else if (ch === q) q = null; continue; }
    if (ch === '"' || ch === "'") { q = ch; cur += ch; continue; }
    if ('([{'.includes(ch)) depth++; if (')]}'.includes(ch)) depth--;
    if (ch === ',' && depth === 0) { parts.push(cur); cur = ''; } else cur += ch;
  }
  if (cur.trim()) parts.push(cur);
  const args = [], kwargs = {};
  try {
    for (const p of parts) {
      const kw = /^\s*([A-Za-z_]\w*)\s*=(?!=)([\s\S]*)$/.exec(p);
      if (kw) kwargs[kw[1]] = parseLiteral(kw[2]); else args.push(parseLiteral(p));
    }
  } catch { return null; }
  return { name: m[1], args, kwargs };
}
module.exports = { parseLiteral, parseCall };
