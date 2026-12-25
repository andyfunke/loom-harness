'use strict';

// No executable expressions or generic evaluator. Predicates read only an
// observed predecessor from this invocation.
const predicates = {
  hasRules: r => /^\s*(?:- )?R\d+\.\s+\S/m.test(r.text),
  hasGaps: r => Array.isArray(r.evidence?.gaps) ? r.evidence.gaps.length > 0 : undefined,
  noGaps: r => Array.isArray(r.evidence?.gaps) ? !r.evidence.gaps.length : undefined,
  changed: r => r.changed,
  unchanged: r => r.changed == null ? undefined : !r.changed,
};
const terminal = 'jacquard';
const primitives = ['hecate.expand','hecate.reduce','hecate.compose','megistus.lower',terminal];
const record = x => x && typeof x === 'object' && !Array.isArray(x);
const words = x => typeof x === 'string' && x.trim().length > 0;
const names = x => Array.isArray(x) && x.every(words);
const within = (x,n) => Number.isInteger(x) && x >= 1 && x <= n;
const check = (ok, reason) => { if (!ok) throw new Error(reason); };
const qualified = /^[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)+$/;
const id = /^[a-zA-Z][\w.-]*$/;
const parameter = (type, value) => type === 'integer' ? Number.isSafeInteger(value) : typeof value === type;
const only = (o, keys) => check(record(o) && Object.keys(o).every(k => keys.includes(k)), 'Unsupported workshop fields');

function validateManifest(m) {
  only(m,['format','id','version','purpose','inputs','parameters','echelon','preserve','effects','steps','outputs','witnesses','limits','dependencies']);
  check(m.format===1 && words(m.id) && qualified.test(m.id) && !primitives.includes(m.id) && words(m.version), 'Expected format 1, qualified composition id and version');
  if (m.purpose !== undefined) check(words(m.purpose),'Invalid purpose');
  for (const k of ['inputs','outputs','preserve','witnesses','dependencies']) if (k in m) check(names(m[k]),'Invalid '+k);
  if ('effects' in m) check(Array.isArray(m.effects) && m.effects.length===0,'Workshop operations have no external effects');
  if ('echelon' in m) {
    only(m.echelon,['primary','read','transform']);
    if ('primary' in m.echelon) check(words(m.echelon.primary),'Invalid primary echelon');
    for (const k of ['read','transform']) if (k in m.echelon) check(names(m.echelon[k]),'Invalid scope '+k);
  }
  if ('limits' in m) {
    only(m.limits,['depth','steps']);
    for (const [k,n] of Object.entries(m.limits)) check(within(n,k==='depth'?8:64),'Invalid '+k+' budget');
  }
  if ('parameters' in m) {
    check(record(m.parameters),'Invalid parameters');
    for (const [name,p] of Object.entries(m.parameters)) {
      only(p,['type','default']);
      check(id.test(name) && ['string','integer','boolean'].includes(p.type) && (!('default' in p)||parameter(p.type,p.default)),'Invalid parameter '+name);
    }
  }
  const ids=new Set();
  function visit(list, nesting=0) {
    check(nesting<=8 && Array.isArray(list) && within(list.length,64),'Expected bounded nonempty steps');
    for(const [i,node] of list.entries()) {
      check(record(node),'Expected a step object');
      if ('use' in node) {
        only(node,['use','id','target','subject','parameters']);
        check(words(node.use) && id.test(node.use),'Invalid operation');
        if ('id' in node) {
          check(words(node.id) && id.test(node.id) && !ids.has(node.id),'Missing or duplicate step ID');
          ids.add(node.id);
        }
        for(const k of ['target','subject']) if(k in node) check(words(node[k]),'Invalid '+k);
        if ('parameters' in node) check(record(node.parameters),'Expected parameter bindings');
        check(node.use!==terminal || (!nesting && i===list.length-1),'Jacquard must be terminal');
      } else if ('if' in node) {
        only(node,['if','then','else']);
        check(Object.hasOwn(predicates,node.if),'Unknown predicate');
        visit(node.then,nesting+1);
        visit(node.else,nesting+1);
      } else {
        only(node,['repeat','until','max']);
        check(within(node.max,32) && Object.hasOwn(predicates,node.until),'Bounded repetition requires a predicate and maximum');
        visit(node.repeat,nesting+1);
      }
    }
  }
  visit(m.steps);
  return m;
}

function bindings(m, params={}) {
  const schema=m.parameters||{};
  check(record(params) && Object.keys(params).every(k=>Object.hasOwn(schema,k)),'Unknown parameter binding');
  return Object.fromEntries(Object.entries(schema).map(([k,p])=>{
    const value=Object.hasOwn(params,k) ? params[k] : p.default;
    check(parameter(p.type,value),'Missing or invalid '+k);
    return [k,value];
  }));
}
module.exports={validateManifest,bindings,predicates,terminal,primitives,check,record,words,names};
