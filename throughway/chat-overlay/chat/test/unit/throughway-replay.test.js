'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { exportRecording, importRecording } = require('../../src/main/throughway/recording');

const sample = {
  manifest: { protocol: 'throughway.observation/v1', run: 'r1', revision: '268f0c4' },
  checkpoint: { run: 'r1', head: '2', displayed: '2', files: [{ path: 'build/wordfreq/src/wordfreq.py', digest: 'abc', invocation: 'inv1' }], bindings: [{ path: 'build/wordfreq/src/wordfreq.py', invocation: 'inv1' }], gaps: [], status: 'finished' },
  state: { status: 'finished' },
  events: [
    { workspace: 'loom', run: 'r1', seq: '1', event_id: 'e1', kind: 'run.started', producer: 'loom-runs', clock_domain: 'host', monotonic_ns: '1', observed_at: 1, parents: [] },
    { workspace: 'loom', run: 'r1', seq: '2', event_id: 'e2', kind: 'file.written', producer: 'inv1', clock_domain: 'host', monotonic_ns: '2', observed_at: 2, parents: [], path: 'build/wordfreq/src/wordfreq.py', digest: 'abc', invocation: 'inv1' },
  ],
  files: [{ path: 'build/wordfreq/src/wordfreq.py', digest: 'abc', invocation: 'inv1' }],
  bindings: [{ path: 'build/wordfreq/src/wordfreq.py', invocation: 'inv1' }],
  gaps: [],
  view: { universe: 'artifact' },
};

test('recording round trip preserves ids, digests and links', () => {
  const text = exportRecording(sample);
  const opened = importRecording(text);
  assert.deepEqual(opened.events.map((e) => e.event_id), ['e1', 'e2']);
  assert.equal(opened.files[0].digest, 'abc');
  assert.equal(opened.bindings[0].invocation, 'inv1');
  assert.equal(opened.schema, 'throughway.recording/v1');
});

test('tampering one byte is rejected', () => {
  const text = exportRecording(sample);
  const tampered = text.replace('abc', 'abd');
  assert.notEqual(tampered, text);
  assert.throws(() => importRecording(tampered), /digest|malformed|unsupported/);
});

test('unsafe path and incomplete capture stay rejected or partial', () => {
  assert.throws(() => importRecording('{"schema":"nope"}'), /unsupported|digest|malformed/);
  const partial = exportRecording({ ...sample, state: { status: 'running' } });
  const opened = importRecording(partial);
  assert.equal(opened.state.partial, true);
});
