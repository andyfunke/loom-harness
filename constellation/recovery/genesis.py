"""Approved Workshop to local Python delivery via registered Horus, Legis and Testgen."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from materialize import dispatch, pkg, ROOT
from audit_session import audit
from governor import Governor

def sha(data): return hashlib.sha256(data).hexdigest()
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,default=str))
def read(p): return json.loads(Path(p).read_bytes())
def require(ok,why):
    if not ok: raise ValueError(why)
def inventory(folder):
    return {str(p.relative_to(folder)):sha(p.read_bytes()) for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}

def retry_save(save):
    for n in range(9):
        try:
            return save()
        except PermissionError:
            if n==8: raise
            time.sleep(min(.02*2**n,.5))


class Host:
    def __init__(self,work,spec,resume,allowance=None):
        self.work,self.spec=work,spec
        self.loglock=threading.Lock()
        self.start=time.monotonic()
        self.segment=time.time_ns()
        self.text=self.spec.read_text(encoding='utf8')
        self.digest=sha(self.spec.read_bytes())
        self.man=slices.manifest(self.text,'constellation',authority=self.digest,execution=work.name)
        if allowance is not None:
            require(set(allowance)=={'calls','tokens','input','output'} and
                    all(type(n) is int and n>0 for n in allowance.values()),'invalid owner allowance')
            self.man['allowance']=allowance
        self.cards=self.man['cards']
        self.modules={c:re.search(r'^\| '+c+r' \| (\w+\.py) \|',self.text,re.M)[1] for c in self.cards}
        self.paths=[str(work/'own'/c) for c in self.cards]
        self.ports=[s for s in self.text.split('## Ports')[1].splitlines() if s.startswith('| ') and '`' in s]
        self.proofs={}
        self.frozen={}
        self.delivered=None
        if resume:
            require(read(work/'manifest.json')==self.man,'changed admission')
            self.proofs=read(work/'proofs.json') if (work/'proofs.json').exists() else {}
            require(not (work/'delivery').exists(),'inspect existing recipient before resume')
            if 'report' in self.proofs:
                require(read(work/'report/report.json')==self.proofs['report'],'changed report')
        else:
            work.mkdir()
            for p in self.paths: Path(p).mkdir(parents=True)
            self.gen=slices.admit(self.text,work/'ast','constellation')
            write(work/'manifest.json',self.man)
            self.event('genesis',gaps=self.gen['gaps'],cards=self.cards)
            require(not self.gen['gaps'],self.gen['gaps'])
        mods=dispatch.verify(pkg)
        actors={a:self.actor(a) for a in [*mods,'chiron-constellation','bound runner','independent examiner','bound reader']}
        self.governor=Governor(self.spec,self.measure,self.counsel)
        self.governor.recheck=self.recheck
        self.run=dispatch.bind(pkg,self.man,work,actors,governor=self.governor,record=self.record,tools=self.tools,
            lightboard_parent=getattr(self,'link',None),resume=resume,reconcile=self.reconcile,settings=dict(mechanical=False),snapshot=lambda f:sha(json.dumps(self.files(),sort_keys=True).encode()))
        if allowance:
            for op in set(self.run.book['operators']) | {'ada.checkpoint','horus.partial'}:
                self.run.binding.setdefault(op,{}).update(input=allowance['input'],output=allowance['output'])
        if resume:
            self.unchanged()
            if 'gate' in self.proofs:
                require(self.files()==self.proofs['gate'],'changed gated files')

    def unchanged(self):
        require(sha(self.spec.read_bytes())==self.digest and
                Path(self.run.spec_file()).read_bytes()==self.spec.read_bytes(),'changed source')
        for p,row in self.run.state['owned'].items():
            require(sha(Path(p).read_bytes())==row['sha'],'changed owned file')

    def reconcile(self,t,row):
        if row['operator'] not in ('megistus.gates','examiner.independent') or (self.work/'delivery').exists():
            return False
        self.unchanged()
        if row['operator']=='examiner.independent':
            require(self.files()==self.proofs['gate'],'changed examiner subject')
            self.proofs.pop('exam',None)
        self.event('reconcile-read-only',ticket=t,operator=row['operator'])
        return True

    def tools(self,actor,op):
        return ['Read','Write','Bash'] if op in self.run.settings['shell_operators'] else ['Read','Write']
    def event(self,op,**more):
        with self.loglock:
            row=dict(segment=getattr(self,'segment',None),at_ns=time.time_ns(),elapsed=round(time.monotonic()-self.start,3),op=op,**more)
            with (self.work/'events.jsonl').open('a') as f: print(json.dumps(row,default=str),file=f)
            print(row,flush=True)
    def save(self,key,value):
        require(re.fullmatch('[A-Za-z0-9_.-]+',key) and key not in ('.','..'),'unsafe key')
        p=self.work/'records'/key
        if p.exists():require(read(p)==value,'changed record '+key)
        else:write(p,value)
        return key
    def record(self,key):
        require(re.fullmatch('[A-Za-z0-9_.-]+',key) and key not in ('.','..'),'unsafe key')
        p=self.work/'records'/key
        if not p.is_file():return None
        raw=p.read_bytes()
        return dict(bytes=raw,sha256=sha(raw))
    def files(self):return {k:inventory(self.work/k) for k in ['own','tests']}
    def wire(self,paths,edge=""):
        # Re-execute the frozen ROOT suite against only these product roots.
        code="""import sys,unittest,json,io
sys.path[:0]=json.loads(sys.argv[1])
loader=unittest.TestLoader()
if sys.argv[3]:loader.testNamePatterns=['*_'+sys.argv[3]+'*']
suite=loader.discover(sys.argv[2])
result=unittest.TextTestRunner(stream=sys.stderr).run(suite)
if not result.wasSuccessful() or result.skipped or not result.testsRun:sys.exit(1)
print(result.testsRun)
"""
        r=subprocess.run([sys.executable,'-I','-B','-c',code,json.dumps(paths),str(self.work/'tests/ROOT'),edge],
                         text=True,capture_output=True,timeout=120,cwd=self.work)
        require(r.returncode==0,(r.stdout,r.stderr))
        return dict(edge=edge,root_tests=int(r.stdout.strip().splitlines()[-1]),modules=self.modules)

    def measure(self, frame, reply):
        """Read the returned record back from the host. Only joined checks establish downstream progress."""
        record=read(self.work/'records'/reply['evidence'])
        require(record['op']==frame['operator'] and record['phase']=='execute' and
                record['result']==json.loads(json.dumps(reply['value'])),'unresolved actor record')
        op=frame['operator']
        result=record['result']
        # A returned record establishes a local handoff. A failed settlement remains failed.
        local=True
        consumed=None
        effect=None
        witness={'record':reply['evidence']}
        if op in ('horus.wire','horus.root_join','horus.deliver'):
            wire=result['wire'] if op=='horus.deliver' else result
            effect=wire['root_tests']>0
            consumed=bool(wire['root_tests'])
            witness['wire']=wire
            if op=='horus.deliver':
                effect=effect and inventory(self.work/'delivery')==result['files']
        elif op=='horus.run_suite':
            report=read(self.work/'records'/result)
            consumed=bool(report['rows'])
            if frame.get('only'):
                effect=consumed and all(row['status']=='green' for row in report['rows'])
                witness.update(only=frame['only'],rows=len(report['rows']))
            else:
                effect=report['green'] and consumed
                witness['summary']=report['summary']
        elif op=='examiner.independent':
            effect=result['candidate']==self.files()['own'] and result['verdict']=='PASS'
            consumed=bool(result['checks']) and result['candidate']==self.files()['own']
            witness['candidate']=result['candidate']
            if result['verdict']=='FAIL' and result['unsatisfied']==reply.get('unsatisfied'):
                witness['unsatisfied']=result['unsatisfied']
        elif op=='horus.settle' and result['open']:
            local=False
            witness['open']=result['open']
        facts=dict(point=[local,effect,consumed],witness=witness,required=effect is False)
        if op in ('horus.root_join','horus.deliver'):
            facts['series']=['assembled ROOT checks',self.digest,self.proofs['gate']]
        if op=='horus.settle' and self.man.get('allowance'):
            remaining=self.man['allowance']['calls']-self.run.state['spend']['calls']
            cap=self.man['allowance']
            by_tokens=(cap['tokens']-self.run.state['spend']['tokens'])//(cap['input']+cap['output'])
            # Three closing reservations plus selection, dispatch and review.
            facts.update(remaining=min(remaining,by_tokens),cost=6)
        return facts

    def recheck(self,frame,reason):
        # Only a read-only assembly question has a bound independent re-observation here.
        if (frame['operator']!='horus.root_join' or reason['move'] not in ('trace','observe')
            or self.files()!=self.proofs.get('gate') or self.run.open_findings()
            or self.proofs.get('exam',{}).get('verdict')!='PASS'):
            return {}
        import crossing
        crossing.matrix(self)
        actual=self.wire(self.paths)
        if actual!=self.proofs['wire'] or not actual['root_tests'] or self.files()!=self.proofs['gate']:
            return {}
        return dict(point=[True,True,True],witness=dict(wire=actual,candidate=self.proofs['gate']))

    def counsel(self, frame, reason):
        # One decision per live ticket, before the delivery side effect.
        request=dict(frame,governance=reason,approved_source=str(self.spec),
                     current_files=self.files(),examiner=self.proofs.get('exam'),
                     central=(self.proofs.get('report') or {}).get('summary'))
        request['procedure']=str(pkg/'references/patrons/lovelace/PROCEDURE.md')
        original=self.files()
        request['consultation_options']=['daedalus.construct','janus.compare','hecate.sentences']
        response=self.ask(request, suffix='-ada')
        if response.get('decision')=='consult':
            import workshop
            target=response.get('patron')
            require(target in request['consultation_options'],'unbound consultation recipient')
            require(not self.man.get('allowance'),'child consultation needs its own authorized allowance')
            question=response.get('question') or response.get('reason')
            require(isinstance(question,str) and question.strip(),'missing discriminating question')
            call=dict(ticket=frame['ticket'],revision=self.digest,operator=frame['operator'],
                      target=target,question=question,governance=reason,approved=self.text,
                      examiner=self.proofs.get('exam'),central=request['central'])
            location=self.work/'consultations'/frame['ticket']
            answer=workshop.start(pkg,location,json.dumps(call,sort_keys=True),target,consultation=call,
                **(dict(respond=workshop.luna_exchange,review=workshop.luna_exchange)
                   if getattr(self,'luna',False) else {}))
            request['patron_return']=answer
            response=self.ask(request,suffix='-resolve')
            require(response.get('consumed_ticket')==answer['steps'][-1]['ticket'],
                    'unacknowledged Patron return')
            require(answer['recommendation']!='ask' or response['decision']=='hold','owner decision outstanding')
            response['consultation']=answer
            response['question']=question
            response['patron']=target
        require(self.files()==original and sha(self.spec.read_bytes())==self.digest,'edited during review')
        allowed=['accept','hold']
        if frame['operator']=='examiner.independent' and reason.get('observed',{}).get('witness',{}).get('unsatisfied'):
            allowed.append('heal')
        require(response.get('decision') in allowed and all(
            isinstance(response.get(k),str) and response[k].strip()
            for k in ('imminent','epochal','reason','next_trigger','alternative')),
            'missing semantic disposition')
        return response

    def luna_answer(self,base,frame,suffix):
        import swarm
        op=frame['operator']
        name=frame.get('scope','').partition(':')[2] or 'ROOT'
        exam=op=='examiner.independent' and not suffix
        context=dict(frame,approved=self.text,channel=suffix or op)
        for key in ('procedure','standing_rules'):
            if frame.get(key) and Path(frame[key]).is_absolute():
                path=Path(frame[key]).resolve(strict=True)
                if path.parent==self.work/'refs':
                    require(sha(path.read_bytes())==path.name,'changed instruction reference')
                else:
                    require(path.is_relative_to(pkg.resolve()),'unregistered procedure')
                context[key]=path.read_text(encoding='utf8')
        inputs=frame.get('inputs',{})
        if isinstance(inputs,dict):
            context['resolved']={k:self.run.read(v) for k,v in inputs.items()
                if isinstance(v,dict) and re.fullmatch('[0-9a-f]{64}',str(v.get('sha256','')))}
        for key in ('offenders','slice','tree','plan','cases'):
            ref=frame.get(key)
            if isinstance(ref,dict) and re.fullmatch('[0-9a-f]{64}',str(ref.get('sha256',''))):
                context[key]=self.run.read(ref)
        subject=None
        files={}
        if not suffix or suffix=='-intervene':
            for kind in (['own'] if exam else ['own','tests']):
                root=self.work/kind
                for rel,digest in inventory(root).items():
                    path=root/rel
                    if not exam and name!='ROOT' and Path(rel).parts[0]!=name:
                        continue
                    require(path.resolve()==path,'unsafe candidate')
                    data=path.read_bytes()
                    require(sha(data)==digest,'changed candidate')
                    files[path.relative_to(self.work).as_posix()]=data.decode()
        if exam:
            require({str(Path(k).relative_to('own')):sha(v.encode()) for k,v in files.items()}
                    ==frame['candidate'],'changed examiner inputs')
            subject=files
        else:
            context['products']=files
        guide=Path(__file__).with_name('Genesis.md').read_text(encoding='utf8')
        guide+='\nUse the channel named in frame.channel. Return only the requested value in the envelope. '
        if suffix in ('-ada','-resolve'):
            guide+='Decide accept, hold, consult or heal under the Ada rules. Do not perform the underlying operation.'
        elif exam:
            guide+='Exercise own/ locally. Report actual observations. Copy the candidate map exactly.'
        elif 'patch_stage' in frame or op.startswith('megistus.'):
            guide+=('For staging include value.files as a list and a separate top-level files object mapping '
                    'the same relative paths to complete UTF-8 text. Use forward slashes. No direct edits.')
        answer=swarm.invoke(base,context,guide,subject=subject)
        value=answer['value']
        bodies=answer.pop('files',{})
        if exam:
            require(any(c.get('exit_code')==0 for c in answer['commands']),'no completed examiner check')
        if bodies or (isinstance(value,dict) and 'files' in value):
            repair='patch_stage' in frame
            allowed={'megistus.testgen','megistus.root_integration_testgen','megistus.lower_plan','megistus.lower_code'}
            require((not suffix or suffix=='-intervene') and (op in allowed or (repair and op=='horus.flash')),
                    'unexpected file return')
            names=value['files']
            require(isinstance(bodies,dict) and bodies and isinstance(names,list) and
                    len(names)==len(bodies) and set(names)==set(bodies),'file set mismatch')
            prefix='tests' if 'testgen' in op else 'own'
            root=Path(frame['patch_stage']) if repair else self.work/'staging'
            for key,body in bodies.items():
                rel=Path(key)
                require(isinstance(body,str) and re.fullmatch(r'(own|tests)/[A-Za-z0-9]+/[A-Za-z0-9_][A-Za-z0-9_.-]*',key)
                        and rel.parts[0]==prefix and (rel.parts[1]==name or
                        (repair and name=='ROOT' and rel.parts[1] in self.cards))
                        and (root/rel).resolve()==root/rel and not (root/rel).exists(),'unsafe staging target')
            for key,body in bodies.items():
                dst=root/key
                dst.parent.mkdir(parents=True,exist_ok=True)
                with dst.open('xb') as out:
                    out.write(body.encode())
        return answer

    def ask(self,f,suffix=""):
        link=dispatch.lightboard_link
        if link.current() is None:
            return self._ask(f,suffix)['value']
        request={k:v for k,v in f.items() if not callable(v)}
        return link.perform("genesis.reply",dict(frame=request,suffix=suffix),
                            lambda x:self._ask(x['frame'],x['suffix']),
                            reader=lambda reply:reply['value'])

    def _ask(self,f,suffix=""):
        base=self.work/'inbox'/(f['ticket']+suffix)
        frame={k:v for k,v in f.items() if not callable(v)}
        frame['modules']=self.modules
        frame['crossings']=self.man['crossings']
        if f['operator']=='examiner.independent':
            frame['candidate']=self.files()['own']
        require(not base.with_suffix('.answer').exists(),'prewritten reply')
        import telemetry
        observation = telemetry.inbox_start(frame)
        write(base.with_suffix('.json'),frame)
        if getattr(self,'luna',False):
            response=self.luna_answer(base,read(base.with_suffix('.json')),suffix)
            with base.with_suffix('.answer').open('x',encoding='utf8') as out:
                json.dump(response,out)
        else:
            print('AWAIT',base,flush=True)
        while not base.with_suffix('.answer').exists():time.sleep(.35)
        response=read(base.with_suffix('.answer'))
        require(response['ticket']==f['ticket'],'wrong answer ticket')
        telemetry.inbox_return(observation, response)
        return response
    def patch_files(self,f):
        """Horus owns landing and rollback. A healer only supplies candidate copies."""
        tests=f['operator']!='horus.flash'
        prefix='tests' if tests else 'own'
        stage=self.work/'staging'/'healing'/f['ticket']
        before=self.files()
        value=self.ask(dict(f,patch_stage=str(stage),baseline=before))
        require(before==self.files() and sha(self.spec.read_bytes())==self.digest,'edited outside staging')
        names=value.get('files')
        require(isinstance(names,list) and names and len(set(names))==len(names),'missing or duplicate patch files')
        files={}
        for name in names:
            rel=Path(name)
            require(len(rel.parts)==3 and rel.parts[0]==prefix and rel.parts[1] in
                    (self.cards+(['ROOT'] if tests else [])) and
                    re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*',rel.name),'unsafe patch name')
            dst,src=self.work/rel,stage/rel
            require(src.resolve()==src and src.is_file() and dst.resolve()==dst and dst.is_file(),
                    'patch needs an existing target and a separate staged copy')
            require(src.read_bytes()!=dst.read_bytes(),'unchanged patch')
            files[str(dst)]=str(src)
        self.run.may_write(files,f['scope'],tests)
        return value,files

    def actor(self,actor):
        proof_lock=self.__dict__.setdefault("proof_lock",threading.Lock())
        def act(op,f):
            ticket=f['ticket']; phase=f['phase']; scope=f.get('scope','')
            name=scope.partition(':')[2] or 'ROOT'
            self.event(op,address=f.get("address"),phase=phase,scope=scope,tool=f.get('tool'),ticket=ticket)
            if phase=='execute': f['read_instruction']()
            if f.get('standing_rules'):Path(f['standing_rules']).read_bytes()
            if f.get('doctrine'):Path(f['procedure']).read_bytes()
            if f.get('revision')!=self.digest:raise ValueError('wrong revision')
            who=actor+'/'+op
            record=lambda kind,data,gate=None:self.save(ticket+'-'+kind+'-'+str(gate),dict(kind=kind,actor=who,
                ticket=ticket,revision=self.digest,gate=gate,verdict='PASS',evidence=data))
            reply=dict(ticket=ticket,actor=who,revision=self.digest)
            if f.get('agent'):reply['agent']=f['agent']['id']
            if actor=='lovelace':
                if f.get('operator')=='horus.deliver':
                    require(self.proofs.get('exam',{}).get('verdict')=='PASS','missing examination')
                decision=self.governor.decide(f)
                value=decision['evidence']
                reply.update({k:v for k,v in decision.items() if k!='evidence'})
            elif op=='hecate.enumerate':
                value=self.save(ticket+'-tree',self.ask(f))
            elif op=='horus.flash' or (op in ('megistus.testgen','megistus.root_integration_testgen') and f.get('mend') and f.get('ruling')):
                value,reply['files']=self.patch_files(f)
            elif op=='ariadne.audit' and f.get('survivor'):
                value=self.ask(f)
                reply.update({k:value[k] for k in ('cause','owner','why','gap','node','test') if k in value})
            elif op in ('megistus.testgen','megistus.root_integration_testgen','megistus.lower_plan','megistus.lower_code'):
                value=self.ask(f)
                recovery=None
                if 'stalled' in value:
                    import crossing
                    value,recovery=crossing.recover(self,f,value['stalled'])
                reply['files']=[]
                folder='tests' if 'testgen' in op else 'own'
                require(value['files'],'empty file return')
                for item in value['files']:
                    rel=Path(item)
                    require(len(rel.parts)==3 and rel.parts[:2]==(folder,name) and
                            re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*',rel.name),'wrong file scope')
                    src=self.work/'staging'/rel
                    dst=self.work/rel
                    require(src.resolve()==src and src.is_file() and dst.resolve()==dst and not dst.exists(),'unsafe or occupied file')
                    dst.parent.mkdir(exist_ok=True,parents=True)
                    shutil.copyfile(src,dst)
                    reply['files'].append(str(dst))
                if recovery:
                    value=dict(files=value['files'],recovery=crossing.consume(self,f,recovery,reply['files']))
            elif f.get('tool'):
                raise ValueError(f['tool'])
            elif op=='chiron.install':
                value={n:m['commit'] for n,m in dispatch.verify(pkg).items()}
            elif op=='horus.admit':
                require(sha(self.spec.read_bytes())==self.digest and self.run.packets,'source binding missing')
                value=dict(sha=self.digest,scope=self.cards,endpoint='local')
            elif op=='horus.port_contract':
                require(all(any('| '+c+' |' in x for x in self.ports) for c in self.cards),'port coverage')
                value=self.ports
            elif op=='horus.epochs':
                require(set(self.cards)<=set(self.run.packets),'unknown card');value=self.man
            elif op=='horus.swarm_dispatch':
                require(name in self.cards,'bad card');value=dict(owner=name,slice=self.run.packets[name][0],job=f['job'])
            elif op in ('horus.epoch_join','horus.epoch_qualify'):
                path=self.work/'own'/name/self.modules[name]
                compile(path.read_bytes(),str(path),'exec')
                require(self.run.state['born'][scope]['files'] and not self.run.state['born'][scope]['open'],'missing frozen tests')
                value=dict(module=sha(path.read_bytes()),tests=inventory(self.work/'tests'/name),scope='syntax and frozen inventory')
            elif op=='horus.wire':
                edge=scope.removeprefix('edge:')
                require(edge in [e['id'] for e in self.man['crossings']],'unknown edge')
                value=self.wire(self.paths,edge.lower().replace(':','_'))
                reply['files']=[]
                with proof_lock:
                    self.proofs.setdefault('edges',{})[edge]=value
                self.run.state.setdefault('wire_attempts',[]).append(dict(edge=edge,revision=f['revision'],ticket=ticket,reader=value))
            elif op=='horus.swarm_collect':
                value={c:inventory(Path(p)) for c,p in zip(self.cards,self.paths)}
                require(all(value.values()) and set(self.proofs.get('edges',{}))=={e['id'] for e in self.man['crossings']},'incomplete assembly')
            elif op=='horus.settle':
                def resolve(v):
                    return f['read_reference'](v) if isinstance(v,dict) and 'sha256' in v else v
                residuals=resolve(f.get('residuals'))
                value=dict(cut=list(resolve(f.get('cut',{}))),open=self.run.open_findings(),residuals=residuals)
            elif op=='horus.run_suite':
                from native_report import report
                body=report(f,self.work,self.man,self.modules,self.paths)
                self.proofs['wire']=self.wire(self.paths)
                value=self.save(ticket+'-report',body);reply['report']=value
                self.event('report',summary=body.get('summary'),green=body.get('green'))
                if not f.get('only'):self.proofs['report']=body
            elif op=='megistus.gates':
                import crossing
                wire_return=crossing.wire_gate(self,f)
                checks=self.judge()
                reply.update(claim=f['address'],records={})
                for key,(ok,proof) in checks.items():
                    require(ok,(key,proof));reply[key]='PASS';reply['records'][key]=record('gate',proof,key)
                value=dict(reply['records'])
                if wire_return:value['recovery']=wire_return
                self.proofs.pop('exam',None)
                self.proofs.pop('snapshot',None)
                self.proofs['gate']=self.files()
            elif op=='examiner.independent':
                value=self.ask(f)
                require(value['candidate']==self.files()['own'] and value['ticket']==ticket and value['checks'],'exam mismatch')
                require(value and self.files()==self.proofs['gate'],'independent evidence or identity missing')
                issues=value['unsatisfied']
                if value['verdict']=='FAIL':
                    require(isinstance(issues,list) and issues and all(
                        isinstance(i,dict) and all(isinstance(i.get(k),str) and i[k].strip()
                            for k in ('name','why')) and isinstance(i.get('epoch','ROOT'),str)
                        for i in issues),'missing examiner findings')
                    reply['unsatisfied']=issues
                    self.proofs.pop('snapshot',None)
                else:
                    require(value['verdict']=='PASS' and issues==[],'exam mismatch')
                # Horus validates the witness binding separately from the candidate verdict.
                reply['independent_witness']=record('witness',value);self.proofs['exam']=value
            elif op=='horus.root_join':
                require(self.proofs.get('exam',{}).get('verdict')=='PASS' and self.files()==self.proofs['gate'],'join changed')
                value=self.wire(self.paths)
            elif op=='horus.reduce':
                require(self.files()==self.proofs['gate'],'stale build')
                value=self.files();self.proofs['snapshot']=value
            elif op=='horus.deliver':
                require(self.proofs.get('exam',{}).get('verdict')=='PASS' and f['false_battery']['verdict']=='PASS'
                        and self.files()==self.proofs['snapshot']==self.proofs['gate'],'unqualified')
                dst=self.work/'delivery'
                dst.mkdir()
                for c in self.cards:
                    shutil.copytree(self.work/'own'/c,dst/c,ignore=shutil.ignore_patterns('__pycache__'))
                files=inventory(dst)
                require(files==self.proofs['snapshot']['own'],'recipient mismatch')
                value=dict(files=files,wire=self.wire([str(dst/c) for c in self.cards]),battery=f['false_battery']['run'])
                require(inventory(dst)==files and value['wire']==self.proofs['wire'],'changed recipient')
                reply['recipient_effect']=record('effect',value);self.delivered=value
            else:
                response=self.ask(f)
                value=response.pop('value')
                reply.update(response)
            with proof_lock:
                tmp=self.work/'proofs.tmp'
                write(tmp,self.proofs)
                retry_save(lambda:tmp.replace(self.work/'proofs.json'))
            key=self.save(ticket+'-'+phase,dict(op=op,phase=phase,actor=who,result=value))
            return dict(reply,output=f['output'],value=value,current=True,consumed=True,evidence=key)
        return act
    def judge(self):
        body=self.proofs['report'];rows=body['rows'];files=self.files()
        scopes=['card:'+c for c in self.cards]+['ROOT']
        marks={s:self.run.read(self.run.state['born'][s]['value']) for s in scopes}
        actual={(r['feature'],r['test']) for r in rows if r['test']!='wiring'}
        expected={(s.removeprefix('card:'),m['test']) for s in scopes for m in marks[s]['marks'] if m['verdict']=='ADMITTED'}
        clean=all(sha(Path(p).read_bytes())==d for b in marks.values() for p,d in b['files'].items())
        return {'G1':(all(m['marks'] for m in marks.values()) and all(self.modules[c] in inventory(Path(p)) for c,p in zip(self.cards,self.paths)),self.modules),
                'G2':(actual==expected and all(not m['open'] for m in marks.values()),dict(actual=sorted(actual),expected=sorted(expected))),
                'G3':(body['green'] and all(r['status']=='green' for r in rows) and not body.get('faults'),body['summary']),
                'G4':(self.wire(self.paths)==self.proofs['wire'],self.proofs['wire']),
                'G5':(clean and self.run.spec_file() and Path(self.run.spec_file()).read_bytes()==self.spec.read_bytes(),files),
                'G6':(not self.run.open_findings() and not self.run.state['deferred'] and not any(x['left'] for x in self.run.state.get('compiled',{}).values()),self.run.state.get('compiled',{}))}

def compose(session,plan):
    proof=audit(session)
    def value(step):
        return read(session/'refs'/step['reply'])['value']
    last=proof['exchanges'][-1]
    final=value(last)
    raw=(session/'draft.md').read_bytes()
    require(last['operator']=='janus.compare' and final['draft'].encode()==raw and final['residuals']==[],
            'need the audited final Janus draft')
    require(plan['approval'].strip() and plan['draft']==sha(raw),'approval must bind this draft')
    rules=next(value(x)['rules'] for x in reversed(proof['exchanges']) if x['operator']=='megistus.rules')
    cards=plan['cards']
    require(cards and len(set(c.lower() for c in cards))==len(cards),'ambiguous cards')
    seen=set()
    ports=[]
    epochs=[]
    targets={k:[] for k in rules}
    for c,b in cards.items():
        require(re.fullmatch('[A-Z][A-Za-z0-9]*',c) and c.upper()!='ROOT','bad card')
        deps=b['after']
        require(len(set(deps))==len(deps) and set(deps)<=seen and b['rules'],'order cards by dependency')
        seen.add(c)
        for k in b['rules']:targets[k].append(c)
        op=b['export']
        require(op.strip() and not re.search(r'[|~\r\n`]',op),'bad export')
        epochs.append(f"| {c} | {c.lower()}.py | {', '.join(deps) or 'none'} ~ {op} ~ {', '.join(b['rules'])} |")
        for consumer in [n for n,body in cards.items() if c in body['after']] or ['ROOT']:
            ports.append(f"| {c}To{consumer} | {c} | {consumer} | `{op}` |")
    require(all(targets.values()),'unassigned rule')
    text=raw.decode().replace('\r\n','\n')
    require(not re.search(r'^## (Epochs|Ports)\s*$',text,re.M),'existing construction tables')
    lines=[text,'','## Approved construction','', 'Owner approval',' '.join(plan['approval'].split()),'']
    for i,(k,v) in enumerate(rules.items(),1):
        require(isinstance(v,str) and v.strip(),'need prose rule values')
        lines.extend([f"R{i:02} \u2022 {k} \u2022 {', '.join(targets[k])}. {' '.join(v.split())}",''])
    lines.extend([f"R{len(rules)+1:02} \u2022 Integration \u2022 ROOT. Exercise all approved behavior across the published ports.",
                  '', '## Epochs','','| Epoch | Module | Contract |','|---|---|---|',*epochs,
                  '','## Ports','','| Port | Producer | Consumer | Operations |','|---|---|---|---|',*ports,''])
    if 'allowance' in plan:
        lines.extend(['## Declared execution allowance','',json.dumps(plan['allowance'],sort_keys=True),''])
    return '\n'.join(lines).encode()


def worker_options(cli):
    cli.add_argument('--luna',action='store_true',help='Send live inbox requests to Codex Luna')
    cli.add_argument('--capacity',type=int,default=1,help='Concurrent Luna slots available to Horus')


def configure_workers(host,args):
    require(args.capacity>0 and (args.luna or args.capacity==1),'parallel workers require --luna and positive capacity')
    host.luna=args.luna
    return args.capacity


def main():
    global slices
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('session',type=Path)
    cli.add_argument('plan',type=Path)
    cli.add_argument('ticket')
    cli.add_argument('--go',action='store_true')
    cli.add_argument('--resume',action='store_true')
    worker_options(cli)
    args=cli.parse_args()
    require(re.fullmatch('[A-Za-z][A-Za-z0-9]{1,48}',args.ticket),'bad ticket')
    work=ROOT/'runs'/args.ticket
    plan=read(args.plan)
    data=dispatch.lightboard_link.prepare(args.session.resolve(),plan,args.ticket,compose,workspace=work,resume=args.resume)
    dispatch.verify(pkg)
    pat=pkg/'references/patrons'
    os.environ['SUPERGIT']=str(pat/'supergit/scripts/supergit/hashing.py')
    sys.path[:0]=[str(pat/'legis/scripts'),str(pat/'testgen'),str(pat/'archimedes')]
    import slices
    manifest=slices.manifest(data.decode(),'constellation',sha(data),args.ticket)
    require(manifest['cards']==list(plan['cards']),'unexpected cards')
    spec=work.with_suffix('.md')
    if spec.exists():
        require(spec.read_bytes()==data,'changed commission, use fresh ticket')
    else:
        require(not args.resume,'missing approved specification')
        spec.write_bytes(data)
    print(spec,manifest,flush=True)
    if not args.go:return
    require(sys.platform=='linux','use a prepared Linux or WSL environment')
    require(os.environ.get('FALSE_BATTERY_HOME'),'set FALSE_BATTERY_HOME')
    host=Host(work,spec,args.resume,plan.get('allowance'))
    capacity=configure_workers(host,args)
    try:
        if args.resume:host.run.resume(capacity)
        else:host.run.run(capacity)
        require(host.delivered and host.run.complete,'no delivery')
        write(work/'delivery.json',host.delivered)
        host.event('DELIVERED',files=host.delivered['files'])
        write(work/'audit.json',audit(work))
        import lightboard_store
        lightboard_store.settle(host.run,work)
    finally:
        try:
            from run_report import report
            import tempfile
            with tempfile.NamedTemporaryFile(dir=work, delete=False, mode='w', encoding='utf8') as out:
                json.dump(report(work), out, sort_keys=True, indent=2)
            os.replace(out.name, work/'telemetry.json')
        except Exception as exc:
            print('Telemetry unavailable:', type(exc).__name__, file=sys.stderr)


if __name__=='__main__':
    main()
