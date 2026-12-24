const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs'), os = require('os'), path = require('path');
const { stageBattery, constantsOf } = require('../../src/main/make/battery');

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const BASE = '1'.repeat(40), OTHER = '2'.repeat(40);
const url = (repo, commit, file) => `https://raw.githubusercontent.com/andyfunke/${repo}/${commit}/${file}`;

// A tiny stand-in battery: one frozen file, one list of sources, one source file.
function world(dest = 'pkg/x.md') {
  const src = Buffer.from('source text\n');
  const a = Buffer.from('print(1)\n');
  const sources = Buffer.from(JSON.stringify({ [dest]: ['other', OTHER, 'x.md', sha(src)] }));
  const frozen = Buffer.from(`${sha(a)}  a.py\n${sha(sources)}  sources.json\n`);
  const served = new Map([
    [url('false-battery', BASE, 'frozen.sha256'), frozen], [url('false-battery', BASE, 'a.py'), a],
    [url('false-battery', BASE, 'sources.json'), sources], [url('other', OTHER, 'x.md'), src]]);
  const calls = [];
  const fetchBytes = async (u) => { calls.push(u); if (!served.has(u)) throw new Error('404 for ' + u); return served.get(u); };
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bat-'));
  const adapterPath = path.join(tmp, 'false_battery.py');
  fs.writeFileSync(adapterPath, `BASE = '${BASE}'\nMANIFEST = '${sha(frozen)}'\n`);
  return { served, calls, fetchBytes, adapterPath, dir: path.join(tmp, 'battery'), tmp };
}

test('stages the frozen files and the snapshot, byte for byte', async () => {
  const w = world();
  await stageBattery(w);
  assert.equal(fs.readFileSync(path.join(w.dir, 'a.py'), 'utf8'), 'print(1)\n');
  assert.equal(fs.readFileSync(path.join(w.dir, 'snapshot', 'pkg', 'x.md'), 'utf8'), 'source text\n');
  assert.ok(fs.existsSync(path.join(w.dir, 'frozen.sha256')) && fs.existsSync(path.join(w.dir, '.staged')));
});

test('a second call fetches nothing', async () => {
  const w = world();
  await stageBattery(w);
  const n = w.calls.length;
  await stageBattery(w);
  assert.equal(w.calls.length, n);
});

test('a changed battery file is refused and nothing is left behind', async () => {
  const w = world();
  w.served.set(url('false-battery', BASE, 'a.py'), Buffer.from('print(2)\n'));
  await assert.rejects(stageBattery(w), /changed battery file a\.py/);
  assert.deepEqual(fs.readdirSync(w.tmp).sort(), ['false_battery.py']);
});

test('a manifest other than the one the adapter names is refused', async () => {
  const w = world();
  fs.writeFileSync(w.adapterPath, `BASE = '${BASE}'\nMANIFEST = '${'0'.repeat(64)}'\n`);
  await assert.rejects(stageBattery(w), /manifest differs/);
});

test('a changed source file is refused', async () => {
  const w = world();
  w.served.set(url('other', OTHER, 'x.md'), Buffer.from('other text\n'));
  await assert.rejects(stageBattery(w), /changed source pkg\/x\.md/);
});

test('a snapshot path that leaves the folder is refused', async () => {
  const w = world('../evil');
  await assert.rejects(stageBattery(w), /bad snapshot path/);
  assert.ok(!fs.existsSync(path.join(w.tmp, 'evil')));
});

test('an adapter that names no battery is refused', () => {
  assert.throws(() => constantsOf('x = 1\n'), /does not name its battery/);
});
