// Stages the release check (the false-battery) for the engine. Horus runs the check itself and Loom never answers it.
// This file only fetches the pinned bytes, verifies every one, and lays them out where the check reads them offline.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const OWNER = 'andyfunke';
const HOST = 'raw.githubusercontent.com';
const sha256 = (b) => crypto.createHash('sha256').update(b).digest('hex');

// The pinned adapter names the battery's commit and manifest; read them from it so a new pin carries them along.
function constantsOf(adapterText) {
  const base = /^BASE = '([0-9a-f]{40})'$/m.exec(adapterText);
  const manifest = /^MANIFEST = '([0-9a-f]{64})'$/m.exec(adapterText);
  if (!base || !manifest) throw new Error('the release adapter does not name its battery');
  return { base: base[1], manifest: manifest[1] };
}

async function defaultFetch(url) {
  if (new URL(url).host !== HOST) throw new Error('host not allowed: ' + url);
  const res = await fetch(url, { signal: AbortSignal.timeout(60000) });
  if (!res.ok) throw new Error(`${res.status} for ${url}`);
  return Buffer.from(await res.arrayBuffer());
}

// -> the folder, built once. Every file is checked; any difference throws and leaves nothing behind.
async function stageBattery({ dir, adapterPath, fetchBytes = defaultFetch }) {
  const { base, manifest } = constantsOf(fs.readFileSync(adapterPath, 'utf8'));
  const marker = path.join(dir, '.staged');
  try {
    const m = JSON.parse(fs.readFileSync(marker, 'utf8'));
    if (m.base === base && m.manifest === manifest) return dir;
  } catch { /* not staged yet */ }
  const tmp = dir + '.tmp-' + process.pid;
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp, { recursive: true });
  try {
    const at = (repo, commit, file) => `https://${HOST}/${OWNER}/${repo}/${commit}/${file}`;
    const lock = await fetchBytes(at('false-battery', base, 'frozen.sha256'));
    if (sha256(lock) !== manifest) throw new Error('the battery manifest differs from the one the adapter names');
    fs.writeFileSync(path.join(tmp, 'frozen.sha256'), lock);
    for (const line of lock.toString('utf8').split('\n').filter(Boolean)) {
      const [want, name] = line.split(/\s+/);
      if (!/^[0-9a-f]{64}$/.test(want) || !/^[\w.-]+$/.test(name || '')) throw new Error('bad battery manifest line');
      const bytes = await fetchBytes(at('false-battery', base, name));
      if (sha256(bytes) !== want) throw new Error('changed battery file ' + name);
      fs.writeFileSync(path.join(tmp, name), bytes);
    }
    const sources = JSON.parse(fs.readFileSync(path.join(tmp, 'sources.json'), 'utf8'));
    for (const [dest, [repo, commit, source, want]] of Object.entries(sources)) {
      if (/^([A-Za-z]:|[\\/])/.test(dest) || dest.split(/[\\/]/).includes('..')) throw new Error('bad snapshot path ' + dest);
      const bytes = await fetchBytes(at(repo, commit, source));
      if (sha256(bytes) !== want) throw new Error('changed source ' + dest);
      const to = path.join(tmp, 'snapshot', ...dest.split('/'));
      fs.mkdirSync(path.dirname(to), { recursive: true });
      fs.writeFileSync(to, bytes);
    }
    fs.writeFileSync(path.join(tmp, '.staged'), JSON.stringify({ base, manifest }));
    fs.rmSync(dir, { recursive: true, force: true });
    fs.renameSync(tmp, dir);
    return dir;
  } catch (e) {
    fs.rmSync(tmp, { recursive: true, force: true });
    throw e;
  }
}

module.exports = { stageBattery, constantsOf };
