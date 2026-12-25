'use strict';
const path = require('node:path');
const { checkPath } = require('./library-source');
const { revision, sha256 } = require('../../core/keys');

function parseObject(text) {
  // JSON.parse validates the grammar but silently overwrites duplicate keys.
  const value = JSON.parse(text);
  const stack = [];
  for (const match of text.matchAll(/"(?:\\.|[^"\\])*"\s*:|"(?:\\.|[^"\\])*"|[{}[\]]/g)) {
    const token = match[0];
    if (token === '{' || token === '[') {
      if (stack.length > 32) throw Error('Skill definition nested too deeply');
      stack.push(new Set());
    } else if (token === '}' || token === ']') stack.pop();
    else if (token.endsWith(':')) {
      const key = JSON.parse(token.slice(0, -1));
      const keys = stack.at(-1);
      if (keys.has(key)) throw Error('Duplicate definition field: ' + key);
      keys.add(key);
    }
  }
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('Expected a skill object');
  return value;
}

const textOf = f => new TextDecoder('utf8', {fatal:true}).decode(Buffer.from(f.bytes, 'base64'));
function document(files) {
  const resources = new Map(files.map(f => [f.path, f]));
  const reads = [], missing = [], sections = [], seen = new Set();
  function add(rel) {
    checkPath(rel);
    if (seen.has(rel)) return;
    seen.add(rel);
    const file = resources.get(rel);
    if (!file) { missing.push(rel); return; }
    if (!/\.(?:md|txt|json|yaml|yml|tsv|csv)$/i.test(rel)) return;
    const text = textOf(file);
    reads.push(rel);
    sections.push(rel === 'SKILL.md' ? text : '\nReference ' + rel + '\n' + text);
    for (const m of text.matchAll(/\]\(([^)\n]+)\)|\x60((?:references|schemas|assets)\/[^\x60\n]+)\x60/g)) {
      const link = (m[1] || m[2]).split('#')[0].trim();
      if (!link || /^[a-z]+:\/\//i.test(link) || /^mailto:/i.test(link)) continue;
      const dest = decodeURIComponent(link);
      if (dest.startsWith('/') || dest.includes('\\')) throw Error('Unsafe reference path');
      const ref = path.posix.join(path.posix.dirname(rel), dest);
      add(m[2] && resources.has(dest) ? dest : ref);
    }
  }
  add('SKILL.md');
  return { instructions:sections.join('\n'), reads, missing };
}

function dependencies(manifest) {
  const out = new Set(manifest?.dependencies || []);
  function walk(steps) {
    for (const step of steps) {
      if (step.use) out.add(step.use);
      for (const key of ['then','else','repeat']) if (Array.isArray(step[key])) walk(step[key]);
    }
  }
  if (manifest) walk(manifest.steps);
  return Array.from(out);
}

const builtins = new Set(['hecate.expand','hecate.reduce','hecate.compose','megistus.lower','jacquard']);
function describe(files, source, fallback) {
  const file = name => files.find(f => f.path === name);
  if (!file('SKILL.md')) throw Error('Missing SKILL.md');
  const raw = textOf(file('SKILL.md'));
  if (!raw.trim()) throw Error('Empty SKILL.md');
  const header = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(raw)?.[1] || '';
  const field = key => new RegExp('^' + key + ':\\s*(.+)$','mi').exec(header)?.[1].trim().replace(/^['"]|['"]$/g,'');
  const manifest = file('loom.json') ? parseObject(textOf(file('loom.json'))) : null;
  if (manifest) require('../../extensions/workshop/manifest').validateManifest(manifest);
  const name = field('name') || manifest?.id || fallback;
  if (typeof name !== 'string' || !name.trim() || name.length > 128 || /[\x00-\x1f]/.test(name)) throw Error('Invalid skill name');
  const id = manifest?.id || name.toLowerCase().replace(/[^a-z0-9._-]+/g,'-').replace(/^-+|-+$/g,'');
  if (!/^[a-z0-9][a-z0-9._-]{0,126}$/.test(id) || ['constructor','prototype','__proto__'].includes(id)) throw Error('Invalid skill id');
  const dependenciesUsed = dependencies(manifest);
  const digests = files.map(({path,size,hash})=>({path,size,hash}));
  const {missing, reads} = document(files);
  const license = field('license') || files.find(f => /^licen[sc]e(?:\.|$)/i.test(f.path))?.path || 'Unknown';
  return { id,name,description:field('description') || manifest?.purpose || '', manifest,source,reads,
    files:files.map(f => f.path),missing,effects:manifest?.effects || [],license,
    dependencies:dependenciesUsed,digests,revision:revision({id,digests,source}) };
}

function verifyFiles(pack) {
  const {id,digests,source} = pack.info;
  if (revision({id,digests,source}) !== pack.info.revision || digests.length !== pack.files.length) throw Error('Invalid cached definition');
  for (const [i,d] of digests.entries()) {
    checkPath(d.path);
    const f = pack.files[i], b = Buffer.from(f.bytes,'base64');
    if (f.path !== d.path || b.length !== d.size || sha256(b) !== d.hash) throw Error('Changed skill resource: ' + d.path);
  }
}

module.exports = { parseObject, document, describe, verifyFiles, builtins, textOf };
