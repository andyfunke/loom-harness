'use strict';

const fs = require('fs');
const path = require('path');
const { DatabaseSync } = require('node:sqlite');
const { canonical, seqValue } = require('./contract');

const MAX_OUT_OF_ORDER = 4096;

function ownerAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try { process.kill(pid, 0); return true; } catch { return false; }
}

function openJournal(file, { run, ownerPid = process.pid, now = () => process.hrtime.bigint() } = {}) {
  if (!run) throw new Error('run required');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const db = new DatabaseSync(file);
  db.exec('PRAGMA journal_mode = WAL');
  db.exec('PRAGMA synchronous = FULL');
  db.exec(`
    CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events (
      run TEXT NOT NULL,
      seq TEXT NOT NULL,
      seq_key TEXT NOT NULL,
      event_id TEXT NOT NULL,
      canonical TEXT NOT NULL,
      body TEXT NOT NULL,
      PRIMARY KEY (run, seq),
      UNIQUE (run, event_id)
    );
    CREATE TABLE IF NOT EXISTS issues (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      run TEXT NOT NULL,
      kind TEXT NOT NULL,
      event_id TEXT,
      detail TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS cursors (
      run TEXT NOT NULL,
      grant_id TEXT NOT NULL,
      applied TEXT NOT NULL,
      PRIMARY KEY (run, grant_id)
    );
  `);

  const getMeta = db.prepare('SELECT v FROM meta WHERE k = ?');
  const setMeta = db.prepare('INSERT INTO meta(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v');
  const insertEvent = db.prepare('INSERT INTO events(run, seq, seq_key, event_id, canonical, body) VALUES (?, ?, ?, ?, ?, ?)');
  const byId = db.prepare('SELECT seq, canonical, body FROM events WHERE run = ? AND event_id = ?');
  const bySeq = db.prepare('SELECT event_id, canonical, body FROM events WHERE run = ? AND seq = ?');
  const allEvents = db.prepare('SELECT seq, event_id, body FROM events WHERE run = ?');
  const issueInsert = db.prepare('INSERT INTO issues(run, kind, event_id, detail) VALUES (?, ?, ?, ?)');
  const issueList = db.prepare('SELECT kind, event_id, detail FROM issues WHERE run = ? ORDER BY id');
  const cursorGet = db.prepare('SELECT applied FROM cursors WHERE run = ? AND grant_id = ?');
  const cursorSet = db.prepare('INSERT INTO cursors(run, grant_id, applied) VALUES (?, ?, ?) ON CONFLICT(run, grant_id) DO UPDATE SET applied = excluded.applied');

  const meta = (k, fallback = null) => {
    const row = getMeta.get(k);
    return row ? row.v : fallback;
  };

  if (!meta('run')) {
    setMeta.run('run', run);
    setMeta.run('head', '0');
    setMeta.run('status', 'running');
    setMeta.run('owner_pid', String(ownerPid));
    setMeta.run('complete', '1');
    setMeta.run('coverage', 'complete');
  } else if (meta('run') !== run) {
    db.close();
    throw new Error('journal belongs to another run');
  }

  function pad(seq) {
    return seq.padStart(32, '0');
  }

  function events() {
    return allEvents.all(run).map((row) => JSON.parse(row.body)).sort((a, b) => {
      const left = seqValue(a.seq);
      const right = seqValue(b.seq);
      return left < right ? -1 : left > right ? 1 : 0;
    });
  }

  function recover() {
    const status = meta('status');
    const owner = Number(meta('owner_pid'));
    if (status === 'running' && owner !== ownerPid && !ownerAlive(owner)) {
      setMeta.run('status', 'interrupted');
      setMeta.run('complete', '0');
      setMeta.run('coverage', 'degraded');
      issueInsert.run(run, 'interrupted', null, 'owner process is gone');
    }
    setMeta.run('owner_pid', String(ownerPid));
    return snapshot();
  }

  function snapshot() {
    return {
      run,
      head: meta('head', '0'),
      status: meta('status', 'running'),
      complete: meta('complete', '1') === '1',
      coverage: meta('coverage', 'complete'),
      events: events(),
      issues: issueList.all(run),
    };
  }

  function append(event) {
    const started = now();
    if (!event || typeof event !== 'object') throw new Error('invalid event');
    if (typeof event.event_id !== 'string' || !/\S/.test(event.event_id)) throw new Error('missing identity');
    const bodyCanon = canonical({ ...event, seq: undefined, run });
    db.exec('BEGIN IMMEDIATE');
    try {
      const existing = byId.get(run, event.event_id);
      if (existing) {
        const prior = JSON.parse(existing.body);
        const priorCanon = canonical({ ...prior, seq: undefined, run });
        if (priorCanon === bodyCanon || existing.canonical === canonical(prior)) {
          if (canonical({ ...prior, seq: undefined }) === canonical({ ...event, seq: undefined })) {
            db.exec('COMMIT');
            return { stored: prior, duplicate: true, conflict: false, latencyNs: String(now() - started) };
          }
        }
        if (canonical({ ...prior, seq: undefined }) === canonical({ ...event, seq: undefined })) {
          db.exec('COMMIT');
          return { stored: prior, duplicate: true, conflict: false, latencyNs: String(now() - started) };
        }
        issueInsert.run(run, 'conflict', event.event_id, 'conflicting reuse of event id');
        setMeta.run('complete', '0');
        setMeta.run('coverage', 'degraded');
        db.exec('COMMIT');
        return { stored: prior, duplicate: false, conflict: true, latencyNs: String(now() - started) };
      }
      const next = String(seqValue(meta('head', '0') === '0' ? '1' : String(seqValue(meta('head', '0')) + 1n)));
      if (event.seq && event.seq !== next) {
        const pending = events().filter((e) => seqValue(e.seq) > seqValue(meta('head', '0'))).length;
        if (pending > MAX_OUT_OF_ORDER) {
          db.exec('COMMIT');
          const err = new Error('out-of-order bound exceeded');
          err.resnapshot = true;
          throw err;
        }
      }
      const stored = { ...event, run, seq: next };
      insertEvent.run(run, next, pad(next), event.event_id, canonical(stored), JSON.stringify(stored));
      setMeta.run('head', next);
      db.exec('COMMIT');
      return { stored, duplicate: false, conflict: false, latencyNs: String(now() - started) };
    } catch (err) {
      try { db.exec('ROLLBACK'); } catch { /* already closed or committed */ }
      throw err;
    }
  }

  function setCursor(grantId, applied) {
    cursorSet.run(run, grantId, applied);
  }

  function getCursor(grantId) {
    const row = cursorGet.get(run, grantId);
    return row ? row.applied : '0';
  }

  function mark(status) {
    setMeta.run('status', status);
    if (status !== 'finished') {
      if (status === 'interrupted' || status === 'failed') setMeta.run('coverage', meta('coverage') === 'complete' ? 'complete' : meta('coverage'));
    }
  }

  function degrade(reason) {
    setMeta.run('complete', '0');
    setMeta.run('coverage', 'degraded');
    issueInsert.run(run, 'degraded', null, String(reason).slice(0, 200));
  }

  function close() {
    db.close();
  }

  recover();
  return { append, snapshot, events, setCursor, getCursor, mark, degrade, close, recover, file };
}

module.exports = { openJournal, ownerAlive, MAX_OUT_OF_ORDER };
