'use strict';

(function () {
  const hud = document.createElement('div');
  hud.id = 'throughway-hud';
  hud.setAttribute('data-tw', 'hud');
  hud.style.cssText = 'position:fixed;z-index:99999;left:8px;right:8px;bottom:8px;background:#111;color:#eee;padding:8px 10px;font:12px/1.4 sans-serif;display:flex;gap:12px;flex-wrap:wrap;align-items:center';
  hud.innerHTML = '<strong data-tw="title">Throughway</strong>'
    + '<span data-tw="run">run: none</span>'
    + '<span data-tw="state">state: idle</span>'
    + '<span data-tw="head">H: 0</span>'
    + '<span data-tw="disp">D: 0</span>'
    + '<span data-tw="erate">events/s: 0</span>'
    + '<span data-tw="frate">file effects/s: 0</span>'
    + '<span data-tw="gaps">gaps: 0</span>'
    + '<span data-tw="route">Route unverified</span>'
    + '<span data-tw="grant">permission: read-only</span>'
    + '<button type="button" data-tw="artifact">Artifact</button>'
    + '<button type="button" data-tw="construction">Construction source</button>'
    + '<button type="button" data-tw="export" disabled title="Export needs an explicit grant">Export recording</button>'
    + '<div data-tw="files" style="flex-basis:100%"></div>'
    + '<div data-tw="empty">No generated files</div>'
    + '<div data-tw="diag" hidden></div>';
  document.body.appendChild(hud);

  const $ = (name) => hud.querySelector('[data-tw="' + name + '"]');
  let universe = 'artifact';
  let lastSnap = null;
  let camera = null;

  function text(el, value) { el.textContent = value == null ? '' : String(value); }

  let fileSig = '';
  function renderFiles(snap) {
    const box = $('files');
    const files = (snap && snap.files) || [];
    const sig = files.map((f) => f.path + ':' + f.digest + ':' + (f.invocation || '')).join('|');
    $('empty').hidden = files.length > 0;
    if (sig === fileSig) return;
    fileSig = sig;
    box.replaceChildren();
    for (const file of files) {
      const row = document.createElement('button');
      row.type = 'button';
      row.dataset.path = file.path;
      row.dataset.invocation = file.invocation || '';
      row.textContent = file.path + ' · ' + (file.digest || '').slice(0, 12);
      row.onmouseenter = row.onfocus = () => highlight(file);
      row.onclick = () => highlight(file, true);
      box.appendChild(row);
    }
  }

  function highlight(file, selected) {
    for (const row of hud.querySelectorAll('[data-path]')) row.style.outline = row.dataset.path === file.path ? '2px solid #8cf' : '';
    if (selected && file.invocation) text($('route'), (lastSnap && lastSnap.route_label) || 'Route unverified');
  }

  window.Throughway = {
    importCheckpoint(checkpoint) {
      if (!checkpoint || typeof checkpoint !== 'object') throw new Error('invalid checkpoint');
      const construction = checkpoint.construction;
      const artifact = checkpoint.artifact;
      if (construction) {
        if (construction.schema !== 'chiron.atlas.snapshot/v1' || !Array.isArray(construction.records)) throw new Error('invalid construction snapshot');
      }
      if (artifact) {
        if (artifact.schema !== 'chiron.atlas.snapshot/v1' || !Array.isArray(artifact.records)) throw new Error('invalid artifact snapshot');
      }
      const tree = checkpoint.tree || [];
      const bindings = checkpoint.bindings || [];
      if (!Array.isArray(tree) || !Array.isArray(bindings)) throw new Error('invalid tree or bindings');
      const same = lastSnap && lastSnap.head === checkpoint.head && lastSnap.displayed === checkpoint.displayed && lastSnap.status === checkpoint.status;
      if (!same && window.Atlas && construction && artifact) {
        try { Atlas.report('rha', construction); Atlas.report('artifact', artifact); } catch (err) {
          $('diag').hidden = false;
          text($('diag'), String(err.message || err));
          return;
        }
      }
      lastSnap = checkpoint;
      text($('run'), 'run: ' + (checkpoint.run || 'none'));
      text($('state'), 'state: ' + (checkpoint.status || 'idle'));
      text($('head'), 'H: ' + (checkpoint.head || '0'));
      text($('disp'), 'D: ' + (checkpoint.displayed || '0'));
      const rate = (checkpoint.rates && checkpoint.rates[0]) || { events_per_s: 0, file_effects_per_s: 0 };
      text($('erate'), 'events/s: ' + rate.events_per_s);
      text($('frate'), 'file effects/s: ' + rate.file_effects_per_s);
      text($('gaps'), 'gaps: ' + ((checkpoint.gaps && checkpoint.gaps.length) || 0));
      text($('route'), checkpoint.route_label || 'Route unverified');
      renderFiles(checkpoint);
    },
    composition: () => window.Atlas && Atlas.capture ? Atlas.capture() : null,
    fluxPairs: () => (lastSnap && lastSnap.pairs) || [],
  };

  $('artifact').onclick = () => { universe = 'artifact'; renderFiles(lastSnap || { files: [] }); };
  $('construction').onclick = () => { universe = 'construction'; };
  $('export').onclick = async () => {
    if (!window.throughway) return;
    await window.throughway.exportRecording();
  };

  async function pull() {
    if (!window.throughway) {
      text($('state'), 'state: offline');
      return;
    }
    const man = await window.throughway.manifest();
    if (!man.ok) {
      $('diag').hidden = false;
      text($('diag'), man.error || 'cannot attach');
      text($('grant'), man.error || 'grant expired');
      return;
    }
    text($('grant'), 'permission: ' + (man.data.permission || 'read-only') + ' · expiry ' + man.data.expiry);
    if (man.data.replay) text($('state'), 'state: Replay');
    const snap = await window.throughway.snapshot();
    if (snap.ok) window.Throughway.importCheckpoint(snap.data);
  }

  pull();
  setInterval(pull, 50);
})();
