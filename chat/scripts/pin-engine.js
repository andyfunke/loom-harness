// Pins the engine: lists every file under the engine's root at one commit and writes engine-lock.json.
//   node scripts/pin-engine.js COMMIT          write src/main/make/engine-lock.json for COMMIT
//   node scripts/pin-engine.js --check COMMIT  rebuild the lock for COMMIT and compare it with the file; write nothing
// The engine is cloned into a temporary folder, never into this repository.
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { execFileSync } = require('child_process');

const LOCK = path.join(__dirname, '..', 'src', 'main', 'make', 'engine-lock.json');

function walk(dir, base = dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? walk(p, base) : [path.relative(base, p).split(path.sep).join('/')];
  });
}

// Pure: the lock for a folder that holds the root's files.
function buildLock({ repo, commit, root, dir }) {
  const files = {};
  for (const name of walk(dir).sort()) {
    const data = fs.readFileSync(path.join(dir, ...name.split('/')));
    files[name] = { sha256: crypto.createHash('sha256').update(data).digest('hex'), bytes: data.length };
  }
  return { repo, commit, root, files };
}

function fetchAt(repo, commit, root) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'pin-engine-'));
  const git = (...a) => execFileSync('git', a, { cwd: tmp, stdio: ['ignore', 'pipe', 'pipe'] }).toString();
  git('init', '-q');
  git('remote', 'add', 'origin', `https://github.com/${repo}`);
  git('fetch', '-q', '--depth', '1', 'origin', commit);
  git('checkout', '-q', 'FETCH_HEAD');
  return { tmp, dir: path.join(tmp, ...root.split('/')) };
}

function main(argv) {
  const check = argv[0] === '--check';
  const commit = check ? argv[1] : argv[0];
  if (!/^[0-9a-f]{40}$/.test(commit || '')) throw new Error('give the full 40-character commit');
  const current = JSON.parse(fs.readFileSync(LOCK, 'utf8'));
  const { tmp, dir } = fetchAt(current.repo, commit, current.root);
  try {
    const lock = buildLock({ repo: current.repo, commit, root: current.root, dir });
    const text = JSON.stringify(lock, null, 1);
    if (check) {
      const same = text === fs.readFileSync(LOCK, 'utf8');
      console.log(same ? 'same as the lock on disk' : 'DIFFERENT from the lock on disk');
      process.exitCode = same ? 0 : 1;
    } else {
      fs.writeFileSync(LOCK, text);
      console.log(`pinned ${commit}: ${Object.keys(lock.files).length} files`);
    }
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
}

if (require.main === module) main(process.argv.slice(2));
module.exports = { buildLock, walk };
