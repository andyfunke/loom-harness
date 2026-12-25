'use strict';

const path = require('path');
const fs = require('fs');
const { BrowserWindow, session, ipcMain, dialog } = require('electron');
const { openExisting } = require('./observe');
const { exportRecording, importRecording } = require('./recording');
const { project } = require('./project');

const GRANT_MS = 15 * 60 * 1000;

function createAtlasHost({ dataDir, runs, now = Date.now }) {
  let atlasWin = null;
  let grant = null;
  let replay = null;
  const atlasSession = session.fromPartition('throughway-atlas', { cache: false });

  function currentRunId() {
    return (grant && grant.runId) || (runs.lastRunId && runs.lastRunId()) || null;
  }

  function runDir(id) {
    return path.join(dataDir, 'runs', id);
  }

  function liveSnapshot(cursor = '0') {
    if (replay) return replay.checkpoint;
    const id = currentRunId();
    if (!id) return { status: 'none', files: [], bindings: [], gaps: [], route_label: 'Route unverified', head: '0', displayed: '0' };
    const observer = runs.observerOf && runs.observerOf(id);
    if (observer && observer.snapshot) {
      try { return observer.snapshot({ grant: grant && grant.id, grantRun: id, runId: id, cursor }); } catch { /* fall through to disk */ }
    }
    const existing = openExisting(runDir(id), id);
    if (!existing) return { run: id, status: 'unknown', files: [], bindings: [], gaps: [], route_label: 'Route unverified' };
    try { return existing.snapshot({ grantRun: id, runId: id, cursor }); }
    finally { existing.close(); }
  }

  function assertSender(event) {
    if (!atlasWin || atlasWin.isDestroyed()) throw new Error('no atlas window');
    if (event.sender !== atlasWin.webContents) throw new Error('untrusted sender');
    if (event.senderFrame && event.senderFrame !== atlasWin.webContents.mainFrame) throw new Error('untrusted frame');
    if (!grant || now() >= grant.expires) throw new Error('grant expired');
  }

  ipcMain.handle('throughway', async (event, method, arg) => {
    try {
      assertSender(event);
      if (method === 'manifest') {
        const snap = liveSnapshot();
        return { ok: true, data: { protocol: 'throughway.observation/v1', run: snap.run, revision: snap.revision, rail_digest: snap.rail_digest, capabilities: replay ? ['replay'] : ['observe'], expiry: grant.expires, permission: 'read-only', replay: !!replay } };
      }
      if (method === 'snapshot') return { ok: true, data: liveSnapshot() };
      if (method === 'observe') {
        const after = typeof arg === 'string' ? arg : '0';
        const { cmpSeq } = require('./contract');
        if (after !== '0') cmpSeq(after, after);
        const snap = liveSnapshot(after);
        const source = replay?.events?.length ? replay.events : snap.observe || [];
        const events = source.filter(e => (!replay || (e.run === snap.run && snap.displayed && snap.displayed !== '0' &&
          cmpSeq(e.seq,snap.displayed)<=0)) && (after === '0' || cmpSeq(e.seq,after)>0));
        return { ok: true, data: { events: events.slice(0, 256), displayed: snap.displayed, head: snap.head } };
      }
      if (method === 'select') {
        const snap = liveSnapshot();
        const selected = (snap.files || []).filter(f => ['path','digest','invocation','workspace','epoch','generation'].every(k => f[k] === arg?.[k]));
        if (!arg || arg.run !== snap.run || arg.head !== snap.head || arg.replay !== !!replay ||
            selected.length !== 1 || selected[0].run !== snap.run) throw new Error('Stale or ambiguous selection');
        const { path, digest, invocation, epoch, generation } = selected[0];
        return { ok: true, data: { run: snap.run, path, digest, invocation, epoch, generation } };
      }
      if (method === 'export') {
        if (!grant || !grant.exportAllowed) throw new Error('export not granted');
        const snap = liveSnapshot();
        const id = currentRunId();
        const existing = id && !replay ? openExisting(runDir(id), id) : null;
        const events = existing ? existing.events() : (replay ? replay.events : []);
        if (existing) existing.close();
        const text = exportRecording({
          manifest: { protocol: 'throughway.observation/v1', run: snap.run, revision: snap.revision },
          checkpoint: snap,
          state: { status: snap.status, partial: snap.status === 'running' },
          events,
          files: snap.files || [],
          bindings: snap.bindings || [],
          gaps: snap.gaps || [],
          view: { universe: 'artifact' },
        });
        const picked = await dialog.showSaveDialog(atlasWin, { defaultPath: 'run.throughway', filters: [{ name: 'Throughway', extensions: ['throughway'] }] });
        if (picked.canceled || !picked.filePath) return { ok: true, data: null };
        fs.writeFileSync(picked.filePath, text);
        return { ok: true, data: { saved: true } };
      }
      throw new Error('unknown method');
    } catch (error) {
      return { ok: false, error: String(error.message || error) };
    }
  });

  async function openAtlas({ runId, allowExport = false, recording = null } = {}) {
    const id = runId || (runs.lastRunId && runs.lastRunId());
    if (atlasWin && !atlasWin.isDestroyed() && grant && grant.runId === id && replay === recording &&
        now() < grant.expires && grant.exportAllowed === (allowExport === true)) {
      atlasWin.focus();
      return {runId:id,permission:grant.permission,expiry:grant.expires};
    }
    replay = recording;
    grant = { id: 'grant-' + now().toString(36), runId: id, expires: now() + GRANT_MS, exportAllowed: allowExport === true, permission: 'read-only' };
    if (atlasWin && !atlasWin.isDestroyed()) {
      await atlasWin.loadFile(path.join(__dirname, '..', '..', 'throughway', 'atlas', 'index.html'));
      atlasWin.focus();
      return { runId: id, permission: grant.permission, expiry: grant.expires };
    }
    atlasWin = new BrowserWindow({
      show: process.env.LOOM_TEST_HIDDEN !== '1',
      width: 1200,
      height: 800,
      webPreferences: {
        preload: path.join(__dirname, 'preload.js'),
        contextIsolation: true,
        sandbox: true,
        nodeIntegration: false,
        session: atlasSession,
        webSecurity: true,
      },
    });
    atlasWin.webContents.on('will-navigate', (e) => e.preventDefault());
    atlasWin.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    atlasWin.webContents.session.setPermissionRequestHandler((_wc, _perm, cb) => cb(false));
    await atlasWin.loadFile(path.join(__dirname, '..', '..', 'throughway', 'atlas', 'index.html'));
    atlasWin.on('closed', () => { atlasWin = null; });
    return { runId: id, permission: grant.permission, expiry: grant.expires };
  }

  async function openRecording(filePath) {
    const text = fs.readFileSync(filePath, 'utf8');
    const payload = importRecording(text);
    const checkpoint = payload.checkpoint?.construction && payload.checkpoint?.artifact ? payload.checkpoint : project({
      run: payload.manifest && payload.manifest.run,
      head: String((payload.events || []).length),
      status: payload.state && payload.state.status,
      events: payload.events || [],
      issues: [],
      complete: !(payload.state && payload.state.partial),
      coverage: payload.state && payload.state.partial ? 'partial' : 'complete',
    });
    return openAtlas({ runId: payload.manifest && payload.manifest.run, recording: { ...payload, checkpoint } });
  }

  function window() { return atlasWin; }
  function currentGrant() { return grant; }

  return { openAtlas, openRecording, window, currentGrant, liveSnapshot };
}

module.exports = { createAtlasHost, GRANT_MS };
