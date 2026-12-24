const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { born } = require('../../src/main/make/patrons/files');

function ctx(work, seen) {
  return { work, cards: ['wordfreq'], specText: 'One module `wordfreq.py`.', cases: { ROOT: { title: 'r', children: [{ title: 'leaf one' }] } }, python: 'python3', bornScript: '/pkg/born.py', store: (p, b) => p + '-0',
    run: async (cmd) => { seen.push(JSON.parse(fs.readFileSync(cmd[cmd.indexOf('/pkg/born.py') + 1], 'utf8'))); const out = cmd[cmd.indexOf('--out') + 1]; fs.mkdirSync(out, { recursive: true }); fs.writeFileSync(path.join(out, 'born-x.json'), '{}'); return { exit: 0, stdout: '', stderr: '' }; } };
}
test('born takes the case list from the frame when the engine names it, and from the enumerated leaves otherwise', async () => {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'born-cases-'));
  const seen = [];
  await born.run({ scope: 'ROOT', born: { cases: ['b', 'a'], scope: 'ROOT' } }, ctx(work, seen));
  await born.run({ scope: 'ROOT', born: { scope: 'ROOT' } }, ctx(work, seen));
  assert.deepEqual(seen[0].cases, ['b', 'a']);
  assert.deepEqual(seen[1].cases, ['leaf one']);
});
