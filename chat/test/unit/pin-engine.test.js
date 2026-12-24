const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { buildLock } = require('../../scripts/pin-engine');

test('the lock lists every file once, sorted, with its hash and size', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pin-'));
  fs.mkdirSync(path.join(dir, 'b'));
  fs.writeFileSync(path.join(dir, 'z.md'), 'zz');
  fs.writeFileSync(path.join(dir, 'b', 'a.py'), 'print(1)\n');
  fs.writeFileSync(path.join(dir, 'A.md'), 'A');
  const lock = buildLock({ repo: 'o/r', commit: 'c'.repeat(40), root: 'skills/x', dir });
  assert.deepEqual(Object.keys(lock), ['repo', 'commit', 'root', 'files']);
  assert.deepEqual(Object.keys(lock.files), ['A.md', 'b/a.py', 'z.md']);
  assert.deepEqual(lock.files['b/a.py'], { sha256: crypto.createHash('sha256').update('print(1)\n').digest('hex'), bytes: 9 });
});
