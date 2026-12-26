// The Node half of pieces.py.
// usage: node pieces.mjs apart < FILE.ts | together < ROWS.json | tables NODE_MODULES OUT.json
// TYPESCRIPT names the installed `typescript` package. `tables` makes html.json from the
// published standards data (@webref/elements, @webref/idl, @webref/css) and html-validate's element rules.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const [what, home, out] = process.argv.slice(2);
const input = () => fs.readFileSync(0, 'utf8');

if (what === 'apart' || what === 'together') {
  const ts = createRequire(import.meta.url)(process.env.TYPESCRIPT || 'typescript');
  if (what === 'together') {
    process.stdout.write(JSON.parse(input()).map((r) => (r[3] === null ? '' : (r[4] ? '\n' : ' ') + r[3])).join('') + '\n');
  } else {
    const file = ts.createSourceFile('a.ts', input(), ts.ScriptTarget.Latest, true);
    const rows = [];
    const go = (node, up) => {
      const me = rows.length;
      const kids = node.getChildren(file).filter((k) => k.kind < ts.SyntaxKind.FirstJSDocNode || k.kind > ts.SyntaxKind.LastJSDocNode);
      const before = node.getFullText(file).slice(0, node.getLeadingTriviaWidth(file));
      rows.push([me, up, ts.SyntaxKind[node.kind],
        kids.length || node.kind === ts.SyntaxKind.SyntaxList ? null : node.getText(file), /\n/.test(before) ? 1 : 0]);
      kids.forEach((k) => go(k, me));
    };
    go(file, null);
    process.stdout.write(JSON.stringify(rows));
  }
} else if (what === 'tables') {
  const at = (...p) => path.join(path.resolve(home), ...p);
  const json = (...p) => JSON.parse(fs.readFileSync(at(...p), 'utf8'));
  const named = json('@webref/elements', 'html.json').elements.filter((e) => !e.obsolete);
  const rules = createRequire(at('x.js'))(at('html-validate', 'dist', 'cjs', 'elements.js')).html5;
  const idl = fs.readFileSync(at('@webref/idl', 'html.idl'), 'utf8');
  const plain = (v) => (typeof v === 'function' || v === undefined ? null : v);
  // true: on or off. A list: one of these words. "": any text.
  const elements = {};
  for (const { name, interface: face } of named) {
    const rule = rules[name] || {}, attributes = {};
    for (const [k, v] of Object.entries(rule.attributes || {})) {
      if (v?.deprecated) continue;
      const words = (v?.enum || []).filter((x) => typeof x === 'string');
      attributes[k] = v?.boolean ? true : words.length && words.length === v.enum.length && !words.some((w) => w[0] === '/') ? words : '';
    }
    for (const block of idl.matchAll(new RegExp(`interface (?:mixin )?${face}\\b[^{]*\\{([\\s\\S]*?)\\n\\};`, 'g'))) {
      for (const line of block[1].split('\n')) {
        if (!/\bReflect\b| (srcdoc|loading|scope);/.test(line)) continue;
        const own = /attribute (.*?) ?(\w+);/.exec(line);
        if (!own) continue;
        const k = (/Reflect="([^"]+)"/.exec(line)?.[1] ?? own[2]).toLowerCase();
        attributes[k] ??= /\bboolean\b/.test(own[1]) ? true : '';
      }
    }
    elements[name] = { void: !!rule.void, phrasing: !!plain(rule.phrasing) || typeof rule.phrasing === 'function',
      inside: plain(rule.permittedContent), parent: plain(rule.permittedParent), attributes };
  }
  const all = {};
  for (const [k, v] of Object.entries(rules['*']?.attributes || {})) if (!v?.deprecated) all[k] = v?.boolean ? true : '';
  for (const k of ['class', 'dir', 'hidden', 'id', 'inert', 'lang', 'role', 'style', 'tabindex', 'title']) all[k] ??= '';
  all.hidden = true;
  const events = new Set();
  for (const f of ['html.idl', 'uievents.idl', 'pointerevents.idl', 'dom.idl']) {
    if (!fs.existsSync(at('@webref/idl', f))) continue;
    for (const m of fs.readFileSync(at('@webref/idl', f), 'utf8').matchAll(/attribute \w*EventHandler\w* on(\w+)/g)) events.add(m[1]);
  }
  const properties = json('@webref/css', 'css.json').properties.map((p) => p.name).sort();
  const line = (o) => Object.entries(o).map(([k, v]) => ` ${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n');
  fs.writeFileSync(out, `{"elements": {\n${line(elements)}},\n"global": ${JSON.stringify(all)},\n"events": ${JSON.stringify([...events].sort())},\n"properties": ${JSON.stringify(properties)}}\n`);
  console.log(`${named.length} elements, ${events.size} events, ${properties.length} properties`);
} else {
  console.error('usage: pieces.mjs apart | together | tables NODE_MODULES OUT.json');
  process.exit(2);
}
