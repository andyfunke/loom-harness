'use strict';
window.addEventListener('load', () => {
  const view = document.querySelector('iframe').contentWindow;
  const hud = document.createElement('footer');
  hud.id = 'throughway-hud';
  hud.dataset.tw = 'hud';
  hud.innerHTML = '<strong>Loom</strong><span data-tw="run"></span><span data-tw="state"></span>'
    + '<span data-tw="route"></span><span data-tw="grant">read-only</span>'
    + '<button data-tw="artifact">Artifact</button><button data-tw="construction">Construction</button>'
    + '<button data-tw="export" disabled title="Read-only session">Export recording</button>'
    + '<details><summary>Traffic</summary><div data-tw="traffic"></div></details>'
    + '<div data-tw="files"></div><output data-tw="selection"></output><output data-tw="diag"></output>';
  document.body.append(hud);
  const el = name => hud.querySelector('[data-tw="'+name+'"]');
  const text = (name,value) => { el(name).textContent = value; };
  let current, signature, ack;
  const bridge = window.throughway;
  function renderFiles(s) {
    text('selection','');
    const box = el('files');
    box.replaceChildren();
    if (!s.files?.length) box.textContent = 'No generated files';
    for (const file of s.files || []) {
      const row = document.createElement('button');
      row.textContent = file.path + ' · ' + String(file.digest || '').slice(0,12);
      row.dataset.path = file.path;
      row.onclick = async () => {
        if (current !== s) return;
        try {
          const bound = view.AtlasObservation.inspectFile({...file,run:s.run});
          const result = await bridge.select({...file,...bound,head:s.head,replay:s.replay});
          if (current !== s) return;
          if (!result.ok || !['run','path','digest','invocation','epoch','generation'].every(k=>result.data?.[k]===({...file,...bound})[k]))
            throw Error(result.error || 'Selection not verified');
          for(const button of box.children) button.setAttribute('aria-pressed',String(button===row));
          text('selection',[result.data.run,result.data.path,result.data.invocation || 'Invocation unknown'].join(' · '));
          text('diag','');
        } catch(e) { if(current===s) text('diag',e.message); }
      };
      box.append(row);
    }
  }
  function accept(s) {
    if (!s || !Array.isArray(s.files || []) || !Array.isArray(s.bindings || [])) throw Error('Invalid checkpoint');
    const key = JSON.stringify([s.run,s.revision,s.replay,s.head,s.displayed,s.status,s.files,s.construction?.records,s.artifact?.records,
      s.construction?.issues,s.artifact?.issues,s.construction?.sources,s.artifact?.sources,s.construction?.schema,s.artifact?.schema]);
    if (key !== signature) {
      const paired = s.construction && s.artifact;
      if (!paired && (s.construction || s.artifact)) throw Error('Incomplete report pair');
      if (!paired && ack) throw Error('Reports unavailable');
      ack = paired ? view.AtlasObservation.load(s) : null;
      current = s;
      signature = key;
      renderFiles(s);
    }
    text('run',s.run || 'No run');
    text('state',(s.replay?'Replay · ':'')+(s.status || 'unknown'));
    text('route',s.pairs?.length && ack?.revision!==ack?.boardRevision ? 'Historical pairs · route unbound' : s.route_label || 'Route unverified');
    const rates = (s.rates || []).map(r => [r.clock_domain,'events/s '+(r.events_per_s??'unknown'),'file effects/s '+(r.file_effects_per_s??'unknown')].join(' · '));
    text('traffic',['Head '+(s.head??'unknown'),'Displayed '+(s.displayed??'unknown'),'Gaps '+(s.gaps?.length??'unknown'),rates.join(' / ')||'Rates unknown',s.revision?'Source '+s.revision:'',ack?'Viewer '+ack.boardRevision:''].join(' · '));
    text('diag','');
    return ack;
  }
  window.Throughway = Object.freeze({...view.Throughway,importCheckpoint:accept,
    composition:()=>view.Atlas.capture(),fluxPairs:()=>structuredClone(current?.pairs||[])});
  for(const [i,id] of ['artifact','construction'].entries())
    el(id).onclick=()=>view.document.querySelectorAll('#lens button')[i].click();
  let attached;
  async function pull() {
    if (!bridge) { text('state','Offline');return; }
    try {
      const man=await bridge.manifest();
      if (!man.ok) throw Error(man.error);
      const snap=await bridge.snapshot();
      if (!snap.ok) throw Error(snap.error);
      if (snap.data.run!==man.data.run || snap.data.revision!==man.data.revision) throw Error('Source changed');
      const identity=JSON.stringify([man.data.run,man.data.replay,man.data.expiry]);
      if (attached && identity!==attached) { location.reload();return; }
      attached=identity;
      accept({...snap.data,replay:!!man.data.replay});
      text('grant','read-only');
    } catch(e) {
      text('state','Disconnected · last observation');
      text('diag',e.message);
      text('grant','Unavailable');
      if (e.message==='grant expired') return;
    }
    setTimeout(pull,500);
  }
  pull();
});
