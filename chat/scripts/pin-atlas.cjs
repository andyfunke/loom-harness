'use strict';
// Consume a reviewed offline Atlas build. Never fetch a moving branch during a Loom build.
const fs = require('node:fs');
const path = require('node:path');
const hash = s => require('node:crypto').createHash('sha256').update(s).digest('hex');
const root = path.join(__dirname,'../src/throughway/atlas');
const input = fs.readFileSync(process.argv[2], 'utf8');
if (!process.argv[3] || hash(input)!==process.argv[3] || !input.includes('window.AtlasObservation=Object.freeze('))
  throw Error('Expected reviewed local Atlas HTML and its SHA-256');
const html = `<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; frame-src 'self' about:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Atlas · Loom</title>
<style>
body{margin:0;height:100dvh;background:#090d13;color:#eee;display:grid;grid-template-rows:minmax(0,1fr) auto;font:13px system-ui}
iframe{border:0;width:100%;height:100%;min-width:0}
#throughway-hud{padding:6px 12px;max-height:22dvh;overflow:auto;display:flex;align-items:center;flex-wrap:wrap;gap:6px 14px;border-top:1px solid #45515e;overflow-wrap:anywhere}
button{font:inherit;padding:5px 9px;border:1px solid #44635f;background:#132028;color:#a3f9e7;border-radius:5px;cursor:pointer}
button:disabled{opacity:.55;cursor:default}button[aria-pressed=true]{background:#9af9df;color:#09171b}
[data-tw=files]{display:flex;gap:6px;overflow:auto;max-width:100%}
[data-tw=files] button{white-space:nowrap}
</style><iframe title="Atlas" srcdoc="${input.replaceAll('&','&amp;').replaceAll('"','&quot;')}"></iframe>
<script>${fs.readFileSync(path.join(root,'integrate.js'),'utf8')}</script>\n`;
fs.writeFileSync(path.join(root,'index.html'), html);
fs.writeFileSync(path.join(root,'pin.json'), JSON.stringify({atlas:hash(input),page:hash(html),bridge:hash(fs.readFileSync(path.join(root,'integrate.js')))},null,2)+'\n');
