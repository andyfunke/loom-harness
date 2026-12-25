'use strict';
// A skill is a bounded collection of inert bytes. Never import it as JavaScript.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { sha256 } = require('../../core/keys');

const MAX_FILE = 2 * 1024 * 1024, MAX_TOTAL = 8 * 1024 * 1024, MAX_ITEMS = 512;
const hidden = new Set(['.git', 'node_modules', '__pycache__', '.venv', '.DS_Store']);
const skip = (name) => hidden.has(name) || /\.pyc$/i.test(name);

function checkPath(rel) {
  const parts = rel.split('/');
  if (!rel || parts.length > 16 || rel.length > 512 || parts.some(p =>
    !p || p === '.' || /[. ]$|[\\:*?"<>|\x00-\x1f]/.test(p) ||
    /^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)/i.test(p) ||
    /^(?:\.git|\.env(?:\..*)?|\.npmrc|\.netrc|id_rsa|id_ed25519|credentials\.json|.*\.(?:key|pem|p12|pfx))$/i.test(p))) {
    throw new Error('Unsafe or non-portable skill path: ' + rel);
  }
}

function checkEntries(entries) {
  if (entries.length > MAX_ITEMS) throw new Error('Too many skill entries');
  const seen = new Set();
  let total = 0;
  for (const entry of entries) {
    const { rel, size } = entry;
    checkPath(rel);
    const folded = rel.normalize('NFC').toLowerCase();
    if (seen.has(folded)) throw new Error('Ambiguous skill path: ' + rel);
    seen.add(folded);
    if (!Number.isSafeInteger(size) || size < 0 || size > MAX_FILE || (total += size) > MAX_TOTAL)
      throw new Error('Skill resource size limit exceeded: ' + rel);
  }
}

function collect(entries) {
  checkEntries(entries);
  return entries.filter(e => !e.directory).map(({ rel, data, size }) => {
    if (data.length !== size) throw new Error('Incomplete skill resource: ' + rel);
    return { path: rel, size, hash: sha256(data), bytes: data.toString('base64') };
  }).sort((a,b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0);
}

function readFolder(folder) {
  if (!path.isAbsolute(folder) || fs.lstatSync(folder).isSymbolicLink()) throw new Error('Select a real local skill folder');
  const base = fs.realpathSync(folder);
  const entries = [];
  function walk(prefix) {
    for (const name of fs.readdirSync(path.join(base, prefix))) {
      if (skip(name)) continue;
      const rel = prefix + name;
      checkPath(rel);
      const full = path.join(base, rel);
      const stat = fs.lstatSync(full);
      if (stat.isSymbolicLink() || (!stat.isFile() && !stat.isDirectory()) ||
          !fs.realpathSync(full).startsWith(base + path.sep)) throw new Error('Unsupported link or special file: ' + rel);
      if (entries.length >= MAX_ITEMS) throw new Error('Too many skill entries');
      entries.push({ rel, size: stat.isDirectory() ? 0 : stat.size, directory: stat.isDirectory() });
      if (stat.isDirectory()) walk(rel + '/');
    }
  }
  walk('');
  checkEntries(entries);
  if (!entries.some(e => e.rel === 'SKILL.md' && !e.directory)) choices(entries.map(e => e.rel));
  for (const entry of entries) if (!entry.directory) entry.data = fs.readFileSync(path.join(base, entry.rel));
  return collect(entries);
}

function choices(files) {
  const dirs = files.filter(p => p.endsWith('/SKILL.md')).map(p => p.slice(0,-9));
  throw new Error(dirs.length ? 'Choose a specific skill directory: ' + dirs.slice(0,24).join(', ') : 'Missing SKILL.md at the selected root');
}

async function fetchBytes(fetcher, url, signal, maximum) {
  const res = await fetcher(url, { signal, redirect: 'error', headers: { 'User-Agent': 'Loom-Workshop' } });
  if (!res.ok) throw new Error('GitHub access failed (' + res.status + '). Check the repository, ref and rate limits.');
  const chunks = [];
  let length = 0;
  for await (const chunk of res.body) {
    if ((length += chunk.length) > maximum) throw new Error('GitHub response exceeds the skill import limit');
    chunks.push(Buffer.from(chunk));
  }
  return Buffer.concat(chunks);
}

async function github(fetcher, { repo, ref = 'HEAD', path: sub = '' }) {
  if (typeof repo !== 'string' || !/^[a-z0-9-]+\/[a-z0-9_.-]+$/i.test(repo) ||
      /^\.+$/.test(repo.split('/')[1]) || typeof ref !== 'string' || !ref || ref.includes('..') || ref === '.' ||
      typeof sub !== 'string') throw new Error('Use owner/repository, ref and optional skill path');
  if (sub) checkPath(sub);
  const signal = AbortSignal.timeout(90000);
  const api = 'https://api.github.com/repos/' + repo + '/';
  const get = async route => JSON.parse((await fetchBytes(fetcher, api + route, signal, MAX_TOTAL)).toString());
  const commit = await get('commits/' + encodeURIComponent(ref));
  const sha = commit.sha, tree = commit.commit?.tree?.sha;
  if (![sha,tree].every(h => /^[a-f0-9]{40}$/.test(h))) throw new Error('Invalid GitHub commit');
  const listing = await get('git/trees/' + tree + '?recursive=1');
  if (listing.truncated || listing.sha !== tree || !Array.isArray(listing.tree)) throw new Error('Incomplete GitHub tree');
  const prefix = sub ? sub + '/' : '';
  const entries = [];
  for (const item of listing.tree) {
    if (!item.path.startsWith(prefix)) continue;
    const rel = item.path.slice(prefix.length);
    if (rel.split('/').some(skip)) continue;
    if (item.type === 'tree') entries.push({ rel, size: 0, directory: true });
    else if (item.type === 'blob' && /^100(?:644|755)$/.test(item.mode)) entries.push({ rel, size:item.size, oid:item.sha });
    else throw new Error('Unsupported GitHub link or submodule: ' + rel);
  }
  if (!entries.some(e => e.rel === 'SKILL.md' && !e.directory)) choices(entries.map(e => e.rel));
  checkEntries(entries);
  const files = entries.filter(e => !e.directory);
  let next = 0;
  async function worker() {
    while (next < files.length) {
      const entry = files[next++];
      const suffix = (prefix + entry.rel).split('/').map(encodeURIComponent).join('/');
      const url = 'https://raw.githubusercontent.com/' + repo + '/' + sha + '/' + suffix;
      const data = await fetchBytes(fetcher, url, signal, entry.size);
      const oid = crypto.createHash('sha1').update('blob ' + data.length + '\0').update(data).digest('hex');
      if (oid !== entry.oid || data.toString('utf8',0,43).startsWith('version https://git-lfs.github.com/'))
        throw new Error('Unverified GitHub resource: ' + entry.rel);
      entry.data = data;
    }
  }
  await Promise.all(Array.from({length:4},worker));
  return { files: collect(entries), source: 'github:' + repo + '@' + sha + (sub ? '/' + sub : '') };
}

module.exports = { checkPath, collect, readFolder, github };
