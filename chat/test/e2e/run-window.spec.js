// Run in the window, proved with a scripted stand-in for the model. No real model, no paid call.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { launch, pickReturns, addModel } = require('./helpers');
const scripted = require('../fixtures/scripted-model');

// Use the production WSL path on Windows. The pinned engine compares POSIX paths.
if (process.platform === 'win32') delete process.env.VIA_BOX;
else process.env.VIA_BOX = 'none';
process.env.VIA_PYTHON = 'python3';
const KEY = 'sk-WIRE-TEST-NOT-A-REAL-KEY';
const SPEC = path.join(__dirname, '..', 'fixtures', 'wordfreq', 'spec.md');
const homes = [];
let sharedEngine = null; // the first test downloads the pinned engine; the others copy it

const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);

async function open({ withEngine = true, hold = false, judge = 'pass' } = {}) {
  const stub = await scripted.start({ holdFirstModelCall: hold, judge });
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'via-run-'));
  homes.push(home);
  if (withEngine && sharedEngine) fs.cpSync(sharedEngine, path.join(home, 'engine'), { recursive: true });
  const { app, page } = await launch(home);
  page.on('dialog', (d) => d.accept());
  return { stub, home, app, page, T: (id) => page.getByTestId(id), end: async () => { await app.close(); stub.close(); } };
}
async function projectWithSpec(c) {
  await c.T('new-project').click();
  await c.T('name-input').fill('P');
  await c.T('name-input').press('Enter');
  await c.page.locator('[data-testid="project-row"][data-name="P"]').click();
  await pickReturns(c.app, [SPEC]);
  await c.T('project-add-file').click();
  await expect(c.T('project-file-row')).toHaveCount(1, { timeout: 20000 });
}
test.afterAll(() => { for (const h of homes) fs.rmSync(h, { recursive: true, force: true }); });

test('T-E1 Run drives the pinned engine and every position is answered or shown', async () => {
  test.setTimeout(300000);
  const c = await open({ withEngine: false });
  try {
    await addModel(c.page, c.stub.url.replace(/\/v1$/, ''), 'scripted');
    await projectWithSpec(c);
    await c.T('project-run').click();
    await c.T('run-start').click(); // the page asks to download the engine and the test accepts
    await expect(c.T('run-status')).not.toHaveText('running', { timeout: 240000 });
    const rows = await c.T('run-positions').locator('li').allTextContents();
    expect(rows.length).toBeGreaterThan(0);
    for (const r of rows) expect(r).toMatch(/: (code|model|not filled)\b/);
    const unfilled = rows.filter((r) => /: not filled/.test(r));
    if (unfilled.length) {
      await expect(c.T('run-banner')).toBeVisible();
      await expect(c.T('run-report')).toContainText('held at');
    }
    // The model and the judges are a script here (scripted stand-in), not a real judgment.
    await expect(c.T('run-status')).toHaveText('finished');
    expect(rows.some((r) => /^horus\.deliver: code/.test(r))).toBe(true);
    await expect(c.T('run-report')).toContainText(/Canaries: (not placed|\d+ raised)/);
    await expect(c.T('run-report')).toContainText('Receipts: not computed');
    await expect(c.T('run-stop')).toBeHidden();
    sharedEngine = path.join(c.home, 'engine');
    fs.cpSync(sharedEngine, sharedEngine + '-kept', { recursive: true });
    sharedEngine = sharedEngine + '-kept';
  } finally { await c.end(); }
});

test('T-E5 when the scripted judge refuses, the run stops on it and delivers nothing', async () => {
  test.setTimeout(300000);
  const c = await open({ judge: 'refuse' });
  try {
    await addModel(c.page, c.stub.url.replace(/\/v1$/, ''), 'scripted');
    await projectWithSpec(c);
    await c.T('project-run').click();
    await c.T('run-start').click();
    await expect(c.T('run-status')).toContainText('held', { timeout: 240000 });
    const rows = await c.T('run-positions').locator('li').allTextContents();
    expect(rows.some((r) => /^horus\.deliver/.test(r))).toBe(false);
    await expect(c.T('run-report')).toContainText('refused on purpose');
  } finally { await c.end(); }
});

test('T-E2 Stop ends the run cleanly and the engine process is gone', async () => {
  test.setTimeout(180000);
  const c = await open({ hold: true });
  try {
    await addModel(c.page, c.stub.url.replace(/\/v1$/, ''), 'scripted');
    await projectWithSpec(c);
    await c.T('project-run').click();
    await c.T('run-start').click();
    await expect.poll(() => c.stub.state.held, { timeout: 120000 }).toBe(true);
    await expect(c.T('run-stop')).toBeVisible();
    await c.T('run-stop').click();
    await expect(c.T('run-status')).toHaveText('stopped by the user', { timeout: 10000 });
    await expect(c.T('run-stop')).toBeHidden();
    const dirs = fs.readdirSync(path.join(c.home, 'runs'));
    const state = JSON.parse(fs.readFileSync(path.join(c.home, 'runs', dirs[0], 'state.json'), 'utf8'));
    expect(state.enginePid).toBeGreaterThan(0);
    await new Promise((r) => setTimeout(r, 300));
    expect(() => process.kill(state.enginePid, 0)).toThrow();
  } finally { await c.end(); }
});

test('T-E3 a frontier model saved key goes into a run and nowhere else', async () => {
  test.setTimeout(300000);
  const c = await open();
  try {
    await c.T('settings-button').click();
    await c.T('provider-select').selectOption('openai');
    await c.T('baseurl-input').fill(c.stub.url);
    await c.T('key-input').fill(KEY);
    await c.T('key-input').press('Enter');
    await c.T('model-input').selectOption('scripted');
    await c.T('save-model').click();
    await expect(c.T('key-input')).toHaveValue('', { timeout: 20000 });
    await projectWithSpec(c);
    await c.T('project-run').click();
    await c.T('run-start').click();
    await expect(c.T('run-status')).not.toHaveText('running', { timeout: 240000 });
    const shown = await c.T('run-report').textContent() + await c.T('run-positions').textContent() + await c.T('run-status').textContent();
    const half = KEY.slice(Math.floor(KEY.length / 2));
    expect(shown.includes(KEY) || shown.includes(half)).toBe(false);
    const sent = c.stub.state.requests.filter((r) => r.url.endsWith('/chat/completions'));
    expect(sent.length).toBeGreaterThan(0);
    expect(sent.every((r) => r.headers.authorization === 'Bearer ' + KEY)).toBe(true);
    await c.app.close();
    for (const f of walk(c.home)) {
      if (f.includes(path.sep + 'engine' + path.sep)) continue; // the pinned engine's own files
      const text = fs.readFileSync(f).toString('latin1');
      expect(text.includes(KEY) || text.includes(half), f).toBe(false);
    }
  } finally { await c.stub.close(); }
});

test('T-E4 with no model chosen the run says so and starts nothing', async () => {
  const c = await open();
  try {
    await projectWithSpec(c);
    await c.T('project-run').click();
    await c.T('run-start').click();
    await expect(c.T('run-status')).toHaveText('no model chosen');
    await expect(c.T('run-stop')).toBeHidden();
    expect(fs.existsSync(path.join(c.home, 'runs'))).toBe(false);
  } finally { await c.end(); }
});
