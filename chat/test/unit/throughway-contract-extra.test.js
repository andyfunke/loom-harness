'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { createBuffer, strictPair, cmpSeq } = require('../../src/main/throughway/contract.js');

const event = (i, patch = {}) => ({ workspace: 'demo', run: 'wf', epoch: 'wordfreq', seq: String(i), event_id: 'id' + i, kind: 'position.started', ...patch });
const take = (batch) => batch.map((e) => e.seq);

test('missing identity fails closed', () => {
  const b = createBuffer({ lag: 0, idleMs: 100 });
  assert.throws(() => b.push({ ...event(1), event_id: '' }, 0), /identity/);
  const a = event(12, { kind: 'route.produced', producer: 'writer', occurrence: 'case1', attempt: 1, route: 'R012', source_revision: 'r1', rail_revision: '268f0c4', parents: [] });
  const r = { ...a, seq: '15', event_id: 'id15', kind: 'route.received', producer: 'reader', parents: [a.event_id] };
  assert.equal(strictPair({ ...a, workspace: undefined }, r), false);
  assert.equal(strictPair(a, { ...r, run: '' }), false);
});

test('numeric ordering above 2^53', () => {
  assert.equal(cmpSeq('9007199254740993', '9007199254740992'), 1);
  assert.equal(cmpSeq('9007199254740993', '9007199254740994'), -1);
  assert.equal(Number('9007199254740993') === Number('9007199254740992'), true);
  const b = createBuffer({ lag: 0, idleMs: 100 });
  assert.deepEqual(take(b.push(event(1), 0)), ['1']);
  const released = b.push({ ...event(1), seq: '9007199254740993', event_id: 'big' }, 1);
  assert.deepEqual(take(released), []);
  assert.deepEqual(b.missing(), [['2', '9007199254740992']]);
});

test('negative and zero sequence are rejected', () => {
  const b = createBuffer({ lag: 0, idleMs: 10 });
  assert.throws(() => b.push(event(1, { seq: '-1' }), 0), /sequence/);
  assert.throws(() => b.push(event(1, { seq: '0' }), 0), /sequence/);
  assert.throws(() => b.push(event(1, { seq: 1 }), 0), /sequence/);
});

test('timestamp drift does not invent order', () => {
  const b = createBuffer({ lag: 2, idleMs: 100 });
  assert.deepEqual(take(b.push(event(1), 50)), []);
  assert.deepEqual(take(b.push(event(2), 10)), []);
  assert.deepEqual(take(b.tick(20)), []);
  assert.deepEqual(take(b.end('2')), ['1', '2']);
});

test('empty stream releases nothing and reports no guessed gap', () => {
  const b = createBuffer({ lag: 2, idleMs: 100 });
  assert.deepEqual(b.tick(1000), []);
  assert.deepEqual(b.end(), []);
  assert.deepEqual(b.missing(), []);
});

test('strict pairing does not guess route or attempt', () => {
  const a = event(12, { kind: 'route.produced', producer: 'writer', occurrence: 'case1', route: 'R012', source_revision: 'r1', rail_revision: '268f0c4', parents: [] });
  const b = { ...a, seq: '15', event_id: 'id15', kind: 'route.received', producer: 'reader', parents: [a.event_id], attempt: 1 };
  assert.equal(strictPair(a, b), false);
  assert.equal(strictPair({ ...a, attempt: 1, route: undefined }, { ...b, route: undefined }), false);
});
