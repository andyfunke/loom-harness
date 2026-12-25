'use strict';
// The fixed list of input kinds, by parameter type, and of answer kinds. Each kind has a plain meaning, words that tie it
// to spec lines, a few values that show it, and a test that says whether a given value or answer is of that kind.
// Fresh wrong builds that slip through are fixed by adding a kind here with its reason, never by adding stray tests.
const rep = (s, k) => s.repeat(k);

const STR = [
  { id: 'empty', meaning: 'the empty string', words: ['empty', 'no '], values: [''], test: (v) => v === '' },
  { id: 'blank', meaning: 'only spaces, tabs and line breaks', words: ['space', 'separat', 'whitespace', 'blank'], values: [' \t\n  '], test: (v) => v !== '' && /^\s+$/.test(v) },
  { id: 'single', meaning: 'one letter', words: ['letter', 'word', 'character'], values: ['a'], test: (v) => /^[A-Za-z]$/.test(v) },
  { id: 'plain_words', meaning: 'a few plain lowercase words', words: ['word', 'letter', 'count', 'order', 'tie', 'alphabet'], values: ['beta alpha gamma', 'one two one three two one'], test: (v) => /^[a-z]+( [a-z]+)+$/.test(v) },
  { id: 'mixed_case', meaning: 'the same word in different letter cases', words: ['case', 'lower', 'upper', 'letter', 'word'], values: ['Echo ECHO echo', 'Zed alpha ZED Alpha'], test: (v) => /[A-Z]/.test(v) && /[a-z]/.test(v) },
  { id: 'digits', meaning: 'words made of digits or letters and digits', words: ['digit', 'letter', 'word', 'order', 'alphabet'], values: ['10 9 10 a1 1a', '42 7 42'], test: (v) => /\d/.test(v) },
  { id: 'apostrophe', meaning: 'an apostrophe inside, at the start or alone', words: ['apostrophe', 'word', 'letter'], values: ["don't dont it's its", "'tis ' '' a'b'", "ab a'c", "a' a'a a"], test: (v) => /'/.test(v) },
  { id: 'punctuation', meaning: 'punctuation between words', words: ['punctuation', 'separat', 'word', 'every other'], values: ['red,green;blue. red! (red)'], test: (v) => /[.,;:!?()\-]/.test(v) },
  { id: 'non_ascii_letters', meaning: 'letters outside plain English letters', words: ['letter', 'unicode', 'word', 'case', 'lower'], values: ['café Café naïve', 'zebra Émile ß'], test: (v) => /[^\x00-\x7f]/.test(v) && /\p{L}/u.test(v) },
  { id: 'odd_separators', meaning: 'a no-break space, an emoji or a dash between words', words: ['separat', 'every other', 'word', 'unicode', 'character'], values: ['red\u00a0red \u{1F600}red', 'a\u2014b a\u2013b'], test: (v) => /[\u00a0\u2014\u2013\u{1F300}-\u{1FAFF}]/u.test(v) && !/[\u2018\u2019]/.test(v) },
  // A typographic quote is a character many specs never mention. Code leaves it as a question for the person, never as a guess.
  { id: 'curly_quote', unsettled: true, meaning: 'a typographic (curly) quote inside a word', words: ['apostrophe', 'separat', 'every other'], values: ['it\u2019s a \u2018b\u2019'], test: (v) => /[\u2018\u2019]/.test(v) },
  { id: 'line_breaks', meaning: 'words split by line breaks and tabs', words: ['separat', 'whitespace', 'word'], values: ['a\nb\tc\r\na'], test: (v) => /[\n\t\r]/.test(v) && /\S/.test(v) },
  { id: 'padding', meaning: 'spaces before and after the words', words: ['separat', 'whitespace', 'word', 'trim'], values: ['  pad  pad  '], test: (v) => /^\s/.test(v) && /\s$/.test(v) && /\S/.test(v) },
  { id: 'ties', meaning: 'different words that occur equally often, so their order is decided by the tie rule', words: ['tie', 'equal', 'alphabet', 'order'], values: ['b a c', 'B a', 'b2 a10 a2', 'ab a', '10 9 2 1'], test: (v) => typeof v === 'string' && v.trim().split(/\\s+/).length >= 2 },
  { id: 'many_words', meaning: 'more than ten different words', words: ['at most', 'order', 'count', 'limit', 'tie'], values: ['a b c d e f g h i j k l m n'], test: (v) => new Set(v.toLowerCase().split(/\s+/).filter(Boolean)).size > 10 },
  { id: 'long', meaning: 'a long text of a thousand words', words: ['count', 'word'], values: [rep('lorem ipsum dolor ', 400)], test: (v) => v.length >= 1000 },
];
const INT = [
  { id: 'zero', meaning: 'zero', words: ['zero', 'at most', 'less than', 'negative', '0'], values: [0], test: (v) => v === 0 },
  { id: 'one', meaning: 'one', words: ['at most', 'one', 'limit', '1'], values: [1], test: (v) => v === 1 },
  { id: 'two', meaning: 'a small number above one', words: ['at most', 'limit'], values: [2, 3], test: (v) => Number.isInteger(v) && v >= 2 && v <= 9 },
  { id: 'negative', meaning: 'a negative number', words: ['negative', 'less than', 'invalid', 'raise'], values: [-1, -5], test: (v) => Number.isInteger(v) && v < 0 },
  { id: 'default_size', meaning: 'the default value itself', words: ['default', 'at most', 'limit'], values: ['$default'], test: (v, p) => 'default' in p && v === p.default },
  { id: 'large', meaning: 'a number larger than the data', words: ['at most', 'limit', 'fewer'], values: [1000, 1000000], test: (v) => Number.isInteger(v) && v >= 100 },
  { id: 'below_count', meaning: 'a limit one below the number of items available', words: ['at most', 'limit'], values: ['$count'], test: (v, p, c) => !!(c && c.meta && c.meta.delta === -1) },
  { id: 'at_count', meaning: 'a limit equal to the number of items available', words: ['at most', 'limit'], values: ['$count'], test: (v, p, c) => !!(c && c.meta && c.meta.delta === 0) },
  { id: 'above_count', meaning: 'a limit one above the number of items available', words: ['at most', 'limit'], values: ['$count'], test: (v, p, c) => !!(c && c.meta && c.meta.delta === 1) },
  { id: 'omitted', meaning: 'left out so that the default applies', words: ['default'], values: ['$omit'], test: (v, p, c) => c && c.omitted === true, needsDefault: true },
];
const leaves = (v) => (Array.isArray(v) ? v.flatMap(leaves) : v && typeof v === 'object' ? Object.values(v).flatMap(leaves) : [v]);
const LIST = [
  { id: 'empty', meaning: 'an empty list', words: ['empty', 'no ', 'none'], values: [[]], test: (v) => Array.isArray(v) && v.length === 0 },
  { id: 'one_item', meaning: 'one item', words: ['each', 'every', 'one'], values: ['$one'], test: (v) => Array.isArray(v) && v.length === 1 },
  { id: 'several_items', meaning: 'several different items', words: ['each', 'every', 'order', 'count'], values: ['$several'], test: (v) => Array.isArray(v) && v.length >= 3 },
  { id: 'repeated_item', meaning: 'the same item twice', words: ['once', 'distinct', 'copy', 'copies', 'same', 'repeat'], values: ['$twice'], test: (v) => Array.isArray(v) && v.length >= 2 && new Set(v.map((x) => JSON.stringify(x))).size < v.length },
  { id: 'empty_field', anyRule: true, meaning: 'a list holding an item with an empty text field', words: ['empty', 'blank', 'skipped', 'ignored'], values: ['$model'], test: (v) => Array.isArray(v) && v.length >= 1 && leaves(v).some((x) => typeof x === 'string' && x.trim() === '') },
  { id: 'shared_values', anyRule: true, meaning: 'several items that share some values and differ in others, so counts and ranks differ', words: ['heaviest', 'rank', 'ties', 'tie', 'sorted', 'most', 'more than'], values: ['$model'], test: (v) => { if (!Array.isArray(v) || v.length < 3) return false; const c = new Map(); for (const x of leaves(v)) if (typeof x === 'string' && x.trim() !== '') c.set(x, (c.get(x) || 0) + 1); const n = [...c.values()]; return n.some((k) => k >= 2) && n.some((k) => k === 1); } },
  { id: 'reversed_order', meaning: 'the same items in the opposite order', words: ['order', 'later', 'earlier', 'recent', 'first'], values: ['$reversed'], test: () => false, derived: true },
];
const KINDS = { str: STR, int: INT, list: LIST };

// Answer kinds: judged on the calculator's answer.
const OUT = [
  { id: 'empty', meaning: 'an empty answer', test: (o) => o && 'ok' in o && ((Array.isArray(o.ok) && o.ok.length === 0) || (o.ok && typeof o.ok === 'object' && !Array.isArray(o.ok) && Object.values(o.ok).every((x) => Array.isArray(x) ? x.length === 0 : x === false || x === 0)) || o.ok === '' ) },
  { id: 'one', meaning: 'a one-item answer', test: (o) => o && Array.isArray(o.ok) && o.ok.length === 1 },
  { id: 'several', meaning: 'an answer of several items', test: (o) => o && Array.isArray(o.ok) && o.ok.length >= 2 },
  { id: 'raises', meaning: 'an exception', test: (o) => o && 'raises' in o },
  { id: 'refusal', meaning: 'a refusal answer', test: (o) => o && o.ok && typeof o.ok === 'object' && 'refusal' in o.ok },
];
const wrongTypeValues = (type) => ({ str: [null, 12, ['a']], int: [null, true, false, '3', { $float: 2.5 }, { $float: 2.0 }], list: [null, 'abc', {}] }[type] || [null]);

module.exports = { KINDS, OUT, wrongTypeValues };
