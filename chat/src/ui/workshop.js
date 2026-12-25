'use strict';
// All imported and model-provided text is rendered as text, never markup.
const workshopButton=(label,action)=>button(label,'workshop-action',()=>run(action),'quiet');
function workshopProgress(ev){
  const box=document.getElementById('workshop-history');
  box.hidden=false;
  box.textContent='Workshop · '+ev.step+' · '+(ev.index+1)+' of '+ev.count;
}
async function showWorkshop(chat){
  const box=document.getElementById('workshop-history');
  box.hidden=!chat.project_id;
  if(box.hidden)return;
  const data=await call('workshopHistory',{chatId:chat.id});
  if(state.chat!==chat)return;
  const d=el('details');
  const label=[data.pending?'Awaiting reduction':'Workshop',data.status,data.revision?.slice(0,10),data.compatibility].filter(Boolean).join(' · ');
  d.append(el('summary','',label));
  if(data.reason)d.append(el('p','',data.reason));
  if(!data.history.length)d.append(el('p','','Try “Triple Hecate twice”, “Hecate compose” or “Jacquard the resultant”. Manage skills in this project.'));
  for(const e of data.history.toReversed()){
    if(!e.text && !e.reason && !e.plan) continue;
    const item=el('details');
    const line=e.plan?e.plan.steps.map(s=>s.use).join(' → '):[e.use,e.revision?.slice(0,10),e.provider,e.status].filter(Boolean).join(' · ');
    item.append(el('summary','',line));
    if(e.draft)item.append(el('pre','',e.draft));
    if(e.text){
      item.append(workshopButton('Use this revision',async()=>{
        await call('workshopHistory',{chatId:chat.id,select:e.revision});
        await showWorkshop(chat);
      }),el('pre','',e.text));
    }
    item.append(el('pre','muted',e.reason||JSON.stringify(e.evidence||e.lock||{},null,2)));
    d.append(item);
  }
  box.replaceChildren(d);
}
async function renderLibrary(project){
  const box=document.getElementById('workshop-library');
  const invoke=(action,args={})=>call('workshopSkills',{project,action,...args});
  const {entries,disabled}=await invoke('list');
  if(state.projectId!==project)return;
  const header=el('h2','','Workshop');
  const bar=el('div','workshop-actions'), panel=el('div','workshop-panel');
  box.replaceChildren(header,bar,panel);
  async function refresh(action,args){
    await invoke(action,args);
    await renderLibrary(project);
  }
  async function preview(action,args){
    panel.textContent='Reading skill…';
    const s=await invoke(action,args);
    panel.textContent='';
    if(!s)return;
    panel.append(el('strong','',s.name),el('pre','',JSON.stringify({source:s.source,importedFrom:s.importedFrom,origin:s.origin,exposure:s.exposure,reads:s.reads,binding:s.binding,revision:s.revision,description:s.description,license:s.license,manifest:s.manifest,
      effects:s.effects,changes:s.changes,missing:s.missing,files:s.files},null,2)));
    if(s.instructions) panel.append(el('pre','',s.instructions));
    panel.append(workshopButton('Activate revision',()=>refresh('activate',{revision:s.revision})),workshopButton('Close',()=>{panel.textContent='';}));
  }
  function input(label,value=''){
    const field=el('input');field.placeholder=label;field.value=value;field.setAttribute('aria-label',label);return field;
  }
  bar.append(workshopButton(disabled?'Enable for all projects':'Disable for all projects',()=>refresh('toggle',{options:!disabled})));
  if(disabled)return;
  bar.append(workshopButton('Local folder',()=>preview('local')),
    workshopButton('GitHub',()=>{
      const repo=input('Owner/repository','andyfunke/triple-hecate'),ref=input('Branch, tag or SHA','main'),path=input('Skill subdirectory','skills/triple-hecate');
      panel.replaceChildren(el('strong','','Import from GitHub'),repo,ref,path,workshopButton('Inspect revision',()=>preview('github',{options:{repo:repo.value.trim(),ref:ref.value.trim(),path:path.value.trim()}})));
    }),workshopButton('Daedalus',()=>preview('daedalus')),
    workshopButton('Compose skill',()=>{
      const name=input('Name'),steps=input('Operations, separated by commas','hecate.expand, hecate.reduce, hecate.compose');
      const manifest=el('textarea');manifest.placeholder='Optional loom.json for branches, scope and budgets';
      const instructions=el('textarea');instructions.placeholder='Purpose, constraints and expected output';
      panel.replaceChildren(name,steps,instructions,manifest,workshopButton('Inspect recipe',()=>preview('recipe',{options:{name:name.value,instructions:instructions.value,manifest:manifest.value.trim()||undefined,steps:steps.value.split(',').map(s=>s.trim())}})));
    }));
  if(!entries.length)box.append(el('p','muted','Project chat understands Hecate, Megistus and Jacquard. Import a skill or compose your own to extend the workshop.'));
  for(const skill of entries){
    const row=el('div','workshop-actions'), pin=el('select');
    fillSelect(pin,skill.versions.map(value=>({value,label:value.slice(0,10)})),skill.revision);
    row.append(el('strong','',skill.name+(skill.active?'':' · disabled')),pin,
      workshopButton('Inspect',()=>preview('inspect',{revision:pin.value})),
      workshopButton('Export',()=>invoke('export',{revision:pin.value})));
    if(skill.active)row.append(workshopButton('Disable',()=>refresh('disable',{id:skill.id})));
    box.append(row);
  }
}
