'use strict';

const fs = require('fs');
const path = require('path');
const { openJournal } = require('./journal');
const { project, manifest, PROTOCOL } = require('./project');
const { hashFile, logicalPath } = require('./paths');

function createObserver({ runDir, runId, workspace = 'loom', pins = {}, now = Date.now, mono = () => process.hrtime.bigint() }) {
  const dbFile = path.join(runDir, 'throughway.sqlite');
  let journal;
  let closed = false;
  let invocation = 0;
  const started = now();
  try {
    journal = openJournal(dbFile, { run: runId });
  } catch (err) {
    return degradedObserver(runId, err);
  }

  function emit(kind, fields = {}) {
    if (closed) return null;
    const event = {
      workspace,
      run: runId,
      event_id: fields.event_id || `${runId}:${kind}:${journal.snapshot().head}:${fields.invocation || invocation}:${fields.path || ''}`,
      kind,
      producer: fields.producer || 'loom-host',
      clock_domain: fields.clock_domain || 'host',
      monotonic_ns: String(fields.monotonic_ns || mono()),
      observed_at: fields.observed_at ?? now(),
      parents: fields.parents || [],
      protocol: PROTOCOL,
      ...pins,
    };
    for (const key of ['epoch', 'occurrence', 'attempt', 'position', 'ticket', 'source_revision', 'invocation', 'path', 'digest', 'generation', 'ending', 'route', 'rail_revision', 'payload']) {
      if (fields[key] !== undefined && fields[key] !== null && fields[key] !== '') event[key] = fields[key];
    }
    try {
      return journal.append(event);
    } catch (err) {
      try { journal.degrade(err.message); } catch { /* coverage stays unknown */ }
      return { error: true };
    }
  }

  emit('run.started', { event_id: `${runId}:start`, producer: 'loom-runs' });

  return {
    dbFile,
    nextInvocation() {
      invocation += 1;
      return `${runId}:inv:${invocation}`;
    },
    emit,
    positionStarted(info, invocationId) {
      emit('position.started', {
        event_id: `${invocationId}:start`,
        invocation: invocationId,
        position: info.code,
        producer: 'loom-job',
        epoch: info.frame && info.frame.scope,
        occurrence: info.frame && info.frame.address,
        ticket: info.frame && info.frame.ticket,
        source_revision: info.frame && info.frame.revision,
      });
    },
    positionFinished(info, invocationId, outcome) {
      emit(outcome === 'answered' ? 'position.finished' : 'position.failed', {
        event_id: `${invocationId}:end`,
        invocation: invocationId,
        position: info.code,
        producer: 'loom-job',
        epoch: info.frame && info.frame.scope,
        occurrence: info.frame && info.frame.address,
        parents: [`${invocationId}:start`],
      });
    },
    fileWritten({ root, abs, invocation: inv, epoch, occurrence }) {
      try {
        const rel = path.relative(root, abs).split(path.sep).join('/');
        const safe = logicalPath(root, rel);
        const hashed = hashFile(abs);
        emit('file.written', {
          event_id: `${inv || runId}:file:${safe.logical}:${hashed.digest}`,
          path: safe.logical,
          digest: hashed.digest,
          invocation: inv,
          epoch,
          occurrence,
          producer: inv || 'loom-files',
        });
        return hashed;
      } catch (err) {
        emit('integrity.gap', { event_id: `${runId}:gap:${now()}`, producer: 'loom-files' });
        return null;
      }
    },
    fileChecked({ root, abs, invocation: inv, epoch, verified }) {
      try {
        const rel = path.relative(root, abs).split(path.sep).join('/');
        const safe = logicalPath(root, rel);
        const hashed = verified ? hashFile(abs) : { digest: undefined };
        emit('check.observed', {
          event_id: `${inv || runId}:check:${safe.logical}:${hashed.digest || 'unverified'}`,
          path: safe.logical,
          digest: hashed.digest,
          invocation: inv,
          epoch,
          producer: 'loom-check',
        });
      } catch {
        emit('integrity.gap', { event_id: `${runId}:checkgap:${now()}` });
      }
    },
    gap(reason) {
      emit('integrity.gap', { event_id: `${runId}:gap:${reason}:${now()}`, producer: 'loom-host' });
    },
    snapshot(opts) {
      return project(journal.snapshot(), { nowMs: now(), runId, ...opts });
    },
    manifest(opts) {
      return manifest(journal.snapshot(), opts);
    },
    close(status) {
      if (closed) return journal ? journal.snapshot() : null;
      const ending = ['finished', 'held', 'stopped', 'failed', 'interrupted'].includes(status) ? status : 'failed';
      emit('run.ended', { event_id: `${runId}:end`, ending, producer: 'loom-runs', observed_at: now() });
      closed = true;
      try { journal.mark(ending); } catch { /* keep runner outcome */ }
      return journal.snapshot();
    },
    started,
  };
}

function degradedObserver(runId, err) {
  return {
    degraded: true,
    emit() { return { error: true }; },
    nextInvocation() { return `${runId}:inv:0`; },
    positionStarted() {},
    positionFinished() {},
    fileWritten() { return null; },
    fileChecked() {},
    gap() {},
    snapshot() { return { run: runId, coverage: 'degraded', complete: false, issues: [{ kind: 'journal', detail: String(err.message || err) }] }; },
    manifest() { return { protocol: PROTOCOL, run: runId, capabilities: [] }; },
    close() { return null; },
  };
}

function openExisting(runDir, runId) {
  const dbFile = path.join(runDir, 'throughway.sqlite');
  if (!fs.existsSync(dbFile)) return null;
  const journal = openJournal(dbFile, { run: runId });
  return {
    snapshot: (opts) => project(journal.snapshot(), opts),
    manifest: (opts) => manifest(journal.snapshot(), opts),
    events: () => journal.snapshot().events,
    close: () => journal.close(),
    journal,
  };
}

module.exports = { createObserver, openExisting };
