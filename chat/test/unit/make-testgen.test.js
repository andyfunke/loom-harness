// The test step reads the spec itself: the obligation list is the same for the same spec and every obligation has a key.
const test = require('node:test');
const assert = require('node:assert/strict');
const { readSpec } = require('../../src/main/make/testgen/spec');
const { buildObligations } = require('../../src/main/make/testgen/obligations');

const SPEC = `# demo 0.1

    top_words(text: str, n: int = 10) -> list[tuple[str, int]]

Rules:

- R1. Words are runs of letters.
- R4. At most n pairs. A negative n raises ValueError.

Examples:

- \`top_words("a b b", 1)\` gives \`[("b", 2)]\`
`;

test('the spec is read into a signature, rules and examples', () => {
  const s = readSpec(SPEC);
  assert.equal(s.ok, true);
  assert.equal(s.fn.name, 'top_words');
  assert.deepEqual(s.rules.map((r) => r.id), ['R1', 'R4']);
  assert.equal(s.examples.length, 1);
});

test('the same spec gives the same obligation list with distinct keys', () => {
  const a = buildObligations(readSpec(SPEC));
  const b = buildObligations(readSpec(SPEC));
  assert.deepEqual(a.list, b.list);
  assert.equal(a.hash, b.hash);
  assert.equal(new Set(a.list.map((o) => o.key)).size, a.list.length);
  assert.ok(a.list.length > 10);
});

// A character the spec names (itself or as U+XXXX) is not left open before the calculators run.
test('a character named by code point in the spec is not marked unsettled', async () => {
  const { answerAll } = require('../../src/main/make/testgen/calculator');
  const solve = 'function solve(a){ return [[a[0], 1]]; }';
  const run = async (text) => (await answerAll({ spec: (() => { const full = SPEC + '\n- A5. ' + text + '\n'; return { ...readSpec(full), text: full }; })(), calc: { A: solve, B: solve }, inputs: [['it\u2019s', 10]], referee: async () => null }))[0];
  assert.match((await run('Nothing said.')).open, /does not say how U\+2019/);
  assert.doesNotMatch(String((await run('U+2019 counts as an apostrophe.')).open), /does not say how/);
});

// A broken calculator is kept only if it agrees with the references on most inputs; a line is separated by an input only when
// a kept broken calculator answers differently.
test('broken calculators are vetted and separate lines by answer', () => {
  const br = require('../../src/main/make/testgen/breaks');
  const good = 'function solve(a){ return a[0] > 3 ? "big" : "small"; }';
  const off = 'function solve(a){ return a[0] >= 3 ? "big" : "small"; }';
  const junk = 'function solve(a){ return "x"; }';
  const list = [{ line: 'R1', mode: 'edge', src: off, status: 'written' }, { line: 'R2', mode: 'ignore', src: junk, status: 'written' }];
  const inputs = [[1], [2], [3], [4], [5]];
  br.vet(list, inputs, inputs.map((i) => ({ answer: { ok: good && (i[0] > 3 ? 'big' : 'small') } })), (line, args) => line === 'R1' && args[0] === 3);
  assert.equal(list[0].status, 'used');
  assert.match(list[1].status, /broken in other ways/);
  assert.deepEqual([...br.separates(list, [3], { ok: 'small' })], ['R1']);
  assert.deepEqual([...br.separates(list, [1], { ok: 'small' })], []);
  assert.deepEqual([...br.usableLines(list)], ['R1']);
});

test('limit neighbours are built from the item count and the limit kinds are in the list', () => {
  const { sizeNeighbours } = require('../../src/main/make/testgen/plan');
  const spec = readSpec(SPEC);
  const pool = [{ args: ['a b c d', 1000000], source: 'witness' }];
  const ans = [{ answer: { ok: [['a', 1], ['b', 1], ['c', 1], ['d', 1]] } }];
  const nb = sizeNeighbours(spec, pool, ans, 1);
  assert.deepEqual(nb.map((c) => c.args[1]), [3, 4, 5]);
  assert.deepEqual(nb.map((c) => c.meta.delta), [-1, 0, 1]);
  const o = buildObligations({ ...spec, text: SPEC });
  assert.ok(o.list.some((x) => x.kind === 'at_count'));
});

test('a broken calculator that cannot answer an input (the line is missing) separates that line', () => {
  const br = require('../../src/main/make/testgen/breaks');
  const list = [{ line: 'A4', mode: 'ignore', src: 'function solve(a){ if (typeof a[0] !== "number") throw new Error("OPEN: not settled"); return "ok"; }', status: 'used' }];
  assert.deepEqual([...br.separates(list, ['x'], { raises: 'TypeError' })], ['A4']);
  assert.deepEqual([...br.separates(list, [1], { ok: 'ok' })], []);
});

// The code search: a cell is closed only by an input that shows it and separates a broken calculator from the references;
// a cell no input can separate is reported as not separated, with the count of inputs searched, never as closed.
test('the code search closes a separable cell and leaves an inseparable one not separated', async () => {
  const { runSearch } = require('../../src/main/make/testgen/search');
  const spec = { ...readSpec(SPEC), text: SPEC };
  const ref = 'function solve(a){ const [t,n]=a; if(typeof t!=="string") throw new Error("TypeError"); if(typeof n!=="number"||!Number.isInteger(n)) throw new Error("TypeError"); if(n<0) throw new Error("ValueError"); const c={}; for(const w of (t.toLowerCase().match(/[a-z]+/g)||[])) c[w]=(c[w]||0)+1; return Object.entries(c).sort((x,y)=>y[1]-x[1]||(x[0]<y[0]?-1:1)).slice(0,n); }';
  // broken R4: ignores the limit. It differs from the reference only where the limit cuts something off.
  const brk = ref.replace('.slice(0,n)', '');
  const ob = buildObligations(spec).list;
  const big = ob.find((o) => o.rule === 'R4' && o.param === 'n' && o.kind === 'large');
  const neg = ob.find((o) => o.rule === 'R4' && o.param === 'n' && o.kind === 'negative');
  const cells = [big, neg].map((o) => ({ key: o.key, rule: o.rule, param: o.param, kind: o.kind }));
  const r = await runSearch({ spec, cells, A: ref, B: ref, breaks: [{ line: 'R4', mode: 'ignore', src: brk, status: 'used' }], specText: SPEC, N: 3000 });
  assert.ok(!r.error, r.error);
  assert.ok(r.examined > 100);
  // a limit of 100 or more cuts nothing off for ordinary text, so only a long text of many words can separate it; the search may or may not find one,
  // but it never reports a cell closed without an input, and a closed cell carries the input that separates
  for (const c of r.closed) assert.ok(c.args && c.answer);
  assert.ok(r.notSeparated.length + r.closed.length === 2);
  // the negative-limit cell raises in the reference and in the broken calculator alike, so it is never separated
  assert.ok(r.notSeparated.includes(neg.key));
  const line = r.lines.find((l) => l.line === 'R4');
  assert.ok(line.separated > 0);
});

test('a broken calculator is measured on general inputs and on inputs aimed at the edge of a limit; accepted calculators are stored by line, mode and checker', async () => {
  const { runSearch } = require('../../src/main/make/testgen/search');
  const store = require('../../src/main/make/testgen/calstore');
  const spec = { ...readSpec(SPEC), text: SPEC };
  const ref = 'function solve(a){ const [t,n]=a; if(typeof t!=="string") throw new Error("TypeError"); if(typeof n!=="number"||!Number.isInteger(n)) throw new Error("TypeError"); if(n<0) throw new Error("ValueError"); const c={}; for(const w of (t.toLowerCase().match(/[a-z]+/g)||[])) c[w]=(c[w]||0)+1; return Object.entries(c).sort((x,y)=>y[1]-x[1]||(x[0]<y[0]?-1:1)).slice(0,n); }';
  const edge = ref.replace('.slice(0,n)', '.slice(0,n+1)');
  const r = await runSearch({ spec, A: ref, B: ref, breaks: [{ line: 'R4', mode: 'edge', src: edge }], specText: SPEC, N: 400, mode: 'measure', all: true });
  assert.ok(!r.error, r.error);
  assert.equal(r.calcs.length, 1);
  assert.ok(r.calcs[0].edge > r.calcs[0].general, 'an off-by-one limit shows more on inputs aimed at the limit');
  process.env.LOOM_CAL_STORE = require('fs').mkdtempSync(require('path').join(require('os').tmpdir(), 'cs-'));
  assert.equal(store.load('R4 text', 'edge'), null);
  assert.ok(store.save('R4 text', 'edge', { src: edge }));
  assert.equal(store.load('R4 text', 'edge').src, edge);
  assert.equal(store.load('R4 changed text', 'edge'), null);
  delete process.env.LOOM_CAL_STORE;
});
