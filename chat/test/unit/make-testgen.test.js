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
