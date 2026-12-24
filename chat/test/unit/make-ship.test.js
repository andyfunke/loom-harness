// The ship step ships whatever exists and labels a missing result flawed; it never calls it passed.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { ship } = require('../../src/main/make/ship');

test('a job with no code ships a page that says flawed, with a ship node', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'shiptest-'));
  const r = await ship({ jobDir: dir, specText: '- R1. Something.\n', module: 'demo', engineResult: null });
  assert.equal(r.flawed, true);
  const page = fs.readFileSync(path.join(dir, 'ship', 'SHIP.md'), 'utf8');
  assert.match(page, /FLAWED/);
  const nodes = fs.readFileSync(path.join(dir, 'ship', 'ast.jsonl'), 'utf8').trim().split('\n').map(JSON.parse);
  assert.ok(nodes.some((n) => n.kind === 'ship' && n.state === 'flawed'));
  assert.ok(nodes.every((n) => n.key && n.canary && 'receipt' in n));
});
