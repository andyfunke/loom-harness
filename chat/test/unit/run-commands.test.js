const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { openStore } = require('../../src/main/store');
const { createApi } = require('../../src/main/api');
const { createRuns } = require('../../src/main/make/runs');

const NAMES = ['startRun', 'stopRun', 'getRun', 'listRuns', 'engineStatus'];
function make() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'run-cmd-'));
  const store = openStore(dir);
  const runs = createRuns({ store, keys: {}, dataDir: dir, emit() {}, runEngineJob: async () => ({}) });
  const api = createApi({ store, keys: {}, dialog: {}, clipboard: {}, emit() {}, runs });
  return { api, store };
}
test('T-C1 the run commands exist and are in surface.json', () => {
  const { api } = make();
  const surface = require('../../src/core/surface.json');
  for (const n of NAMES) { assert.equal(typeof api[n], 'function', n); assert.ok(surface.commands.includes(n), n); }
});
test('startRun rejects a file that is not .md', async () => {
  const { api, store } = make();
  const p = store.createProject('p');
  const f = store.addProjectFile(p, { name: 'a.txt', size: 1, text: 'x' });
  await assert.rejects(() => api.startRun({ projectId: p, fileId: f, modelId: 1 }), /choose a spec file \(\.md\) from the project/);
});
