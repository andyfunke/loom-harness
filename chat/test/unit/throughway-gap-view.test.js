'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createObserver, openExisting } = require('../../src/main/throughway/observe');
const { project } = require('../../src/main/throughway/project');
const { exportRecording, importRecording } = require('../../src/main/throughway/recording');

const ev = (seq, kind, extra = {}) => ({
  workspace: 'loom', run: 'r1', seq: String(seq), event_id: `r1:${seq}`, kind, producer: 'loom-host',
  clock_domain: 'host', monotonic_ns: String(seq), observed_at: seq, parents: [], protocol: 'throughway.observation/v1', ...extra,
});
const journal = (events) => ({ run: 'r1', head: String(events.length), status: 'finished', events, issues: [], complete: true, coverage: 'complete' });

test('a run with no recorded gap stays complete', () => {
  const snap = project(journal([ev(1, 'run.started'), ev(2, 'run.ended')]));
  assert.deepEqual(snap.gaps, []);
  assert.equal(snap.coverage, 'complete');
  assert.equal(snap.complete, true);
});

test('a recorded integrity gap is shown as a gap and the run is not complete', () => {
  const snap = project(journal([ev(1, 'run.started'), ev(2, 'integrity.gap'), ev(3, 'run.ended')]));
  assert.equal(snap.gaps.length, 1);
  assert.equal(snap.gaps[0].kind, 'integrity.gap');
  assert.equal(snap.gaps[0].event_id, 'r1:2');
  assert.equal(snap.coverage, 'degraded');
  assert.equal(snap.complete, false);
});

test('each recorded integrity gap counts once, next to any missing sequence', () => {
  const snap = project(journal([ev(1, 'run.started'), ev(2, 'integrity.gap'), ev(3, 'integrity.gap'), ev(4, 'run.ended')]));
  assert.equal(snap.gaps.length, 2);
});

test('the gap survives saving and reopening a recording', () => {
  const events = [ev(1, 'run.started'), ev(2, 'integrity.gap'), ev(3, 'run.ended')];
  const snap = project(journal(events));
  const text = exportRecording({ manifest: { run: 'r1' }, checkpoint: snap, state: { status: 'finished' }, events, files: [], bindings: [], gaps: snap.gaps });
  const back = importRecording(text);
  assert.equal(back.gaps.length, 1);
  assert.equal(back.checkpoint.coverage, 'degraded');
  assert.equal(back.checkpoint.complete, false);
});

test('a gap written by the observer reaches the viewer snapshot', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tw-gapview-'));
  fs.mkdirSync(path.join(dir, 'job'));
  const observer = createObserver({ runDir: dir, runId: 'gv1' });
  observer.fileWritten({ root: path.join(dir, 'job'), abs: path.join(dir, 'job', 'missing.py'), invocation: observer.nextInvocation() });
  observer.close('finished');
  const snap = openExisting(dir, 'gv1').snapshot();
  assert.equal(snap.gaps.length, 1);
  assert.equal(snap.coverage, 'degraded');
  assert.equal(snap.complete, false);
});
