// Drives the pinned engine once, headless, against the scripted stand-in model (no real model, nothing paid),
// and prints every position it asked for, who answered it, and how the run ended.
//   node scripts/prove-wiring.js [--refuse] [--engine DIR]   --refuse: the scripted judge refuses, so the run must stop on it   DIR: a folder holding an already downloaded engine (copied, not changed)
// Needs python3 and network access to raw.githubusercontent.com unless --engine is given.
const fs = require('fs');
const os = require('os');
const path = require('path');
process.env.VIA_BOX = 'none';
const { openStore } = require('../src/main/store');
const { createRuns } = require('../src/main/make/runs');
const scripted = require('../test/fixtures/scripted-model');

(async () => {
  const i = process.argv.indexOf('--engine');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'prove-wiring-'));
  if (i > 0) fs.cpSync(process.argv[i + 1], path.join(dir, 'engine'), { recursive: true });
  const store = openStore(dir);
  const stub = await scripted.start({ judge: process.argv.includes('--refuse') ? 'refuse' : 'pass' });
  const project = store.createProject('proof');
  const file = store.addProjectFile(project, { name: 'spec.md', size: 1, text: fs.readFileSync(path.join(__dirname, '..', 'test', 'fixtures', 'wordfreq', 'spec.md'), 'utf8') });
  const model = store.saveModel({ provider: 'local', model: '', baseUrl: stub.url, modelOptional: true });
  const runs = createRuns({ store, keys: {}, dataDir: dir, emit() {} });
  const { id } = await runs.start({ projectId: project, fileId: file, modelId: model, approveDownload: true });
  let r;
  for (;;) { r = runs.get(id); if (r.status !== 'running') break; await new Promise((ok) => setTimeout(ok, 500)); }
  console.log(`SCRIPTED RUN: the model and the judges are a script, not a real judgment (judge: ${process.argv.includes('--refuse') ? 'refuses' : 'passes'})`);
  console.log(`status: ${r.status}`);
  console.log(`headline: ${r.report.headline}`);
  for (const p of r.report.positions) console.log(`  ${p.code}: ${p.by}${p.outcome && p.outcome !== 'answered' ? ' (' + p.outcome + ')' : ''}`);
  console.log(`counts: ${JSON.stringify(r.report.counts)}`);
  console.log(`not filled: ${r.notFilled.length ? r.notFilled.join(', ') : 'none'}`);
  console.log(`model requests served by the stand-in: ${stub.state.requests.length}`);
  stub.close();
  store.close();
  if (process.argv.includes('--keep')) console.log('kept: ' + dir); else fs.rmSync(dir, { recursive: true, force: true });
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
