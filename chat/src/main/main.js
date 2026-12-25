const { app, BrowserWindow, Menu, nativeTheme, ipcMain, safeStorage, dialog, clipboard } = require('electron');
const path = require('path');
const fs = require('fs');
if (process.env.VIA_HOME) app.setPath('userData', process.env.VIA_HOME); // tests use a throwaway folder

app.whenReady().then(async () => {
  if (process.env.VIA_MAKE_JOB) { // headless run of a job file: no window, no menu
    const { runJob } = require('./make/job'); // registers the bundled runners, before any extension
    try {
      const problems = [];
      if (process.env.VIA_HARNESS) await loadExtensions(problems);
      const result = await runJob(process.env.VIA_MAKE_JOB);
      if (problems.length) {
        fs.writeFileSync(path.join(path.dirname(process.env.VIA_MAKE_JOB), 'result.json'), JSON.stringify({ ...result, extensionProblems: problems }, null, 2));
      }
    } finally { app.exit(0); }
    return;
  }
  // The default menu offers reload and developer tools. The Mac keeps its menu: copy and paste depend on it.
  if (process.platform !== 'darwin') Menu.setApplicationMenu(null);
  const { createAtlasHost } = require('./throughway/window');
  const { openStore } = require('./store');
  const { makeKeys } = require('./keys');
  const { createApi } = require('./api');
  const { createRuns } = require('./make/runs');
  const dataDir = app.getPath('userData');
  fs.mkdirSync(dataDir, { recursive: true });
  const store = openStore(dataDir);
  store.markInterrupted();
  // The page's colours follow this through prefers-color-scheme, and so does the Windows title bar.
  const applyTheme = (theme) => { nativeTheme.themeSource = theme; };
  applyTheme(store.getSetting('theme') || 'system');
  const win = new BrowserWindow({
    show: process.env.LOOM_TEST_HIDDEN !== '1',
    width: 1100, height: 750,
    minWidth: 640, minHeight: 440,
    backgroundColor: nativeTheme.shouldUseDarkColors ? '#1b1b1a' : '#f7f7f5', // no white flash in dark mode
    webPreferences: { backgroundThrottling: process.env.LOOM_TEST_HIDDEN !== '1', preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  const problems = [];
  let ready = Promise.resolve();
  const emit = (value) => { if (!win.isDestroyed()) win.webContents.send('via-event', value); };
  const keys = makeKeys(safeStorage);
  const runs = createRuns({ store, keys, dataDir, emit });
  const atlas = createAtlasHost({ dataDir, runs });
  const api = createApi({ store, keys, dialog, clipboard, applyTheme, problems, emit, runs });
  ipcMain.handle('via', async (event, method, args) => {
    try {
      await ready; // extensions are in place before the window's first answer
      if (event.sender !== win.webContents) throw new Error('untrusted sender');
      if (!Object.hasOwn(api, method)) throw new Error('unknown method ' + method);
      return { ok: true, data: await api[method](args || {}) };
    } catch (error) {
      return { ok: false, error: String(error.message || error) };
    }
  });
  const inspect = async () => {
    const id = runs.lastRunId();
    await atlas.openAtlas({ runId: id, allowExport: false });
  };
  const openRecording = async () => {
    const picked = await dialog.showOpenDialog(win, { properties: ['openFile'], filters: [{ name: 'Throughway', extensions: ['throughway'] }] });
    if (picked.canceled || !picked.filePaths[0]) return;
    await atlas.openRecording(picked.filePaths[0]);
  };
  ipcMain.handle('throughway-host', async (event, method) => {
    try {
      if (event.sender !== win.webContents) throw new Error('untrusted sender');
      if (method === 'inspect') return { ok: true, data: await inspect() };
      if (method === 'recording') { await openRecording(); return { ok: true, data: true }; }
      throw new Error('unknown method');
    } catch (error) {
      return { ok: false, error: String(error.message || error) };
    }
  });
  if (process.platform === 'darwin') {
    const menu = Menu.getApplicationMenu();
    const inspectMenu = Menu.buildFromTemplate([{
      label: 'Inspect',
      submenu: [
        { label: 'Inspect in Atlas', click: () => { inspect().catch(() => {}); } },
        { label: 'Open Atlas recording', click: () => { openRecording().catch(() => {}); } },
      ],
    }]);
    if (menu) {
      menu.append(inspectMenu.items[0]);
      Menu.setApplicationMenu(menu);
    } else Menu.setApplicationMenu(inspectMenu);
  }
  win.webContents.on('will-navigate', (e) => e.preventDefault());
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.loadFile(path.join(__dirname, '..', 'ui', 'index.html'));
  if (process.env.VIA_HARNESS) {
    // Only after the page has loaded, so a sandbox window is never the app's first window.
    ready = new Promise((r) => win.webContents.once('did-finish-load', r)).then(() => loadExtensions(problems));
    win.on('closed', () => require('../core/sandbox-host').closeAll()); // or the app would never quit
  }
});

// Third-party extensions, named by the harness.json that VIA_HARNESS points to.
async function loadExtensions(problems) {
  try {
    const { loadHarness } = require('../core/load');
    const { openSandbox } = require('../core/sandbox-host');
    await loadHarness(process.env.VIA_HARNESS, { openSandbox, problems });
  } catch (e) {
    problems.push('harness.json: ' + e.message);
  }
}
app.on('window-all-closed', () => app.quit()); // on Mac too: closing the window quits
