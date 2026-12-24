'use strict';
// Run: press a project's spec through the pinned engine. Every position shows who answered it, or "not filled".
// All text is set as text; nothing here is built from data as HTML.

const runState = { id: null, watching: false };

async function openRun() {
  const files = (state.project ? state.project.files : []).filter((f) => /\.md$/i.test(f.name));
  const models = await call('listModels');
  fillSelect($t('run-spec'), files.map((f) => ({ value: String(f.id), label: f.name })), files[0] ? String(files[0].id) : '');
  const def = models.find((m) => m.isDefault) || models[0];
  fillSelect($t('run-model'), models.map((m) => ({ value: String(m.id), label: `${modelName(m)} (${m.provider})` })), def ? String(def.id) : '');
  runStatus('');
  $t('run-positions').textContent = '';
  $t('run-report').textContent = '';
  $t('run-banner').hidden = true;
  $t('run-stop').hidden = true;
  runState.id = null;
  showView('run');
}

function runStatus(text) { $t('run-status').textContent = text; }

async function startRun() {
  const args = { projectId: state.projectId, fileId: Number($t('run-spec').value) || null, modelId: $t('run-model').value ? Number($t('run-model').value) : null };
  let r;
  try {
    r = await call('startRun', args);
  } catch (e) {
    if (/^needs approval/.test(message(e)) && confirm('Download the engine from raw.githubusercontent.com? It is pinned and every file is hash-checked.')) {
      r = await call('startRun', { ...args, approveDownload: true });
    } else { runStatus(message(e)); throw e; }
  }
  runState.id = r.id;
  $t('run-positions').textContent = '';
  $t('run-report').textContent = '';
  $t('run-banner').hidden = true;
  $t('run-stop').hidden = false;
  runStatus('running');
}

async function stopRun() {
  if (runState.id) await call('stopRun', { id: runState.id });
}

function drawPositions(positions) {
  const ol = $t('run-positions');
  ol.textContent = '';
  for (const p of positions) {
    const who = p.by === 'nobody' ? 'not filled' : p.by;
    ol.append(el('li', '', `${p.code}: ${who}${p.outcome ? ', ' + p.outcome : ''}`));
  }
}

function drawReport(run) {
  const box = $t('run-report');
  box.textContent = '';
  const v = run.report;
  if (!v) return;
  const line = (t) => box.append(el('p', '', t));
  line(v.headline);
  line(`Answered by code: ${v.counts.answered_by_code}. Answered by the model: ${v.counts.answered_by_model}. Not filled: ${v.counts.not_filled}.`);
  line(`Inference calls: ${v.inference.calls} (retries ${v.inference.retries}, refused ${v.inference.refused}, errors ${v.inference.errors})`);
  line(`Tokens in: ${v.tokens.input}, out: ${v.tokens.output}, thinking: ${v.tokens.reasoning}. Speed: ${v.speed.tps} tokens/s. Time: ${v.time.total_ms} ms`);
  const c = v.canaries;
  line(`Canaries: ${typeof c === 'string' ? c : `${c.total} raised by the report, changed tests ${c.tests_changed}`}`);
  const t = v.tests;
  line(`Tests: ${typeof t === 'string' ? t : `green ${t.green}, red ${t.red}, hollow ${t.hollow}, not run ${t.not_run}`}`);
  line(`Receipts: ${v.receipts}`);
  for (const g of v.gaps) line('Gap: ' + g);
}

async function refreshRun() {
  if (!runState.id) return;
  const run = await call('getRun', { id: runState.id });
  drawPositions(run.report ? run.report.positions.map((p) => ({ code: p.code, by: p.by === 'not filled' ? 'nobody' : p.by, outcome: p.outcome })) : run.positions);
  const ended = run.status !== 'running';
  $t('run-stop').hidden = ended;
  const banner = $t('run-banner');
  banner.hidden = !run.notFilled.length;
  if (run.notFilled.length) banner.textContent = `Stopped: ${run.notFilled[0]} is not filled yet. Nothing was passed.`;
  runStatus(ended ? (run.report ? run.report.headline : run.status) : 'running');
  if (ended) drawReport(run);
}

function onRunEvent(ev) {
  if (ev.runId !== runState.id) return;
  background(refreshRun);
}
