// Runs started from the window: one at a time, each with its own folder, state and report.
// A saved frontier key is opened only here, held in memory, and handed to the job; everything that leaves
// this module passes redact().
const fs = require('fs');
const path = require('path');
const registry = require('../../core/registry');
require('../providers'); // registers the bundled providers
const engineLock = require('./engine-lock.json');
const { redact } = require('./redact');
const { view } = require('./runview');
const { createObserver } = require('../throughway/observe');

const { admit } = require('./admission');

function createRuns({ store, deliveryFor = (project, file) => store.workshopDelivery?.(project, file), keys, dataDir, emit = () => {}, runEngineJob = require('./job').modes.engine, now = Date.now, observerFactory = createObserver }) {
  const runs = new Map();
  const observers = new Map();
  const secrets = new Map(); // run id -> [key], memory only
  const engineDir = path.join(dataDir, 'engine');
  const runsDir = path.join(dataDir, 'runs');
  let active = null;
  let n = 0;

  const enginePresent = () => fs.existsSync(path.join(engineDir, 'chiron', ...engineLock.root.split('/'), 'scripts', 'dispatch.py')) && fs.existsSync(path.join(engineDir, 'pkg'));
  const clean = (id, v) => redact(v, secrets.get(id) || []);
  const save = (s) => {
    try { fs.mkdirSync(path.join(runsDir, s.id), { recursive: true }); fs.writeFileSync(path.join(runsDir, s.id, 'state.json'), JSON.stringify(clean(s.id, s), null, 2)); } catch { /* the state is still held in memory */ }
  };
  const tell = (s, e) => { try { emit(clean(s.id, { kind: 'run', runId: s.id, ...e })); } catch { /* a viewer must not stop a run */ } };

  function connectionFor(m) {
    const p = registry.get('provider', m.provider);
    if (!p) throw new Error('unknown provider ' + m.provider);
    if (p.resolve) { // a local server: the job asks it which model is loaded
      const flavor = /:11434\b/.test(m.base_url || '') ? 'ollama' : 'lmstudio';
      return { local: true, flavor, baseUrl: m.base_url || 'http://127.0.0.1:1234/v1' };
    }
    if (!m.key_blob && p.keyRequired !== false) throw new Error('This model needs its key saved in Settings');
    return { local: false, provider: m.provider, model: m.model, baseUrl: m.base_url, blob: m.key_blob };
  }

  async function start({ projectId, fileId, modelId, approveDownload = false }) {
    if (active) throw new Error('a run is already running');
    const file = store.projectFiles(projectId).find((f) => f.id === fileId);
    if (!file || !/\.md$/i.test(file.name)) throw new Error('choose a spec file (.md) from the project');
    const delivery = deliveryFor(projectId, fileId);
    const admission = { ...admit(file.text, delivery), projectId, fileId };
    const m = modelId === undefined || modelId === null ? store.defaultModel() : store.getModel(modelId);
    if (!m) throw new Error('no model chosen');
    const c = connectionFor(m);
    if (!enginePresent() && approveDownload !== true) throw new Error('needs approval: the engine is downloaded from raw.githubusercontent.com, hash-checked against the pinned list');
    let conn;
    if (!c.local) {
      const key = c.blob ? await keys.open(Buffer.from(c.blob)) : '';
      conn = { provider: c.provider, model: c.model, baseUrl: c.baseUrl, key };
    }
    const id = now().toString(36) + '-' + (n++).toString(36);
    secrets.set(id, conn && conn.key ? [conn.key] : []);
    const dir = path.join(runsDir, id);
    fs.mkdirSync(dir, { recursive: true });
    const specPath = path.join(dir, 'spec.md');
    fs.writeFileSync(specPath, file.text);
    let observer = null;
    try {
      observer = observerFactory({ runDir: dir, runId: id, workspace: 'loom', pins: { rail_revision: '268f0c4', engine: engineLock.commit }, now });
      observers.set(id, observer);
    } catch { observer = null; }
    // Replay only committed ancestry for this delivery. Observer loss is non-fatal.
    try {
      for (const step of delivery?.lineage || []) {
        observer?.emit?.('workshop.step', {
          event_id: id + ':workshop:' + step.occurrence + ':' + step.index,
          producer:'loom-workshop', source_revision:step.revision, occurrence:step.occurrence,
          position:step.use, payload:step
        });
      }
    } catch { /* optional observation */ }
    const job = { mode: 'engine', admission, specPath, jobDir: path.join(dir, 'job'), engineDir, box: process.env.VIA_BOX === 'none' ? 'none' : process.platform === 'win32' ? 'wsl' : 'mac',
      baseUrl: c.baseUrl, maxCalls: 60, approveHosts: ['raw.githubusercontent.com'], preflight: !conn, ...(c.local ? { flavor: c.flavor } : { contextLength: null }) };
    if (process.env.VIA_PYTHON) job.python = process.env.VIA_PYTHON;
    fs.writeFileSync(path.join(dir, 'job.json'), JSON.stringify(job, null, 2));
    const s = { id, projectId, fileId, specDigest: admission.digest, revision: admission.revision, specName: file.name, modelId: m.id, status: 'running', startedMs: now(), endedMs: null, positions: [], notFilled: [], error: null, enginePid: null, userStopped: false, report: null };
    runs.set(id, s);
    active = { id, eng: null };
    save(s);
    tell(s, { event: 'start' });
    const deps = {
      ...(conn ? { conn } : {}),
      observer,
      onPosition: (p) => {
        const i = s.positions.findIndex((x) => x.code === p.code && x.outcome === 'working');
        if (i >= 0) s.positions[i] = { ...p }; else s.positions.push({ ...p });
        if (p.by === 'nobody' && !s.notFilled.includes(p.code)) s.notFilled.push(p.code);
        save(s);
        tell(s, { event: 'position', position: p });
      },
      onEngine: (eng) => { active.eng = eng; s.enginePid = eng.child ? eng.child.pid : null; save(s); if (s.userStopped) eng.stop(); },
    };
    Promise.resolve().then(() => runEngineJob(job, deps)).then((result) => finish(s, result), (e) => finish(s, { error: String(e && e.message || e) }));
    return { id };
  }

  function finish(s, result) {
    const r = result && typeof result === 'object' ? result : {};
    const unfilled = s.notFilled.length > 0 || /is not filled yet/.test(r.error || '');
    const heldByEngine = !!(r.engine_result && typeof r.engine_result === 'object' && r.engine_result.held);
    if (r.status === 'held' || unfilled || (heldByEngine && !s.userStopped)) s.status = 'held';
    else if (s.userStopped || (r.stopped && !r.error)) s.status = 'stopped';
    else if (r.error || r.exit > 0 || !(r.engine_result && typeof r.engine_result === 'object')) s.status = 'failed';
    else s.status = 'finished';
    if (s.userStopped && s.status !== 'held') { r.stopped = true; r.error = null; } // the engine's own "stopped by the user" is the stop, not a failure
    s.endedMs = now();
    s.error = r.error ? String(r.error) : null;
    s.report = view(r, s.positions.length ? s.positions : r.positions);
    save(s);
    try { fs.writeFileSync(path.join(runsDir, s.id, 'report.json'), JSON.stringify(clean(s.id, s.report), null, 2)); } catch { /* kept in memory */ }
    if (active && active.id === s.id) active = null;
    const observer = observers.get(s.id);
    if (observer) {
      try { observer.close(s.status); } catch { /* a viewer or journal must not change the run outcome */ }
    }
    tell(s, { event: 'end', status: s.status });
  }

  function stop(id) {
    const s = runs.get(id);
    if (!s) throw new Error('no such run');
    if (s.status !== 'running') return get(id);
    s.userStopped = true;
    if (active && active.eng) active.eng.stop();
    return get(id);
  }
  const get = (id) => { const s = runs.get(id); if (!s) throw new Error('no such run'); return clean(id, { ...s, userStopped: undefined }); };
  const list = (projectId) => [...runs.values()].filter((s) => s.projectId === projectId).sort((a, b) => b.startedMs - a.startedMs || b.id.localeCompare(a.id)).map((s) => get(s.id));
  const engineStatus = () => ({ present: enginePresent(), pinned: engineLock.commit, host: 'raw.githubusercontent.com' });

  const observerOf = (id) => observers.get(id) || null;
  const lastRunId = () => {
    const rows = [...runs.values()].sort((a, b) => b.startedMs - a.startedMs || b.id.localeCompare(a.id));
    return rows[0] ? rows[0].id : null;
  };

  return { start, stop, get, list, engineStatus, observerOf, lastRunId, runsDir: () => runsDir };
}

module.exports = { createRuns };
