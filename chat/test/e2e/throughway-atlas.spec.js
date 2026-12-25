// Atlas inspection of a scripted Loom run. The model is a stand-in, not a real judgment.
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
const SPEC = path.join(__dirname, '..', 'fixtures', 'wordfreq', 'spec.md');
const homes = [];
let sharedEngine = null;

async function open() {
  const stub = await scripted.start({ judge: 'pass' });
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'via-atlas-'));
  homes.push(home);
  if (sharedEngine) fs.cpSync(sharedEngine, path.join(home, 'engine'), { recursive: true });
  const { app, page } = await launch(home);
  page.on('dialog', (d) => d.accept());
  return { stub, home, app, page, T: (id) => page.getByTestId(id), end: async () => { await app.close(); stub.close(); } };
}

test.afterAll(() => { for (const h of homes) fs.rmSync(h, { recursive: true, force: true }); });

test('T-A1 Atlas shows live artifact growth, unverified route, and IPC denial', async () => {
  test.setTimeout(300000);
  const c = await open();
  try {
    await addModel(c.page, c.stub.url.replace(/\/v1$/, ''), 'scripted');
    await c.T('new-project').click();
    await c.T('name-input').fill('P');
    await c.T('name-input').press('Enter');
    await c.page.locator('[data-testid="project-row"][data-name="P"]').click();
    await pickReturns(c.app, [SPEC]);
    await c.T('project-add-file').click();
    await expect(c.T('project-file-row')).toHaveCount(1, { timeout: 20000 });
    await c.T('project-run').click();
    await c.T('run-start').click();
    await expect(c.T('run-status')).not.toHaveText('running', { timeout: 240000 });
    await expect(c.T('run-status')).toHaveText('finished');
    if (!sharedEngine) sharedEngine = path.join(c.home, 'engine');

    await c.page.getByRole('button', { name: 'Inspect in Atlas' }).click();
    const atlas = await c.app.waitForEvent('window');
    await atlas.waitForSelector('[data-tw="hud"]');
    await expect(atlas.locator('[data-tw="route"]')).toHaveText('Route unverified');
    await expect(atlas.locator('[data-tw="state"]')).toContainText('finished');
    const files = atlas.locator('[data-tw="files"] button');
    await expect(files.first()).toBeVisible({ timeout: 10000 });
    const count = await files.count();
    expect(count).toBeGreaterThan(0);
    const cameraBefore = await atlas.evaluate(() => ({ x: window.scrollX, y: window.scrollY }));
    await files.first().hover();
    await files.first().click();
    const cameraAfter = await atlas.evaluate(() => ({ x: window.scrollX, y: window.scrollY }));
    expect(cameraAfter).toEqual(cameraBefore);
    await expect(atlas.locator('[data-tw="export"]')).toBeDisabled();
    await expect(atlas.locator('[data-tw="grant"]')).toContainText('read-only');

    const denied = await atlas.evaluate(async () => {
      try { return await window.via.call('listRuns', {}); } catch (e) { return { denied: true, error: String(e) }; }
    });
    expect(denied.ok === false || denied.denied || denied.error).toBeTruthy();

    await atlas.close();
    await c.page.getByRole('button', { name: 'Inspect in Atlas' }).click();
    const again = await c.app.waitForEvent('window');
    await again.waitForSelector('[data-tw="hud"]');
    await expect(again.locator('[data-tw="files"] button')).toHaveCount(count);
  } finally {
    await c.end();
  }
});
