'use strict';
const {digest} = require('./journal');
const ops = require('../../extensions/workshop');
const {randomUUID} = require('node:crypto');
const {admit} = require('../make/admission');

function host({store,library,stream,emit,active,now}) {
  const journal=store.workshop;
  function start(chatId,conn,retry) {
    const chat=store.getChat(chatId), project=chat.project_id;
    if (!project || store.getSetting('workshopDisabled')==='yes') return null;
    const messages=chat.messages, user=messages.findLast(m=>m.role==='user');
    if(!user) return null;
    let state=journal.read(chatId);
    const resume=retry && state.user===user.id;
    if(retry && !resume) return null;
    if(resume && state.status==='complete') throw Error('Already completed. Send a new instruction to repeat.');
    const skills=Object.fromEntries(library.list(project).filter(s=>s.active).map(s=>[s.id,s]));
    const plan=resume?state.plan:ops.plan(user.text,skills,{awaitReduction:state.pending});
    if(!plan) return null;
    const save=(fields,event,delivery)=>{
      state=journal.write(chatId,state,{...state,...fields,project},event,delivery);
    };
    if(!resume){
      const lock=library.lock(project,plan.skillIds||[]);
      const history=messages.filter(m=>m.id!==user.id && m.status==='done');
      const last=history.findLast(m=>m.role==='assistant');
      const files=store.projectFiles(project).filter(f=>!store.workshopDelivery(project,f.id));
      const inputs={instructions:store.tree().projects.find(p=>p.id===project).instructions,
        sources:files.map(({id,name,text})=>({id,name,text})),
        turns:messages.filter(m=>m.role==='user').map(m=>({id:m.id,text:m.text,files:m.attachments.map(({name,text,sha256})=>({name,text,sha256}))}))};
      if(user.attachments.some(a=>a.kind==='image')) throw Error('Workshop input needs a text description of the image.');
      const commission=JSON.stringify(inputs);
      const occurrence=randomUUID();
      const source=state.selected || (!state.lastAssistant || last?.id!==state.lastAssistant?last?.text:null) || state.artifact || plan.subject || '';
      const base=source===state.artifact?state.head:(source?digest(source):null);
      save({plan,base,user:user.id,lock,occurrence,commission,artifact:source,results:[],index:0,attempts:0,
        status:'queued',reason:'',selected:null,compatibility:null},
        {status:'queued',occurrence,plan,lock,commission,source,parent:base});
    }
    const messageId=store.addMessage(chatId,{role:'assistant',status:'streaming',created_ms:now(),model_label:conn.provider+'/'+(conn.model||'automatic')});
    const reply={chatId,controller:new AbortController(),finished:false};
    active.set(messageId,reply);
    let usage=null;
    function finish(status,error=''){
      if(reply.finished) return;
      reply.finished=true;
      active.delete(messageId);
      try{
        store.updateMessage(messageId,{status,error,text:status==='done'?state.artifact:error||'Workshop paused. Retry to resume.',
          finished_ms:now(),input_tokens:usage?.input??null,output_tokens:usage?.output??null});
      } finally {emit({type:'done',chatId,messageId});}
    }
    function fail(status,reason,draft){
      if(reply.finished) return;
      try{save({status,reason},{status,reason,draft,occurrence:state.occurrence,index:state.index});}
      finally{finish(status==='cancelled'?'stopped':'error',reason);}
    }
    reply.stop=()=>fail('cancelled','Stopped. Retry resumes from the last committed step.');
    async function execute(){
      const {steps}=plan;
      const pinned=Object.fromEntries(Object.entries(state.lock).map(([id,rev])=>[id,library.read(project,rev)]));
      while(state.index<steps.length){
        if(reply.finished) return;
        const i=state.index, step=steps[i], decision=ops.decision(steps,i,state.results);
        const identity={occurrence:state.occurrence,index:i,use:step.use,parent:state.base};
        if(decision.action==='held') return fail('held',decision.reason);
        if(decision.action==='skip'){
          save({index:i+1,results:[...state.results,null]},{...identity,status:'skipped'});
          continue;
        }
        if(state.attempts>=steps.length+5) return fail('held','Retry limit reached. Review the last accepted revision.');
        const assertGrants=()=>{
          const current=library.list(project);
          for(const id of Object.keys(state.lock)) if(!current.some(s=>s.id===id && s.active)) throw Error('Skill disabled: '+id);
        };
        assertGrants();
        const context={artifact:state.artifact,commission:state.commission,subject:plan.subject,skills:pinned};
        const prompt=ops.prompt(step,context);
        if(Buffer.byteLength(prompt.system+prompt.user)>512000) throw Error('Workshop inputs exceed 512 KB. Select a smaller scope. No sources were truncated.');
        const request={system:prompt.system,messages:[{role:'user',parts:[{type:'text',text:prompt.user}]}]};
        const started=now();
        const provider=conn.provider+'/'+conn.model;
        save({status:'running',attempts:state.attempts+1,reason:''},{...identity,status:'running',provider,request:digest(JSON.stringify(request))});
        emit({ type: 'workshop',chatId,messageId,step:step.use,index:i,count:steps.length});
        let raw='';
        const response=await stream(conn,request,reply.controller.signal,s=>{if(!reply.finished) raw+=s;},()=>{});
        if(reply.finished) return;
        if(response?.cut) throw Error('Provider reached its output limit. No partial revision was accepted.');
        assertGrants();
        if(response?.usage) usage={input:(usage?.input||0)+response.usage.input,output:(usage?.output||0)+response.usage.output};
        const result=ops.validate(step,raw,context);
        if(result.status==='held') return fail('held',result.reason||'Missing evidence',raw);
        const text=result.status==='unchanged'?state.artifact:result.text;
        if(!text?.trim()) throw Error('Empty workshop result');
        const revision=result.status==='unchanged'?state.base:digest(JSON.stringify([identity,text,state.lock]));
        let delivery,compatibility=null;
        if(step.use==='jacquard'){
          // Only project this revision's actual ancestry. Never export prompts or file contents.
          const lineage=[];
          let cursor=state.base;
          for(const e of journal.events(chatId).reverse()){
            if(!e.use || !e.revision || e.revision!==cursor) continue;
            lineage.unshift({occurrence:e.occurrence,index:e.index,use:e.use,revision:e.revision,
              parent:e.parent,status:e.status,ms:e.ms,input:e.usage?.input,output:e.usage?.output});
            cursor=e.parent;
          }
          lineage.push({...identity,revision,status:result.status,ms:now()-started,input:response?.usage?.input,output:response?.usage?.output});
          const receipt={revision,digest:digest(text),ruleMap:result.ruleMap,lineage};
          try{admit(text,receipt);compatibility='Ready for Run';}
          catch(e){receipt.hold=e.message;compatibility='Export only · '+e.message;}
          delivery={text,receipt};
        }
        save({artifact:text,index:i+1,results:[...state.results,result],head:revision,base:revision,status:'committed',
          pending:ops.pendingAfter(state.pending,step),compatibility:compatibility||state.compatibility,lastAssistant:messageId},
          {...identity,provider,revision,text,pending:ops.pendingAfter(state.pending,step),receipt:digest(raw),status:result.status,evidence:result.evidence,
            ms:now()-started,usage:response?.usage,compatibility},delivery);
      }
      save({status:'complete',pending:plan.awaitReduction||state.pending,lastAssistant:messageId},
        {status:'complete',occurrence:state.occurrence,revision:state.head});
      finish('done');
    }
    // Let the window receive the message id before any synchronous failure.
    setImmediate(()=>execute().catch(e=>fail('held',String(e.message||e))).catch(()=>{}));
    return {messageId};
  }
  return {start};
}
module.exports={host};
