'use strict';
// Frozen broken calculators. A broken calculator is a measuring instrument, not part of the suite under test. Once one has
// been accepted (it separates from the reference answers often enough) it is stored under the hash of its spec line, its way
// of breaking and the checker version, and reused by later runs, so the same line is measured the same way every time. A
// changed line has a new key and gets a new calculator. Calculators are never shown to the writers of tests or code.
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');

const CHECKER = 'break-2';
const dir = () => process.env.LOOM_CAL_STORE || path.join(os.tmpdir(), 'loom-cal-store');
const keyOf = (lineText, mode) => crypto.createHash('sha256').update(`${CHECKER}\n${mode}\n${lineText}`).digest('hex').slice(0, 20);

function load(lineText, mode) {
  try { return JSON.parse(fs.readFileSync(path.join(dir(), keyOf(lineText, mode) + '.json'), 'utf8')); } catch { return null; }
}
function save(lineText, mode, rec) {
  try { fs.mkdirSync(dir(), { recursive: true }); const f = path.join(dir(), keyOf(lineText, mode) + '.json'); fs.writeFileSync(f + '.tmp', JSON.stringify({ checker: CHECKER, mode, line: lineText, ...rec })); fs.renameSync(f + '.tmp', f); return true; } catch { return false; }
}
module.exports = { load, save, keyOf, CHECKER };
