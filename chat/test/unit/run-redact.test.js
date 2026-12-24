const test = require('node:test');
const assert = require('node:assert/strict');
const { redact } = require('../../src/main/make/redact');

const KEY = 'sk-WIRE-TEST-NOT-A-REAL-KEY';
test('T-R1 a key and its second half are replaced in nested objects, arrays and error text', () => {
  const half = KEY.slice(Math.floor(KEY.length / 2));
  const out = redact({ a: `x ${KEY} y`, b: [`tail ${half}`, { c: String(new Error('bad ' + KEY)) }], n: 3, ok: 'plain text' }, [KEY]);
  const s = JSON.stringify(out);
  assert.ok(!s.includes(KEY) && !s.includes(half));
  assert.equal(out.ok, 'plain text');
  assert.equal(out.n, 3);
  assert.match(out.a, /\[key\]/);
});
test('an Error is turned to its message with the key removed, and an empty secret is ignored', () => {
  assert.equal(redact(new Error('no ' + KEY), [KEY]), 'Error: no [key]');
  assert.equal(redact('same', ['', null, undefined]), 'same');
});
