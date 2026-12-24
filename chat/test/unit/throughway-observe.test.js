'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { createObserver } = require('../../src/main/throughway/observe');
const { strictPair } = require('../../src/main/throughway/contract');
const { hashFile } = require('../../src/main/throughway/paths');

test('file digest comes from saved bytes and reverse lookup finds the invocation', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tw-obs-'));
  const job = path.join(dir, 'job');
  fs.mkdirSync(path.join(job, 'build', 'wordfreq', 'src'), { recursive: true });
  const file = path.join(job, 'build', 'wordfreq', 'src', 'wordfreq.py');
  fs.writeFileSync(file, 'print(1)\n');
  const observer = createObserver({ runDir: dir, runId: 'run1' });
  const inv = observer.nextInvocation();
  observer.fileWritten({ root: job, abs: file, invocation: inv, epoch: 'wordfreq', occurrence: 'Build/card:wordfreq/06' });
  observer.close('finished');
  const { openExisting } = require('../../src/main/throughway/observe');
  const opened = openExisting(dir, 'run1');
  const snap = opened.snapshot();
  const digest = crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  assert.equal(hashFile(file).digest, digest);
  const row = snap.files.find((f) => f.path === 'build/wordfreq/src/wordfreq.py');
  assert.equal(row.digest, digest);
  assert.equal(row.invocation, inv);
  const reverse = snap.bindings.filter((b) => b.invocation === inv);
  assert.equal(reverse.length, 1);
  assert.equal(snap.route_label, 'Route unverified');
  opened.close();
});

test('negative control: changing only attempt breaks pairing', () => {
  const a = { workspace: 'demo', run: 'wf', epoch: 'wordfreq', seq: '12', event_id: 'id12', kind: 'route.produced', producer: 'writer', occurrence: 'case1', attempt: 1, route: 'R012', source_revision: 'r1', rail_revision: '268f0c4', parents: [] };
  const b = { ...a, seq: '15', event_id: 'id15', kind: 'route.received', producer: 'reader', parents: [a.event_id] };
  assert.equal(strictPair(a, b), true);
  assert.equal(strictPair(a, { ...b, attempt: 2 }), false);
});

test('viewer exception path does not throw from observer close', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tw-obs-'));
  const observer = createObserver({ runDir: dir, runId: 'run2' });
  assert.doesNotThrow(() => observer.close('stopped'));
  assert.doesNotThrow(() => observer.close('stopped'));
});
