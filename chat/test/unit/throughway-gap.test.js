'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { DatabaseSync } = require('node:sqlite');
const { createObserver } = require('../../src/main/throughway/observe');

const open = (run) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tw-gap-'));
  const job = path.join(dir, 'job');
  fs.mkdirSync(job);
  return { dir, job, observer: createObserver({ runDir: dir, runId: run }), run };
};
const gapsIn = (dir) => {
  const db = new DatabaseSync(path.join(dir, 'throughway.sqlite'), { readOnly: true });
  try { return db.prepare('select body from events').all().map((r) => JSON.parse(r.body)).filter((e) => e.kind === 'integrity.gap').length; } finally { db.close(); }
};

test('a file that cannot be hashed after it was written is recorded as one gap', () => {
  const t = open('gapA');
  const out = t.observer.fileWritten({ root: t.job, abs: path.join(t.job, 'missing.py'), invocation: t.observer.nextInvocation() });
  assert.equal(out, null);
  t.observer.close('finished');
  assert.equal(gapsIn(t.dir), 1);
});

test('a verified check on a file that cannot be hashed is recorded as one gap', () => {
  const t = open('gapB');
  t.observer.fileChecked({ root: t.job, abs: path.join(t.job, 'missing.py'), invocation: t.observer.nextInvocation(), verified: true });
  t.observer.close('finished');
  assert.equal(gapsIn(t.dir), 1);
});

test('an unverified listing of a missing file is not a gap and not a digest', () => {
  const t = open('gapC');
  const file = path.join(t.job, 'a.py');
  fs.writeFileSync(file, 'x=1\n');
  t.observer.fileChecked({ root: t.job, abs: file, invocation: t.observer.nextInvocation(), verified: false });
  t.observer.close('finished');
  assert.equal(gapsIn(t.dir), 0);
});

test('an unobserved tool path is recorded as a gap', () => {
  const t = open('gapD');
  t.observer.gap('tools');
  t.observer.close('finished');
  assert.equal(gapsIn(t.dir), 1);
});
