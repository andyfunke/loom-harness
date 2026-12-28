"""CC-01.1 in the serial Genesis host. Horus owns claims, reads and advancement."""
import hashlib,json,os,uuid
from pathlib import Path
from materialize import dispatch,pkg
from convergence import advance

PORTS={'megistus.testgen':'megistus.testgen',
       'megistus.root_integration_testgen':'megistus.root_integration_testgen',
       'megistus.lower_plan':'megistus.plan','megistus.lower_code':'megistus.code',
       'megistus.gates':'megistus.wire_gate'}
def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def recover(h,f,stall):
    rail=json.loads((dispatch.REF/'pantheon-rail.json').read_bytes())
    spec=rail['recovery']
    op=f['operator']
    need(op in PORTS and PORTS[op] in spec['origins'],'missing_binding')
    need(isinstance(stall,dict) and all(stall.get(x) for x in
         ['history','obstruction','controls','negative','imminent','epochal','alternative']),'incomplete convergence frame')
    need(isinstance(stall['history'],list) and len(stall['history'])>=2,'need settled attempt history')
    need(not h.man.get('allowance'),'exhausted: no separate child allowance')
    before=h.files()
    def current():
        need(hashfile(h.spec)==f['revision']==h.digest and h.files()==before,'reconcile changed premise')
    current()
    need(f.get('ticket') and str(f['ticket']).isalnum(),'unsafe occurrence')
    frame=dict(run=f['run'],epoch=f['job'],node=PORTS[op],caller=f['address'],occurrence=f['ticket'],
        attempt=f['attempt'],authority_revision=h.digest,evidence_revision=digest([before,stall]),
        ancestors=stall.get('ancestors',[]),obstruction=stall['obstruction'],history=stall['history'])
    identity={k:frame[k] for k in spec['identity']}
    journal={'frame':frame,'stall':stall,'before':before,'operator':op}
    def mark(phase):
        ref=h.run.put('recovery.'+phase,dict(journal))
        name=h.work/'records'/(f['ticket']+'-cc-'+phase)
        name.parent.mkdir(exist_ok=True)
        try:
            with name.open('x') as out:
                json.dump(ref,out);out.flush();os.fsync(out.fileno())
        except FileExistsError:raise ValueError('reconcile claimed occurrence')
        h.event('recovery.'+phase,ticket=f['ticket'],reference=ref)
    def exchange(phase,q,role,send,validate,mode='worker'):
        # Use the active Horus Ledger. The enclosing operator remains the only AST producer.
        book=h.run.receipts
        parent=book.of(f['ticket'],'execute')
        need(parent and not parent.closed,'unobserved recovery parent')
        where=dict(run=f['run'],address=f['address'],attempt=f['attempt'],revision=h.digest,
                   scope=f['scope'],operator=role,phase=phase,ticket=q['ticket'])
        x=book.open(q['ticket']+'/'+phase,['R.run','R.bound'],where,
                    'lovelace' if phase=='govern' else 'horus' if mode=='script' else 'trismegistus',
                    parent=parent.id,mode=mode)
        q['required_return']='Inside value echo ticket, binding, consumed true, evidence of what you read, and the requested result. Echo program on intervention.'
        try:
            h.run._receipt_refs(book,x,'request',q)
            result=send()
            book.judge(x,'R.run','PASS')
            h.run._receipt_refs(book,x,'reply',result)
            current()
            ok=(result.get('ticket')==q['ticket'] and result.get('consumed') is True
                and bool(result.get('evidence')) and validate(result))
            book.check(x,'R.bound',ok,'wrong recovery binding')
            need(ok,'wrong recovery binding')
            journal.setdefault('handshakes',{})[phase]=dict(exchange=x.id,parent=parent.id,
                request=x.refs['request'],reply=x.refs['reply'])
            return result
        except BaseException as error:
            book.judge(x,'R.run','FAIL',str(error))
            book.judge(x,'R.bound','FAIL',str(error))
            raise
        finally:
            book.close(x)

    def act(role,arg):
        current()
        if role==spec['decision']:
            mark('deciding')
            q=dict(f,binding=identity.copy(),convergence_frame=frame,current_observations=frame,
                stall=stall,approved_source=h.text,protected_files=before,
                procedure=str(pkg/'references/patrons/lovelace/PROCEDURE.md'),
                choices=(['observe'] if op=='megistus.gates' else ['fresh','other'])+spec['holds'],task='Assess settled obstruction and authority. Return binding, move, operand, expected, reason and fallback. Hold if insufficient.')
            answer=exchange('govern',q,role,lambda:h.ask(q,'-govern'),
                lambda v:v.get('binding')==identity and v.get('move') in q['choices'])
            need(answer.get('binding')==identity and all(answer.get(k) for k in
                ('move','operand','expected','reason','fallback')),'invalid Ada program')
            need(answer['move'] in q['choices'],'unbound movement')
            current()
            journal['decision']=answer
            journal['program']=digest(answer)
            mark('selected')
            return dict(identity,program=journal['program'],move=answer['move'])
        if role==spec['supervisor']:
            child=uuid.uuid4().hex
            journal['child']=child
            choice=journal['decision']
            # Fresh proposals receive the contract and indispensable negatives, never the spent candidate.
            q={k:f[k] for k in ('operator','scope','slice','sentences','procedure','revision','output') if k in f}
            q.update(ticket=child,binding=identity.copy(),program=arg['program'],move=arg['move'],
                     operand=choice['operand'],expected=choice['expected'],controls=stall['controls'],
                     negative=stall['negative'],promise=h.text)
            if arg['move']=='other':q['history']=stall['history']
            mark('claimed')
            current()
            wire=op=='megistus.gates'
            def intervene():
                if wire:
                    edges=read_edges(h)
                    return dict(ticket=child,consumed=True,evidence=digest(edges),
                                binding=identity,program=arg['program'],edges=edges)
                return h.ask(q,'-intervene')
            result=exchange('intervene',q,role,intervene,
                lambda v:v.get('binding')==identity and v.get('program')==arg['program'],
                'script' if wire else 'worker')
            current()
            need(result.get('binding')==identity and result.get('program')==arg['program'],'wrong child binding')
            journal['returned']=result
            mark('returned')
            return dict(identity,program=arg['program'],effect='returned',result=result)
        need(role==frame['node'] and arg['result']==journal['returned'],'foreign cursor')
        return arg['result']
    result=advance(rail,frame,{},act)
    need(isinstance(result,dict),'CC-01.1 held: '+str(result))
    current()
    return result,journal

def consume(h,f,proof,files):
    need(hashfile(h.spec)==h.digest,'stale authority')
    frame=proof['frame']
    need((frame['caller'],frame['occurrence'],frame['node'],frame['attempt'],frame['run'])==
         (f['address'],f['ticket'],PORTS[f['operator']],f['attempt'],f['run']),'wrong receiving occurrence')
    paths=proof['returned']['files']
    need(len(set(paths))==len(paths)>0 and [str(h.work/p) for p in paths]==files,'wrong destination')
    actual={}
    for key in paths:
        dest=h.work/key
        need(hashfile(dest)==hashfile(h.work/'staging'/key),'recipient mismatch')
        actual[key]=hashfile(dest)
    proof['read']=dict(caller=f['address'],occurrence=f['ticket'],files=actual,scope=f['scope'])
    return h.run.put('recovery_effect',proof)


def matrix(h,observed=None):
    expected={x['id']:[x['from'],x['to']] for x in h.man['crossings']}
    need(len(expected)==len(h.man['crossings']),'duplicate crossing')
    rows=[x for x in h.proofs['report']['rows'] if x['test']=='wiring']
    need(all(x['status']=='green' for x in rows) and
         sorted(x['ends'] for x in rows)==sorted(expected.values()),'wire direction or multiplicity')
    edges=h.proofs.get('edges',{}) if observed is None else observed
    need(set(edges)==set(expected),'missing or extra edge reader')
    for name,data in edges.items():
        need(data['edge']==name.lower().replace(':','_') and data['root_tests']>0
             and data['modules']==h.modules,'reader binding')
    return expected

def read_edges(h):
    return {x['id']:h.wire(h.paths,x['id'].lower().replace(':','_')) for x in h.man['crossings']}

def wire_gate(h,f):
    # A missing read can be recovered. Never coach through a negative test or an extra edge.
    edges=h.proofs.get('edges',{})
    expected={x['id'] for x in h.man['crossings']}
    need(set(edges)<=expected,'uncommissioned edge')
    if set(edges)==expected:
        matrix(h)
        return None
    prior=h.run.state.get('wire_attempts',[])
    need(prior and all(x['revision']==f['revision'] for x in prior),'unsettled wire history')
    stall=dict(history=prior+[dict(missing=sorted(expected-set(edges)))],
               obstruction='missing joined edge receipts at independent qualification',
               controls=h.man['crossings'],negative=['Do not reuse absent observations'],
               imminent='reconstruct every missing edge observation',
               epochal='each frozen consumer discriminates its assigned crossing',alternative='observe frozen ROOT readers')
    result,proof=recover(h,f,stall)
    joined=matrix(h,result['edges'])
    need(all(result['edges'][k]==v for k,v in edges.items()),'protected edge changed')
    h.proofs['edges']=result['edges']
    proof['read']=dict(caller=f['address'],occurrence=f['ticket'],scope=f['scope'],matrix=joined)
    return h.run.put('recovery_effect',proof)
