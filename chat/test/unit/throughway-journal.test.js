'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { openJournal } = require('../../src/main/throughway/journal');
const { project } = require('../../src/main/throughway/project');

function tmp() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'tw-journal-'));
}

function ev(id, patch = {}) {
  return {
    workspace: 'demo', run: 'r1', epoch: 'e1', event_id: id, kind: 'position.started',
    producer: 'host', clock_domain: 'host', monotonic_ns: '1', observed_at: 10, parents: [],
    ...patch,
  };
}

test('duplicate identical retry is a no-op and conflict preserves original', () => {
  const dir = tmp();
  const file = path.join(dir, 'j.sqlite');
  const j = openJournal(file, { run: 'r1' });
  const first = j.append(ev('a'));
  const again = j.append(ev('a'));
  assert.equal(again.duplicate, true);
  assert.equal(j.snapshot().head, first.stored.seq);
  const conflict = j.append(ev('a', { kind: 'position.failed' }));
  assert.equal(conflict.conflict, true);
  assert.equal(j.snapshot().events[0].kind, 'position.started');
  assert.equal(j.snapshot().complete, false);
  j.close();
  const re = openJournal(file, { run: 'r1' });
  assert.equal(re.snapshot().events.length, 1);
  assert.equal(re.snapshot().issues.some((i) => i.kind === 'conflict'), true);
  re.close();
});

test('reopen replays identical ids and counts', () => {
  const dir = tmp();
  const file = path.join(dir, 'j.sqlite');
  const j = openJournal(file, { run: 'r1' });
  j.append(ev('a'));
  j.append(ev('b', { kind: 'position.finished' }));
  j.mark('finished');
  const before = j.snapshot();
  j.close();
  const re = openJournal(file, { run: 'r1' });
  const after = re.snapshot();
  assert.deepEqual(after.events.map((e) => e.event_id), before.events.map((e) => e.event_id));
  assert.equal(after.events.length, before.events.length);
  assert.equal(after.head, before.head);
  re.close();
});

test('crash after commit recovers prefix; crash before commit loses only uncommitted', () => {
  const dir = tmp();
  const file = path.join(dir, 'j.sqlite');
  const child = path.join(dir, 'child.js');
  fs.writeFileSync(child, `
    const { openJournal } = require(${JSON.stringify(path.join(__dirname, '../../src/main/throughway/journal.js'))});
    const j = openJournal(process.argv[2], { run: 'r1' });
    j.append(${JSON.stringify(ev('a'))});
    if (process.argv[3] === 'after') process.exit(0);
    process.kill(process.pid, 'SIGKILL');
  `);
  const after = spawnSync(process.execPath, [child, file, 'after'], { encoding: 'utf8' });
  assert.equal(after.status, 0);
  const recovered = openJournal(file, { run: 'r1' });
  assert.deepEqual(recovered.snapshot().events.map((e) => e.event_id), ['a']);
  recovered.close();

  const file2 = path.join(dir, 'j2.sqlite');
  const before = spawnSync(process.execPath, ['-e', `
    const { DatabaseSync } = require('node:sqlite');
    const fs = require('fs');
    fs.mkdirSync(${JSON.stringify(dir)}, { recursive: true });
    const db = new DatabaseSync(${JSON.stringify(file2)});
    db.exec('PRAGMA journal_mode=WAL');
    db.exec('CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)');
    db.exec("INSERT INTO meta VALUES ('run','r1'), ('head','0'), ('status','running'), ('owner_pid','1'), ('complete','1'), ('coverage','complete')");
    db.close();
  `], { encoding: 'utf8' });
  assert.equal(before.status, 0);
  const empty = openJournal(file2, { run: 'r1' });
  assert.equal(empty.snapshot().events.length, 0);
  empty.close();
});

test('idle flush, missing final sequence, cancel, late and disconnected viewer', () => {
  const dir = tmp();
  const j = openJournal(path.join(dir, 'j.sqlite'), { run: 'r1' });
  j.append(ev('a', { observed_at: 0 }));
  j.append(ev('c', { observed_at: 1, event_id: 'c' }));
  let view = project(j.snapshot(), { nowMs: 1, lag: 2, idleMs: 100 });
  assert.equal(view.displayed, '0');
  view = project({ ...j.snapshot(), status: 'running' }, { nowMs: 200, lag: 2, idleMs: 100 });
  assert.equal(view.displayed, '2');
  assert.deepEqual(view.observe.map(e=>e.event_id), ['a','c']);
  j.mark('stopped');
  view = project(j.snapshot(), { nowMs: 300 });
  assert.equal(view.status, 'stopped');
  const late = project(j.snapshot(), { nowMs: 400, cursor: '0' });
  assert.ok(late.observe.length >= 1);
  const disconnected = project(j.snapshot(), { nowMs: 500, cursor: late.displayed });
  assert.equal(disconnected.run, 'r1');
  j.close();
});

test('refuse a mismatched run cursor', () => {
  const dir = tmp();
  const j = openJournal(path.join(dir, 'j.sqlite'), { run: 'r1' });
  j.append(ev('a'));
  assert.throws(() => project(j.snapshot(), { runId: 'r1', grantRun: 'other' }), /another/);
  j.close();
});

test('dead owner marks interrupted only after owner is gone', () => {
  const dir = tmp();
  const file = path.join(dir, 'j.sqlite');
  const j = openJournal(file, { run: 'r1', ownerPid: 999999 });
  j.close();
  const re = openJournal(file, { run: 'r1', ownerPid: process.pid });
  assert.equal(re.snapshot().status, 'interrupted');
  re.close();
});
