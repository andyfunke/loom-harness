'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { DatabaseSync } = require('node:sqlite');
const { randomUUID } = require('node:crypto');
const { readFolder, github, collect } = require('./library-source');
const { document, parseObject, describe, verifyFiles, builtins, textOf } = require('./library-package');

const LOCK = 'loom.lock.json';
const check = (ok, label) => { if (!ok) throw Error(label); };
const reserved = new Set(['hecate','triple hecate','expand','reduce','compose','lower','megistus','recompose']);
const alias = s => s.trim().replace(/\s+/g,' ').toLowerCase();

function createLibrary({dataDir, fetcher = globalThis.fetch}) {
  const filename = path.join(dataDir, 'workshop-library.db');
  const generations = new Map();
  function transaction(project, action) {
    check(Number.isSafeInteger(project) && project>0, 'Invalid project');
    fs.mkdirSync(dataDir, {recursive:true});
    const db = new DatabaseSync(filename);
    try {
      db.exec('PRAGMA secure_delete=ON; BEGIN IMMEDIATE');
      db.exec('CREATE TABLE IF NOT EXISTS skills (project INTEGER, id TEXT, revision TEXT, details TEXT, files TEXT, binding TEXT, PRIMARY KEY(project,revision))');
      db.exec('CREATE TABLE IF NOT EXISTS selected (project INTEGER, id TEXT, revision TEXT, active INTEGER, PRIMARY KEY(project,id))');
      const value = action(db);
      db.exec('COMMIT');
      return value;
    } finally { db.close(); }
  }

  function catalog(db,p) {
    const rows = db.prepare('SELECT s.details, x.active FROM selected x JOIN skills s ON s.project=x.project AND s.revision=x.revision WHERE x.project=? ORDER BY x.id').all(p);
    const versions = db.prepare('SELECT id,revision FROM skills WHERE project=? ORDER BY rowid DESC').all(p);
    return rows.map(r=>{
      const info=JSON.parse(r.details);
      return {...info,active:!!r.active,versions:versions.filter(s=>s.id===info.id).map(s=>s.revision)};
    });
  }
  const list = p=>transaction(p, db=>catalog(db,p));

  function pack(db,p,rev) {
    const row=db.prepare('SELECT * FROM skills WHERE project=? AND revision=?').get(p,rev);
    check(row,'Missing pinned revision '+rev);
    const item={info:JSON.parse(row.details),files:JSON.parse(row.files),binding:JSON.parse(row.binding)};
    check(item.info.revision===rev && item.info.id===row.id, 'Skill revision mismatch');
    verifyFiles(item);
    return item;
  }

  function resolve(db,p,ids,candidate) {
    const items=new Map(catalog(db,p).filter(s=>s.active).map(s=>[s.id,s]));
    if(candidate) items.set(candidate.id,candidate);
    const result=new Map(), visiting=new Set();
    function visit(id) {
      if(result.has(id)) return;
      check(!visiting.has(id) && visiting.size<32,'Circular or excessively deep skill dependency: '+id);
      const skill=items.get(id);
      check(skill,'Missing active skill dependency: '+id);
      const {binding}=pack(db,p,skill.revision);
      check(!skill.missing.length,'Missing skill resource: '+skill.missing.join(', '));
      visiting.add(id);
      for(const dependency of skill.dependencies) {
        if(!builtins.has(dependency)) visit(dependency);
      }
      for(const [nested,revision] of Object.entries(binding)) {
        check(items.get(nested)?.revision===revision,'Missing pinned dependency: '+nested+'@'+revision);
        visit(nested);
      }
      visiting.delete(id);
      result.set(id,skill.revision);
    }
    for(const id of ids) visit(id);
    return Object.fromEntries(result);
  }

  function stage(p,files,source,fallback) {
    check(!files.some(f=>f.path.toLowerCase()===LOCK && f.path!==LOCK),'Ambiguous portable lock path');
    const transport=files.find(f=>f.path===LOCK);
    const portable=transport && parseObject(textOf(transport));
    files=files.filter(f=>f.path!==LOCK);
    let binding={};
    if(portable) {
      check(portable.format===1 && typeof portable.source==='string' && typeof portable.name==='string' &&
        /^(?:local|recipe|bundled|github:[\w.-]+\/[\w.-]+@[a-f0-9]{40}(?:\/.+)?)$/.test(portable.source),'Invalid portable lock');
      binding=portable.dependencies;
      check(binding && typeof binding==='object' && !Array.isArray(binding) && Object.entries(binding).every(([id,rev])=>/^[a-z0-9][a-z0-9_.-]*$/.test(id) && /^[a-f0-9]{64}$/.test(rev)),'Invalid dependency pins');
      fallback=portable.name;
    }
    const info=describe(files, source, fallback);
    info.importedFrom=source;
    if(portable) {
      // A lock supplied by a local directory cannot authenticate a GitHub publisher.
      const original=describe(files,portable.source,fallback);
      check(portable.revision===original.revision,'Edited portable skill. Remove loom.lock.json to import a fork.');
      info.origin={source:portable.source,revision:portable.revision};
      if(source==='local') { info.revision=portable.revision; info.source=portable.source; }
    }
    return transaction(p,db=>{
      const selected=catalog(db,p);
      const prior=selected.find(s=>s.id===info.id);
      info.replaces=prior?.source || null;
      const changed = new Map((prior?.digests||[]).map(d=>[d.path,d.hash]));
      info.changes=[];
      for(const d of info.digests) {
        if (changed.get(d.path)!==d.hash) info.changes.push((changed.has(d.path)?'Changed ':'Added ')+d.path);
        changed.delete(d.path);
      }
      for(const removed of changed.keys()) info.changes.push('Removed '+removed);
      const query='INSERT OR IGNORE INTO skills(project,id,revision,details,files,binding) VALUES(?,?,?,?,?,?)';
      db.prepare(query).run(p,info.id,info.revision,JSON.stringify(info),JSON.stringify(files),JSON.stringify(binding));
      const existing=pack(db,p,info.revision);
      check(JSON.stringify(existing.binding)===JSON.stringify(binding) || !portable,'Conflicting dependency lock. Select a different project.');
      const missing=info.dependencies.filter(d=>!builtins.has(d) && !selected.some(s=>s.active && s.id===d));
      return {...info,instructions:document(files).instructions,missing:[...info.missing,...missing],binding,exposure:'The selected provider receives skill instructions and the referenced text resources.'};
    });
  }

  function activate(p,rev) {
    return transaction(p,db=>{
      const {info}=pack(db,p,rev);
      const names=[alias(info.name),info.id];
      check(!names.some(n=>reserved.has(n)||n.startsWith('via.')||(builtins.has(n)&&n!=='jacquard')),'Reserved workshop name');
      for (const peer of catalog(db,p)) {
        if(peer.active && peer.id!==info.id) check(!names.includes(alias(peer.name))&&!names.includes(peer.id),'Conflicting skill name: '+peer.name);
      }
      resolve(db,p,[info.id],info);
      db.prepare('INSERT OR REPLACE INTO selected(project,id,revision,active) VALUES(?,?,?,1)').run(p,info.id,rev);
      return {...info,active:true};
    });
  }

  function stageRecipe(p,{name,manifest,instructions,steps}) {
    check(typeof name==='string' && !!name.trim() && !/[\r\n]/.test(name), 'A single-line name is required');
    const slug=alias(name).replace(/[^a-z0-9_]+/g,'-').replace(/^-+|-+$/g,'');
    const def=manifest || {format:1,id:'user.'+slug,version:'1.0.0',steps:(steps||[]).map((s,i)=>typeof s==='string'?{id:'s'+(i+1),use:s}:s)};
    const files=collect([['SKILL.md','---\nname: '+name+'\n---\n'+(instructions||'Apply the declared steps in order.')],['loom.json',typeof def==='string'?def:JSON.stringify(def,null,2)]]
      .map(([rel,text])=>({rel,size:Buffer.byteLength(text),data:Buffer.from(text)})));
    return stage(p,files,'recipe',name);
  }
  function exportSkill(p,rev,folder) {
    const {info,files,binding}=transaction(p,db=>{
      const item=pack(db,p,rev);
      const pins=resolve(db,p,[item.info.id],item.info);
      delete pins[item.info.id];
      return {...item,binding:pins};
    });
    check(path.isAbsolute(folder) && fs.lstatSync(folder).isDirectory(), 'Select an export directory');
    const output=path.join(fs.realpathSync(folder),info.id+'-'+rev.slice(0,12));
    for (const f of files) {
      const data=Buffer.from(f.bytes,'base64').toString('utf8');
      check(!/(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|sk-)[a-zA-Z0-9_-]{20,}|(?:[a-z]:[\\/]users[\\/]|\/(?:Users|home)\/)[^\\/\s]+\b)/i.test(data),
        'Remove private paths or credentials before export: '+f.path);
    }
    fs.mkdirSync(output);
    for(const file of files) {
      const dest=path.join(output,file.path);
      fs.mkdirSync(path.dirname(dest),{recursive:true});
      fs.writeFileSync(dest,Buffer.from(file.bytes,'base64'),{flag:'wx'});
    }
    const lock={format:1,name:info.name,source:info.source,revision:rev,dependencies:binding};
    fs.writeFileSync(path.join(output,LOCK),JSON.stringify(lock,null,2)+'\n',{flag:'wx'});
    return output;
  }
  return {
    list,activate,exportSkill,stageRecipe,
    stageLocal(p,folder) {return stage(p,readFolder(folder),'local',path.basename(folder));},
    stageDaedalus(p) {return stage(p,readFolder(path.resolve(__dirname,'../../extensions/daedalus')),'bundled','Daedalus');},
    async stageGithub(p,opts) {
      const before=generations.get(p);
      const {files,source}=await github(fetcher,opts);
      check(generations.get(p)===before,'Project was deleted during import');
      return stage(p,files,source,opts.path?.split('/').pop() || opts.repo.split('/')[1]);
    },
    lock(p,ids) {return transaction(p,db=>resolve(db,p,ids));},
    read(p,rev) {
      return transaction(p,db=>{
        const {info,files}=pack(db,p,rev);
        const content=document(files);
        check(!content.missing.length,'Missing skill resources: '+content.missing.join(', '));
        return {...info,...content};
      });
    },
    disable(p,id) {return transaction(p,db=>db.prepare('UPDATE selected SET active=0 WHERE project=? AND id=?').run(p,id).changes>0);},
    removeProject(p) {
      generations.set(p,randomUUID());
      transaction(p,db=>{
        db.prepare('DELETE FROM selected WHERE project=?').run(p);
        db.prepare('DELETE FROM skills WHERE project=?').run(p);
      });
    }
  };
}
module.exports={createLibrary};

