'use strict';

const fs = require('fs');
const path = require('path');

function logicalPath(root, candidate) {
  if (typeof candidate !== 'string' || !candidate) throw new Error('unsafe path');
  const normalized = candidate.replace(/\\/g, '/');
  if (normalized.startsWith('/') || /^[A-Za-z]:/.test(normalized)) throw new Error('absolute path');
  const parts = normalized.split('/');
  if (parts.some((p) => !p || p === '.' || p === '..')) throw new Error('path traversal');
  const base = fs.realpathSync(root);
  const resolved = path.resolve(base, ...parts);
  if (!resolved.startsWith(base + path.sep) && resolved !== base) throw new Error('path escape');
  if (fs.existsSync(resolved)) {
    const real = fs.realpathSync(resolved);
    if (!real.startsWith(base + path.sep) && real !== base) throw new Error('symlink escape');
    if (fs.lstatSync(resolved).isSymbolicLink() && !real.startsWith(base + path.sep)) throw new Error('symlink escape');
  }
  const lower = parts.map((p) => p.toLowerCase()).join('/');
  return { logical: parts.join('/'), caseKey: lower };
}

function hashFile(file) {
  const crypto = require('crypto');
  const bytes = fs.readFileSync(file);
  return { digest: crypto.createHash('sha256').update(bytes).digest('hex'), bytes: bytes.length };
}

module.exports = { logicalPath, hashFile };
