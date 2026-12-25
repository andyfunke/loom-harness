'use strict';

const { createBuffer, strictPair, canonical } = require('./contract');

const PROTOCOL = 'throughway.observation/v1';
const RAIL = '268f0c4';
const RAIL_SHA = 'a3444dae25a8f0b61fd947dba6458b9434f09afd0c2354c831e14748672f206b';

function rates(events, nowMs) {
  const windowStart = nowMs - 1000;
  const domains = new Map();
  for (const event of events) {
    const domain = event.clock_domain || 'host';
    const t = Number(event.observed_at);
    if (!Number.isFinite(t) || t < windowStart || t > nowMs) continue;
    const row = domains.get(domain) || { events: 0, files: 0 };
    row.events += 1;
    if (event.kind === 'file.written' || event.kind === 'file.removed') row.files += 1;
    domains.set(domain, row);
  }
  return [...domains.entries()].map(([clock_domain, row]) => ({
    clock_domain,
    events_per_s: row.events,
    file_effects_per_s: row.files,
  }));
}

function fileKey(event) {
  return [event.workspace, event.run, event.epoch, event.path].join('\0');
}

function project(journalSnap, { lag = 2, idleMs = 100, nowMs = Date.now(), grant = 'local', cursor = '0', runId, grantRun } = {}) {
  if (grantRun && runId && grantRun !== runId) {
    const err = new Error('cursor from another run');
    err.code = 'CURSOR_RUN';
    throw err;
  }
  if (grantRun && journalSnap.run !== grantRun) {
    const err = new Error('cursor from another grant');
    err.code = 'CURSOR_GRANT';
    throw err;
  }
  const visible = [];
  const replay = createBuffer({ lag, idleMs });
  for (const event of journalSnap.events) visible.push(...replay.push(event, Number(event.observed_at) || 0));
  if (journalSnap.status !== 'running') visible.push(...replay.end(journalSnap.head));
  else visible.push(...replay.tick(nowMs));

  const files = new Map();
  const bindings = [];
  const produced = [];
  const received = [];
  for (const event of visible) {
    if (event.kind === 'file.written' && event.path && event.digest) {
      const key = fileKey(event);
      const prior = files.get(key);
      const same = prior && prior.digest === event.digest;
      files.set(key, {
        workspace: event.workspace,
        run: event.run,
        epoch: event.epoch,
        path: event.path,
        digest: event.digest,
        generation: same ? prior.generation : (prior ? prior.generation + 1 : 1),
        invocation: event.invocation || null,
        producer: event.invocation ? event.producer : null,
      });
      if (event.invocation) bindings.push({ path: event.path, digest: event.digest, invocation: event.invocation, route: 'unverified' });
    }
    if (event.kind === 'file.removed' && event.path) files.delete(fileKey(event));
    if (event.kind === 'route.produced') produced.push(event);
    if (event.kind === 'route.received') received.push(event);
  }

  const pairs = [];
  for (const left of produced) {
    for (const right of received) {
      if (strictPair(left, right)) pairs.push({ route: left.route, produced: left.event_id, received: right.event_id });
    }
  }

  const displayed = visible.length ? visible[visible.length - 1].seq : '0';
  const after = visible.filter((e) => {
    if (!cursor || cursor === '0') return true;
    try { return require('./contract').cmpSeq(e.seq, cursor) > 0; } catch { return false; }
  }).slice(0, 256);

  const issues = [...(journalSnap.issues || [])];
  // A recorded integrity.gap is a place the observer could not see. It is shown as a gap and the run is not complete.
  const integrity = visible
    .filter((e) => e.kind === 'integrity.gap')
    .map((e) => ({ kind: 'integrity.gap', event_id: e.event_id, seq: e.seq, producer: e.producer }));
  const gaps = [...replay.missing(), ...integrity];
  const journalCoverage = journalSnap.coverage || (journalSnap.complete === false ? 'degraded' : 'complete');
  const coverage = integrity.length && journalCoverage === 'complete' ? 'degraded' : journalCoverage;

  const construction = {
    schema: 'chiron.atlas.snapshot/v1',
    captured_at: new Date(nowMs).toISOString(),
    sources: [{ kind: 'throughway', protocol: PROTOCOL, run: journalSnap.run }],
    records: pairs.map((p) => ({ kind: 'atlas.route', route: p.route, record: p })),
    issues: pairs.length ? [] : [{ kind: 'route-unverified', detail: 'Route unverified' }],
  };
  for (const event of visible) {
    if (event.kind==='workshop.step' && event.run===journalSnap.run && event.payload?.revision===event.source_revision) {
      const {revision, parent, occurrence, index, use, status, ms, input, output}=event.payload||{};
      if (revision && use) construction.records.push({source:'throughway',location:event.event_id,
        record:{kind:event.kind,run_id:event.run,revision,parent,occurrence,index,use,status,ms,input,output}});
    }
    if (!['healing.fire','healing.read'].includes(event.kind) || event.run !== journalSnap.run) continue;
    const p = event.payload;
    if (!p || typeof p !== 'object' || Array.isArray(p) || (p.run_id && p.run_id !== event.run)) {
      construction.issues.push({kind:'unbound-healing',event_id:event.event_id});
      continue;
    }
    construction.records.push({source:'throughway',location:event.seq,run:event.run,kind:event.kind,
      record:{...p,kind:event.kind,run_id:event.run}});
  }
  const artifact = {
    schema: 'chiron.atlas.snapshot/v1',
    captured_at: new Date(nowMs).toISOString(),
    sources: [{ kind: 'throughway-artifact', run: journalSnap.run }],
    records: [...files.values()].map((f) => ({ kind: 'artifact.file', run: f.run, workspace: f.workspace, epoch: f.epoch, path: f.path, digest: f.digest, generation: f.generation, invocation: f.invocation })),
    issues: files.size ? [] : [{ kind: 'empty', detail: 'No generated files' }],
  };

  return {
    protocol: PROTOCOL,
    run: journalSnap.run,
    revision: RAIL,
    rail_digest: RAIL_SHA,
    capabilities: ['observe', 'replay'],
    expiry: null,
    head: journalSnap.head,
    displayed,
    status: journalSnap.status,
    coverage,
    complete: journalSnap.complete !== false && integrity.length === 0 && issues.every((i) => i.kind !== 'conflict'),
    construction,
    artifact,
    tree: [...files.values()].map((f) => f.path).sort(),
    files: [...files.values()],
    bindings,
    pairs,
    gaps,
    issues,
    rates: rates(visible, nowMs),
    backlog: Math.max(0, Number(BigInt(journalSnap.head || '0') - BigInt(displayed || '0'))),
    observe: after,
    route_label: pairs.length ? 'paired' : 'Route unverified',
    canonical: canonical({ head: journalSnap.head, displayed, files: [...files.values()] }),
  };
}

function manifest(journalSnap, { expiry, grant } = {}) {
  return {
    protocol: PROTOCOL,
    run: journalSnap.run,
    revision: RAIL,
    rail_digest: RAIL_SHA,
    capabilities: ['observe', 'replay'],
    expiry: expiry || null,
    grant: grant || null,
  };
}

module.exports = { project, manifest, PROTOCOL, RAIL, RAIL_SHA };
