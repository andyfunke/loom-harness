// A scripted stand-in for a model server. It speaks the shapes Via's providers use (the OpenAI chat wire,
// LM Studio's own chat and model lists) and picks each reply from the request's system text.
// Replies are built from the fixtures in test/fixtures/wordfreq, not typed here.
const http = require('http');
const fs = require('fs');
const path = require('path');

const FIX = path.join(__dirname, 'wordfreq');
const read = (n) => fs.readFileSync(path.join(FIX, n), 'utf8');
const block = (p, text) => `=== FILE ${p} ===\n${text.replace(/\n?$/, '\n')}=== END ===\n`;

function methods(src) { return [...src.matchAll(/def (test_r(\d)_\w+)\(self\)/g)].map((m) => ({ name: m[1], rule: 'R' + m[2] })); }

function tree() {
  return JSON.stringify({ title: 'wordfreq', children: [{ title: 'the rules', children: methods(read('good_tests.py')).map((m) => ({ title: m.name, spec: m.rule })) }] });
}

// ids: case hash by title, read from the request; root: the integration writer, whose files get their own names.
function witness(module, ids = {}, root = false) {
  const good = read('wordfreq.py');
  const decoy = 'def top_words(text, n=10):\n    return [("zzz", 99)]\n';
  const stem = root ? 'test_wordfreq_root' : 'test_wordfreq';
  const tests = {};
  for (const m of methods(read('good_tests.py'))) {
    tests[`${stem}.WordFreq.${m.name}`] = { kind: 'new', case: ids[m.name] || m.name, right: { [module]: good }, wrong: [{ why: 'always the same wrong list', files: { [module]: decoy } }] };
  }
  return JSON.stringify({ tests }, null, 1);
}

// The case hashes a request names, by title. An older engine names none: the map is empty and the title is used.
function caseIds(user) {
  const m = /CASES \(JSON\):\n([\s\S]*?)\nEND OF CASES/.exec(user);
  if (!m) return {};
  try { return Object.fromEntries(JSON.parse(m[1]).map((c) => [c.title, c.case])); } catch { return {}; }
}

// The reply for one position. Anything not scripted is a refusal that names itself.
const LABEL = 'SCRIPTED STAND-IN, not a real judgment';
// A judge position answered from a script. In 'refuse' mode the judge always refuses, so a run must stop on it.
function judge(system, user, mode) {
  if (system.startsWith('You are Megistus, judging one gate')) {
    if (mode === 'refuse') return JSON.stringify({ G1: 'FAIL', G2: 'PASS', G3: 'PASS', G4: 'PASS', G5: 'PASS', G6: 'PASS', notes: `${LABEL}: refused on purpose`, spec_gaps: [] });
    return JSON.stringify({ G1: 'PASS', G2: 'PASS', G3: 'PASS', G4: 'PASS', G5: 'PASS', G6: 'PASS', notes: LABEL, spec_gaps: [] });
  }
  if (system.startsWith('You are an independent examiner')) {
    if (mode === 'refuse') return JSON.stringify({ no_material_defect: false, summary: `${LABEL}: refused on purpose`, findings: [{ id: 'F1', owner: 'wordfreq', text: LABEL }] });
    return JSON.stringify({ no_material_defect: true, summary: LABEL, findings: [] });
  }
  if (system.startsWith('You are Lovelace')) {
    const sel = /"decision":"dispatch","imminent":"([^"]*)","epochal":"([^"]*)"/.exec(user);
    if (/^Phase: select/.test(user) && sel) return JSON.stringify({ decision: 'dispatch', imminent: sel[1], epochal: sel[2] });
    if (mode === 'refuse') return JSON.stringify({ decision: 'repeat', counterexample: `${LABEL}: refused on purpose`, new_premise: 'none' });
    return JSON.stringify({ decision: 'accept' });
  }
  return null;
}

function reply(system, user, mode = 'pass') {
  const j = judge(system, user, mode);
  if (j) return j;
  const module = (/The module under test is ([\w]+\.py)/.exec(user) || /Write ([\w]+\.py)/.exec(user) || [])[1] || 'wordfreq.py';
  if (system.startsWith('You list the test cases')) return tree();
  if (system.startsWith('You write the tests')) {
    const root = /root integration tests/.test(user);
    const stem = root ? 'test_wordfreq_root' : 'test_wordfreq';
    return block(`tests/${stem}.py`, read('good_tests.py')) + block(`tests/${stem}.witness.json`, witness(module, caseIds(user), root));
  }
  if (system.startsWith('You write the implementation plan')) return block('plan.md', '# Plan\n\nOne file, wordfreq.py: top_words(text, n=10). R1 lowercase runs of letters, digits and apostrophes. R2 count. R3 sort by count then word. R4 limit n, ValueError if negative. R5 empty list for no words.\n');
  if (system.startsWith('You write the implementation so that')) return block(module, read('wordfreq.py'));
  return 'ERR: no scripted reply for this position';
}

async function start({ holdFirstModelCall = false, judge: judgeMode = 'pass' } = {}) {
  const state = { requests: [], holdFirstModelCall, held: false };
  let release = () => {};
  const gate = new Promise((r) => { release = r; });
  const json = (r, o) => { r.writeHead(200, { 'content-type': 'application/json' }); r.end(JSON.stringify(o)); };
  const server = http.createServer((q, r) => {
    let raw = '';
    q.on('data', (c) => { raw += c; });
    q.on('end', async () => {
      const url = q.url.split('?')[0];
      if (q.method === 'GET') {
        if (url === '/api/v1/models') return json(r, { models: [{ type: 'llm', key: 'scripted', display_name: 'scripted', loaded_instances: [{ id: 'scripted' }] }] });
        if (url === '/api/v0/models') return json(r, { data: [{ id: 'scripted', type: 'llm', state: 'loaded', loaded_context_length: 32768 }] });
        if (url === '/v1/models') return json(r, { data: [{ id: 'scripted' }] });
        r.writeHead(404); return r.end();
      }
      const body = JSON.parse(raw || '{}');
      state.requests.push({ url, headers: q.headers, body });
      const native = url === '/api/v1/chat';
      const system = native ? body.system_prompt || '' : (body.messages || []).find((m) => m.role === 'system')?.content || '';
      const user = native ? body.input || '' : String((body.messages || []).filter((m) => m.role === 'user').map((m) => (typeof m.content === 'string' ? m.content : '')).pop() || '');
      if (state.holdFirstModelCall && !state.held) {
        state.held = true;
        let closed = false;
        q.on('close', () => { closed = true; release(); });
        await gate;
        if (closed) return;
      }
      const text = reply(system, user, judgeMode);
      const input = Math.ceil((system.length + user.length) / 4), output = Math.ceil(text.length / 4);
      r.writeHead(200, { 'content-type': 'text/event-stream' });
      if (native) {
        r.write(`data: ${JSON.stringify({ type: 'message.delta', content: text })}\n\n`);
        r.write(`data: ${JSON.stringify({ type: 'chat.end', result: { stats: { input_tokens: input, total_output_tokens: output, reasoning_output_tokens: 0, tokens_per_second: 50 } } })}\n\n`);
      } else {
        r.write(`data: ${JSON.stringify({ choices: [{ delta: { content: text }, finish_reason: 'stop' }] })}\n\n`);
        r.write(`data: ${JSON.stringify({ choices: [], usage: { prompt_tokens: input, completion_tokens: output } })}\n\n`);
        r.write('data: [DONE]\n\n');
      }
      r.end();
    });
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  return { url: `http://127.0.0.1:${server.address().port}/v1`, state, release: () => release(), close: () => { release(); server.closeAllConnections(); server.close(); } };
}

module.exports = { start, reply };
