'use strict';
// The obligation list: spec line x input kind x way it can break, each with a hashkey.
// Pure code from the spec bytes and the fixed catalogue: the same spec gives the same list, byte for byte.
const { KINDS, OUT, wrongTypeValues } = require('./catalogue');
const { sha } = require('./spec');

const UNIVERSAL = new Set(['empty', 'zero', 'single', 'one_item', 'negative']);
const mentions = (text, name) => new RegExp('(^|[^A-Za-z0-9_])' + name + '([^A-Za-z0-9_]|$)').test(text);
const OUT_WORDS = {
  empty: /\bempty\b|\bno \w+|\bnone\b|\[\]|nothing/i,
  one: /\bat most\b|\bmost\b|\bfirst\b|\border|\bsorted|\bcount/i,
  several: /\border|\bsorted|\bcount|\beach\b|\bevery\b|\bat most\b|\btie/i,
  raises: /\brais|\binvalid|\brefus|\berror|\bexception/i,
  refusal: /\brefus/i,
};
const WRONG_TYPE_WORDS = /not a (?:string|whole number|list|number|boolean)|TypeError|wrong type|is not an? /i;

function buildObligations(spec) {
  const list = [];
  const add = (rule, param, kind, meaning) => {
    const key = sha([spec.hash, rule, param, kind].join('|')).slice(0, 12);
    list.push({ key, rule, param, kind, meaning });
  };
  for (const r of spec.rules) {
    const t = r.text.toLowerCase();
    const named = spec.fn.params.filter((p) => mentions(r.text, p.name));
    const params = named.length ? named : spec.fn.params;
    for (const p of params) {
      const kinds = KINDS[p.type] || [];
      for (const k of kinds) {
        if (k.needsDefault && !('default' in p)) continue;
        if (k.id === 'default_size' && !('default' in p)) continue;
        if (k.derived) continue;
        const wordHit = k.words.some((w) => t.includes(w));
        if (UNIVERSAL.has(k.id) || (('default' in p) && (k.id === 'omitted' || k.id === 'default_size') && named.length) || (named.length && wordHit) || (k.anyRule && wordHit) || (!named.length && wordHit && k.words.length > 0 && params.length === 1)) {
          add(r.id, p.name, k.id, k.meaning);
          if (k.values.length > 1 || p.type === 'str') k.values.forEach((v, i) => { if (typeof v !== 'string' || !v.startsWith('$')) add(r.id, p.name, k.id + '#' + i, k.meaning + ' (variant ' + (i + 1) + ')'); });
          // a size limit meets a long enough input: pair each size kind with the input that has more items than the limit
          if (p.type === 'int' && ['one', 'two', 'large', 'omitted', 'default_size'].includes(k.id) && (('default' in p) || /\bat most\b|\blimit\b|\bdefault\b/.test(t))) for (const q of spec.fn.params) if (q !== p && (KINDS[q.type] || []).some((x) => x.id === 'many_words' || x.id === 'several_items')) add(r.id, p.name, k.id + '+many', k.meaning + ' together with an input of more items than the size limit');
        }
      }
      if (WRONG_TYPE_WORDS.test(r.text) && named.length) {
        add(r.id, p.name, 'wrong_type', 'a value of the wrong type');
        wrongTypeValues(p.type).forEach((w, i) => add(r.id, p.name, 'wrong_type#' + i, 'the wrong-type value ' + JSON.stringify(w)));
      }
    }
    for (const p of spec.fn.params) { if (params.includes(p)) continue; for (const k of KINDS[p.type] || []) if (k.anyRule && k.words.some((w) => t.includes(w))) add(r.id, p.name, k.id, k.meaning); }
    for (const o of OUT) { if ((o.id === 'one' || o.id === 'several') && !/^(list|tuple|set)/i.test(spec.fn.returns || '')) continue; if (OUT_WORDS[o.id] && OUT_WORDS[o.id].test(r.text)) add(r.id, '(answer)', o.id, o.meaning); }
  }
  spec.examples.forEach((e, i) => add('example', '(call)', 'worked_example_' + (i + 1), 'worked example ' + (i + 1) + ' of the spec'));
  return { list, hash: sha(JSON.stringify(list.map((o) => o.key))) };
}
module.exports = { buildObligations };
