'use strict';
const fs=require('node:fs');

function commands({store,dialog,library}) {
  const selected = new Map();
  async function directory() {
    const r=await dialog.showOpenDialog({properties:['openDirectory']});
    return !r.canceled && r.filePaths[0];
  }
  return {
    async workshopSkills({project,action='list',revision,id,options}){
      const check=()=>{if(!store.tree().projects.some(p=>p.id===project)) throw Error('Project unavailable');};
      check();
      const list=()=>library.list(project);
      let preview;
      switch(action){
      case 'list': return {entries:list(),disabled:store.getSetting('workshopDisabled')==='yes'};
      case 'toggle': store.setSetting('workshopDisabled',options?'yes':'no');return null;
      case 'local': {
        const path=await directory();
        if(!path) return null;
        check();
        preview=library.stageLocal(project,path);
        break;
      }
      case 'github': preview=await library.stageGithub(project,options); break;
      case 'recipe': preview=library.stageRecipe(project,options);break;
      case 'daedalus': preview=library.stageDaedalus(project);break;
      case 'disable':library.disable(project,id);return null;
      case 'inspect':
      case 'activate':
      case 'export': {
        if(!list().some(s=>s.versions.includes(revision)) && selected.get(project)!==revision) throw Error('Inspect this revision first');
        if(action==='inspect') return library.read(project,revision);
        if(action==='activate'){library.activate(project,revision);selected.delete(project);return null;}
        const path=await directory();
        if(path){check();library.exportSkill(project,revision,path);}
        return null;
      }
      default: throw Error('Unknown library action');
      }
      check();selected.set(project,preview.revision);
      return preview;
    },
    async workshopHistory({chatId,select}){
      const chat=store.getChat(chatId), journal=store.workshop;
      if(!chat.project_id) return null;
      let state=journal.read(chatId);
      const events=journal.events(chatId);
      if(select){
        const revision=events.find(e=>e.revision===select && e.text);
        if(!revision || state.status==='running') throw Error('Cannot select revision');
        state=journal.write(chatId,state,{...state,head:select,selected:revision.text,artifact:revision.text,status:'selected',user:null,pending:!!revision.pending,compatibility:null},{status:'selected',revision:select});
      }
      return {status:state.status,pending:state.pending,revision:state.head,reason:state.reason,
        compatibility:state.compatibility,history:events.map(({source,commission,...e})=>e)};
    },
    async exportSpecification({project,file}){
      const f=store.projectFiles(project).find(f=>f.id===file);
      if(!f || !store.workshopDelivery(project,file)) throw Error('No specification');
      const r=await dialog.showSaveDialog({defaultPath:f.name,filters:[{name:'Specification',extensions:['md']}]});
      if(!r.canceled) fs.writeFileSync(r.filePath,f.text);
      return null;
    }
  };
}
module.exports={commands};
