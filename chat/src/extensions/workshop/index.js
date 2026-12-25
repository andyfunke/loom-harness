'use strict';
const { validateManifest, bindings, predicates, terminal, primitives, check } = require('./manifest');
const [E,R,C,L,J]=primitives;
const builtins=[
  [/^triple\s+hecate[,\s]+twice\b/i, [E,E]],
  [/^triple\s+hecate(?:[,\s]+again)?\b/i,[E,R]],
  [/^(?:hecate[,\s]+)?expand\b/i,[E]],
  [/^(?:hecate[,\s]+)?reduce\b/i,[R]],
  [/^(?:hecate[,\s]+)?(?:re)?compose\b/i,[C]],
  [/^(?:tris)?megistus(?:[,\s]+lower)?\b/i,[L]],
  [/^jacquard(?:\s+the\s+resultant)?\b/i,[J]],
  [/^(?:generate|produce|finish)\s+(?:the\s+)?(?:governing|workshop|construction)\s+specification\b/i,[J]],
];
const uniq = xs => [...new Set(xs)];
const intersection = (a,b) => a == null ? b : b == null ? a : a.filter(x=>b.includes(x));
const ids = o=>Object.keys(o).filter(k=>o[k]?.active!==false);
function singleClause(text, skills) {
  let tail=String(text).trim().replace(/^please\s+/i,'');
  if (!tail || /[?\r\n]|~~~|\x60\x60\x60/.test(tail)) return null;
  const alias=ids(skills).flatMap(k=>uniq([k,skills[k].name,k.split('.').pop()].filter(Boolean).map(name=>name.toLowerCase())).map(name=>[name,k])).sort((a,b)=>b[0].length-a[0].length);
  const ops=[];
  while(tail) {
    let match;
    for (const [pattern,uses] of builtins) {
      const m=tail.match(pattern);
      if(m){ match=[m[0].length,uses]; break; }
    }
    if (!match) {
      const lower=tail.toLowerCase();
      const found=alias.filter(([name])=>lower.startsWith(name) && (!lower[name.length]||/[\s,;.!:]/.test(lower[name.length])));
      if(found.length) {
        check(found[1]?.[0]!==found[0][0],'Ambiguous skill. Select an explicit project binding.');
        match=[found[0][0].length,[found[0][1]]];
      }
    }
    if(!match) break;
    ops.push(...match[1]);
    check(ops.length<=64,'Workshop step budget exceeded');
    tail=tail.slice(match[0]).replace(/^[\s,;.!:→-]+/,'').replace(/^(?:and\s+)?then\s+/i,'').replace(/^and\s+/i,'');
  }
  if (!ops.length || /^(?:means?|is|was|are|has|said|told|does|did|why|how|what|when|would|will|can|could|thrice|once|twice|\d+x?|(?:two|three|four|five|six|seven|eight|nine|ten)\s+times?)\b/i.test(tail)) return null;
  return {ops,subject:tail.replace(/[.!]+$/,'')};
}

// Keep a subject that precedes another explicit instruction. Never infer a
// command from a later quoted sentence, a transcript or an attached object.
function recognize(text, skills) {
  if(typeof text!=='string'||/[?\r\n]|~~~|\x60\x60\x60|(?:^|\s)(?:user|assistant|claude|system):/i.test(text))return null;
  const clauses=text.trim().split(/[.;!]\s+/);
  if(clauses.length<=1) return singleClause(text, skills);
  check(clauses.length<=64,'Workshop step budget exceeded');
  const ops=[],subjects=[];
  for(const clause of clauses) {
    const parsed=singleClause(clause,skills);
    if(!parsed)return null;
    ops.push(...parsed.ops);
    if(parsed.subject && !/^converge$/i.test(parsed.subject))subjects.push(parsed.subject);
  }
  return {ops,subject:subjects.join('. ')};
}

// A bounded tree is flattened into serializable, occurrence-specific slots.
// Guard offsets point to the result BEFORE a branch, even after resumption.
function plan(text, skills={}, options={}) {
  const command=recognize(text,skills);
  if(!command) return null;
  const {ops,subject}=command;
  if(options.completedSpecification && !ops.includes(J)) ops.push(J);
  const steps=[], used=new Set();
  const active=ids(skills);
  let visits=0;
  function visit(list,scope,path) {
    let exits=[];
    for(const [index,n] of list.entries()){
      exits=[];
      check(++visits<=1024,'Workshop expansion budget exceeded');
      const slot=path+'/'+(n.id||index);
      if(n.if) {
        const at=steps.length;
        for(const [branch,want] of [['then',true],['else',false]]) {
          exits.push(...visit(n[branch],{...scope,guards:[...scope.guards,{at,predicate:n.if,want}]},slot+'/'+branch));
        }
      } else if(n.repeat) {
        const rounds=[];
        for(let r=0;r<n.max;r++) {
          const start=steps.length;
          const ends=visit(n.repeat,{...scope,guards:[...scope.guards,{rounds:[...rounds],predicate:n.until}]},slot+'/'+r);
          for(const i of ends) steps[i].loops.push({predicate:n.until,final:r===n.max-1});
          exits.push(...ends);
          rounds.push([start,steps.length]);
        }

      } else {
        const {use}=n;
        const skill=active.includes(use) && skills[use];
        const nested=!primitives.includes(use) && skill?.manifest;
        check(primitives.includes(use)||skill,'Unknown operation '+use);
        if(nested) {
          check(!scope.stack.includes(use),'Cyclic skill dependency '+use);
          const m=validateManifest(nested);
          check(scope.stack.length<8,'Depth budget exceeded');
          const stack=[...scope.stack,use], start=steps.length;
          const transform=intersection(scope.transform,m.echelon?.transform);
          const read=intersection(scope.read,m.echelon?.read);
          check(!transform || transform.length,'No common transform jurisdiction');
          check(!read || read.length,'No common read jurisdiction');
          const params=bindings(m,n.parameters);
          const prerequisites=m.dependencies||[];
          check(prerequisites.every(k=>active.includes(k)),'Missing pinned skill dependency');
          exits=visit(m.steps,{...scope,stack,transform,read,
            prerequisites:uniq([...scope.prerequisites,...prerequisites]),
            preserve:uniq([...scope.preserve,...m.preserve||[]]),
            frames:[...scope.frames,{id:use,params,purpose:m.purpose,inputs:m.inputs,outputs:m.outputs,subject:n.subject,target:n.target}],
          },slot+'/'+use);
          check(steps.length-start<=(m.limits?.steps||64),'Composition step budget exceeded');
          for(let i=start;i<steps.length;i++) {
            check(steps[i].stack.length-scope.stack.length<=(m.limits?.depth||8),'Composition depth budget exceeded');
            if(exits.includes(i) && m.witnesses?.length) steps[i].witnesses=uniq([...steps[i].witnesses,...m.witnesses]);
          }
        } else {
          check(!n.parameters || !Object.keys(n.parameters).length,'Cannot bind undeclared parameters');
          check(steps.length<64,'Workshop step budget exceeded');
          if(use===terminal) check(!scope.guards.length && scope.stack.length<=1,'Jacquard must be terminal in the outer commission');
          const aliases=use===E||use===R||use===C ? ['triple-hecate'] : use===L ? ['trismegistus'] : use===J ? ['jacquard'] : [];
          if(use!==C && primitives.includes(use)) aliases.push('supergit');
          const skillIds=uniq([...scope.stack,...scope.prerequisites,...(primitives.includes(use)?aliases.filter(k=>active.includes(k)):[use])]);
          for(const key of skillIds)used.add(key);
          exits.push(steps.length);
          steps.push({use,path:slot,subject:n.subject||subject,target:n.target,...scope,skillIds,witnesses:[],loops:[]});
        }
      }
    }
    return exits;
  }
  visit(ops.map(use=>({use,parameters:primitives.includes(use)?{}:options.parameters})),{guards:[],stack:[],frames:[],preserve:[],prerequisites:[],transform:options.transform,read:options.read},'root');
  check(!steps.slice(0,-1).some(s=>s.use===terminal),'Jacquard must be terminal');
  for(let i=1;i<steps.length;i++) if(steps[i].use===E && steps[i-1].use===E && !steps[i].stack.length) steps[i].awaitReduction=true;
  return {steps,skillIds:[...used],subject,policy:'workshop-v1',awaitReduction:steps.reduce(pendingAfter,!!options.awaitReduction)};
}

function pendingAfter(previous, step) {
  return step.use===R ? false : Boolean(step.awaitReduction||previous);
}

function decision(steps,i,results=[]) {
  const held=reason=>({action:'held',reason});
  const skip={action:'skip'};
  for(const g of steps[i].guards||[]){
    if(g.rounds) {
      const seen=new Set();
      for(const [a,b] of g.rounds) {
        const result=results.slice(a,b).filter(Boolean).at(-1);
        if(!result) return held('Missing loop result');
        const ok=predicates[g.predicate](result);
        if(ok===undefined) return held('Missing observation for '+g.predicate);
        if(ok) return skip;
        const meaning=result.text.trim().replace(/\s+/g,' ');
        if(result.changed===false||seen.has(meaning)) return held('Loop stopped without progress');
        seen.add(meaning);
      }
    } else {
      const prev=results.slice(0,g.at).filter(Boolean).at(-1);
      if(!prev) return held('Missing predecessor for '+g.predicate);
      const ok=predicates[g.predicate](prev);
      if(ok===undefined) return held('Missing observation for '+g.predicate);
      if(ok!==g.want) return skip;
    }
  }
  return {action:'run'};
}

module.exports={plan,validateManifest,pendingAfter,decision,...require('./responses')};
