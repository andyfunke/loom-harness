// The current engine constructs one Python module. Reject a lossy projection at intake.
const { sha256 } = require('./receipt');
const profile = 'python-single-module-v1';
const keyword = /^(False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)$/;
const identifier = s => /^[A-Za-z_]\w*$/.test(s) && !keyword.test(s);

// Parse only types and scalar defaults the blank Python writer can preserve.
// Commas in generic annotations and quoted strings are not parameter separators.
function splitList(s) {
  let depth = 0, quote = '', from = 0;
  const parts = [];
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (quote) {
      if (ch === '\\') i++;
      else if (ch === quote) quote = '';
    } else if (ch === "'" || ch === '"') quote = ch;
    else if (ch === '[') depth++;
    else if (ch === ']' && --depth < 0) throw Error('unbalanced signature');
    else if (ch === ',' && depth === 0) { parts.push(s.slice(from, i).trim()); from = i + 1; }
  }
  if (depth || quote) throw Error('unbalanced signature');
  if (s.slice(from).trim()) parts.push(s.slice(from).trim());
  return parts;
}

function checkType(t) {
  // Qualified names, nested generic parameters and union types only.
  const tokens = t.match(/[A-Za-z_]\w*|\S/g) || [];
  let needsName = true, depth = 0;
  for (const token of tokens) {
    if (needsName && (identifier(token) || token === 'None')) needsName = false;
    else if (!needsName && token === '[') { depth++; needsName = true; }
    else if (!needsName && token === ']' && depth) depth--;
    else if (!needsName && (token === '|' || token === '.' || (token === ',' && depth))) needsName = true;
    else throw Error('unsupported signature type: ' + t);
  }
  if (needsName || depth) throw Error('incomplete signature type: ' + t);
}

function parameters(s) {
  const seen = new Set();
  let optional = false;
  return splitList(s).map(part => {
    const m = /^([A-Za-z_]\w*)\s*(?::\s*([^=]+?))?\s*(?:=\s*(.+))?$/.exec(part);
    if (!m || !identifier(m[1]) || seen.has(m[1])) throw Error('invalid or duplicate parameter: ' + part);
    seen.add(m[1]);
    if (m[2]) checkType(m[2].trim());
    if (!m[3]) {
      if (optional) throw Error('required parameter after a default: ' + part);
      return m[1];
    }
    optional = true;
    if (!/^(?:True|False|None|-?(?:0|[1-9]\d*)(?:\.\d+)?|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')$/.test(m[3])) {
      throw Error('unsupported parameter default: ' + part);
    }
    return m[1] + '=' + m[3];
  });
}

function readSpec(text) {
  const declarations = [...text.matchAll(/\bOne Python module\s+`([^`\r\n]+)`/gi)];
  if (declarations.length > 1) throw Error('unsupported module crossing: ' + declarations.map(m => m[1]).join(' → '));
  if (declarations.length !== 1 || !declarations[0][1].endsWith('.py') ||
      (text.match(/\bOne Python module\b/gi) || []).length !== 1) {
    throw Error('expected exactly one declaration: One Python module `name.py`');
  }
  const name = declarations[0][1].slice(0, -3);
  if (!identifier(name)) throw Error('invalid Python module: ' + name);
  const signatures = [...text.matchAll(/^ {4}(\w+)\((.*)\)[ \t]*->[ \t]*(.+)$/gm)];
  if (signatures.length !== 1 || !identifier(signatures[0][1])) throw Error('expected one four-space signature line like offset(x: int) -> int');
  const [signature, fn, args, ret] = signatures[0];
  const params = parameters(args);
  checkType(ret.trim());
  const rules = [], ruleDigests = {};
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!/^\s*[-+*]\s*R\d/i.test(line)) continue;
    const id = /^- (R[1-9]\d*)\.\s+\S/.exec(line)?.[1];
    if (!id) throw Error('malformed rule at line ' + (i + 1) + ': ' + line.slice(0, 60));
    if (Object.hasOwn(ruleDigests, id)) throw Error('duplicate rule ' + id);
    rules.push(id);
    let next = i + 1;
    while (next < lines.length && /^\s+\S/.test(lines[next]) && !/^\s*[-+*]\s*R\d/i.test(lines[next])) next++;
    ruleDigests[id] = sha256(lines.slice(i, next).join('\n'));
  }
  if (!rules.length) throw Error('the spec has no rules named R1, R2, ...');
  for (let i = 1; i <= rules.length; i++) if (!Object.hasOwn(ruleDigests, 'R' + i)) throw Error('missing rule R' + i);
  return { module: name, fn, params, signature: signature.trim(), rules, ruleDigests };
}

function admit(text, delivery = null) {
  if (delivery?.hold) throw Error('construction held: ' + delivery.hold);
  const digest = sha256(text);
  if (delivery && delivery.digest !== digest) throw Error('specification digest changed since delivery');
  if (delivery?.profile && delivery.profile !== profile) throw Error('unsupported construction profile: ' + delivery.profile);
  const meta = readSpec(text);
  const ruleMap = delivery?.ruleMap || Object.fromEntries(meta.rules.map(r => [r, r]));
  for (const r of meta.rules) {
    if (!Object.hasOwn(ruleMap, r) || typeof ruleMap[r] !== 'string' || !ruleMap[r].trim()) throw Error('missing duty for ' + r);
  }
  for (const r of Object.keys(ruleMap)) if (!meta.rules.includes(r)) throw Error('unknown duty rule ' + r);
  return { ...meta, digest, revision: delivery?.revision || digest, profile, ruleMap };
}

function checkRefs(meta, refs, complete = false) {
  if (!meta) return;
  const seen = new Set();
  for (const ref of refs) {
    const raw = typeof ref === 'string' ? ref.trim() : '';
    const r = raw.startsWith('"') && raw.endsWith('"') ? raw.slice(1, -1) : raw;
    if (!r || !meta.rules.includes(r)) throw Error('unknown rule reference ' + String(ref).slice(0, 60));
    seen.add(r);
  }
  if (complete) {
    const missing = meta.rules.filter(r => !seen.has(r));
    if (missing.length) throw Error('case coverage incomplete for ' + missing.join(', '));
  }
}

module.exports = { readSpec, admit, checkRefs, profile };
