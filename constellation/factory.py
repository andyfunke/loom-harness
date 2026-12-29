"""Local Constellation intake, pinned Horus dispatch and evidence-bearing holds."""
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import os
import queue
import subprocess
import sys
import re
import threading
import tempfile
import uuid


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_emission(target, expected):
    """Keep the CodeGen byte contract across Windows text translation."""
    raw = target.read_bytes()
    if sha(raw) == expected:
        return
    source = raw.replace(b'\r\n', b'\n')
    if os.name != 'nt' or sha(source) != expected:
        raise ValueError('CodeGen digest mismatch')
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as prepared:
        prepared.write(source)
    try:
        os.replace(prepared.name, target)
    finally:
        Path(prepared.name).unlink(missing_ok=True)
    if sha(target.read_bytes()) != expected:
        raise ValueError('CodeGen delivery mismatch')


class EngineProcesses:
    """Keep Legis and CodeGen off the desktop JSON input stream."""
    TimeoutExpired = subprocess.TimeoutExpired

    @staticmethod
    def launch(start, args, **kwargs):
        if args[0] != sys.executable:
            raise ValueError('Unexpected engine runtime')
        return start([sys.executable, '-X', 'utf8', *args[1:]], stdin=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), **kwargs)

    @classmethod
    def run(cls, args, **kwargs):
        return cls.launch(subprocess.run, args, **kwargs)

    @classmethod
    def Popen(cls, args, **kwargs):
        return cls.launch(subprocess.Popen, args, **kwargs)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(uuid.uuid4().hex + '.pending')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    os.replace(tmp, path)


def load_script(name, path):
    entry = importlib.util.spec_from_file_location('loom_constellation_' + name, path)
    if entry is None or entry.loader is None:
        raise ImportError(str(path))
    module = importlib.util.module_from_spec(entry)
    entry.loader.exec_module(module)
    return module


class Factory:
    def __init__(self, resources):
        self.package = Path(resources['package'])
        self.skill = Path(resources['skill'])
        self.root = Path(resources['data_root']) / 'jobs'
        self.root.mkdir(parents=True, exist_ok=True)
        # Dispatch imports its siblings by name, including during later Horus calls.
        scripts = (self.skill / 'scripts').resolve()
        for name in ('telemetry', 'lightboard_link', 'lightboard_store', 'chiron',
                     'governor', 'run_report', 'rail_activity', 'correspondence',
                     'dispatch', 'workshop_ada', 'audit_session'):
            if name in sys.modules:
                origin = getattr(sys.modules[name], '__file__', None)
                if not origin or Path(origin).resolve() != scripts / (name + '.py'):
                    raise ImportError('Conflicting Constellation module: ' + name)
        sys.path[:] = [str(scripts), *(path for path in sys.path if path != str(scripts))]
        self.dispatch = load_script('dispatch', scripts / 'dispatch.py')
        self.modules = self.dispatch.verify(self.package)
        legis = self.package / 'references/patrons/legis/scripts'
        self.slices = load_script('slices', legis / 'slices.py')
        self.compiler = load_script('legis', legis / 'legis.py')
        self.slots = max(1, int(resources.get('worker_slots', 1)))

    def workshop(self, premise, first, respond, *, consultation=None, answer_to=None):
        """Run native SpecGen separately from resident construction and its approval."""
        if not callable(respond):
            raise ValueError('Missing Workshop transport')
        if consultation is not None and (not isinstance(consultation, dict) or not consultation.get('ticket')):
            raise ValueError('Missing consultation ticket')
        if consultation is None and first != 'daedalus.construct':
            raise ValueError('Standalone Workshop requires strict Daedalus intake')
        scripts = (self.skill / 'scripts').resolve()
        native = load_script('workshop', scripts / 'workshop.py')
        if answer_to is not None:
            prior = Path(answer_to).resolve()
            if (consultation is not None or prior.parent != self.root.resolve()
                    or not re.fullmatch('workshop-[0-9a-f]{32}', prior.name)):
                raise ValueError('Invalid Workshop session')
            premise = native.resume_premise(prior, premise)
        folder = self.root.resolve() / ('workshop-' + uuid.uuid4().hex)
        # Native start prints its terminal JSON. Limit capture to this private
        # module, never process stdout (shared with the desktop protocol).
        reports = []
        native.print = reports.append
        def start(forward):
            return native.start(self.package, folder, premise, first, forward,
                                consultation=consultation)
        result = self._granted(start, respond)
        if consultation is None:
            report, = reports
            result = json.loads(report)
            if result.get('build') is not False or result.get('workshop') not in native.STOPS:
                raise ValueError('Unexpected Workshop disposition')
        write_json(folder / 'result.json', result)
        return folder

    def procedure(self, module):
        item = self.modules[module]
        data = (self.package / item['entry']).read_bytes()
        if not any(v['path'] == item['entry'] and sha(data) == v['sha256'] for v in item['files'].values()):
            raise ValueError('Procedure revision changed')
        return data.decode('utf8')

    def admit(self, raw):
        execution = 'local-' + uuid.uuid4().hex
        job = self.root / execution
        job.mkdir()
        (job / 'source.md').write_bytes(raw)
        text = raw.decode('utf8')
        manifest = self.slices.manifest(text, 'resident', sha(raw), execution)
        gen = self.slices.admit(text, job / 'ast', 'resident')
        if gen['gaps'] or gen['unassigned']:
            raise ValueError('Admission held: ' + '; '.join(gen['gaps'] + gen['unassigned']))
        self.check_graph(manifest)
        program = self.compiler.compile_rail(manifest)
        store = self.slices.Store(job / 'ast')
        for name in gen['slices']:
            self.slices.packet(store, name)
        if len(gen['slices']) != 1 + len(manifest['cards']) + len(manifest['crossings']):
            raise ValueError('Inconsistent card or handoff multiplicity')
        write_json(job / 'manifest.json', manifest)
        write_json(job / 'rail.json', program)
        p = dict(sha256=sha(raw), execution=execution, cards=len(manifest['cards']),
                 edges=len(manifest['crossings']), instructions=len(program['nodes']),
                 genesis=self.slices.genesis(job / 'ast'))
        write_json(job / 'admission.json', p)
        return p

    @staticmethod
    def check_graph(manifest):
        cards = manifest['cards']
        if not cards or len(cards) != len(set(cards)):
            raise ValueError('Expected distinct epoch cards')
        pending = {c:set() for c in cards}
        for link in manifest['crossings']:
            pending[link['to']].add(link['from'])
        while pending:
            ready = {c for c, deps in pending.items() if not deps}
            if not ready:
                raise ValueError('Unresolved prerequisite cycle')
            pending = {c:deps-ready for c,deps in pending.items() if c not in ready}

    def inspect(self,p):
        if not re.fullmatch('local-[0-9a-f]{32}',p['execution']):
            raise ValueError('Invalid execution identifier')
        job=self.root/p['execution']
        statefile=job/'run.json'
        if not statefile.is_file():
            return dict(p,status='unstarted')
        state=json.loads(statefile.read_bytes())
        pending={k:v['operator'] for k,v in state.get('active',{}).items()}
        for lane in state.get('deferred',{}).values():
            pending.update({k:v['operator'] for k,v in lane.get('active',{}).items()})
        return dict(p,status='complete' if state.get('complete') else 'held',tickets=pending,
                    settled=len(state['accepted']),
                    deferred={n:v.get('reason') for n,v in state.get('deferred',{}).items()})

    def execute(self, p, raw, model, event, resume=False, retry=''):
        if not re.fullmatch('local-[0-9a-f]{32}', p['execution']):
            raise ValueError('Invalid job identity')
        job = self.root / p['execution']
        if sha(raw) != p['sha256'] or (job / 'source.md').read_bytes() != raw:
            raise ValueError('Changed source since approval')
        manifest = self.slices.manifest(raw.decode(), 'resident', sha(raw), p['execution'])
        if (json.loads((job/'manifest.json').read_bytes()) != manifest
                or self.slices.genesis(job / 'ast') != p['genesis']
                or json.loads((job/'rail.json').read_bytes()) != self.compiler.compile_rail(manifest)):
            raise ValueError('Changed admission since approval')
        if (job/'run.json').exists()!=resume:
            raise ValueError('Execution state does not match requested start or resume.')
        if resume:
            details=self.inspect(p)
            if details['status']!='held':
                raise ValueError('Only held runs may resume.')
            tickets=details['tickets']
            if not isinstance(tickets,dict) or (retry and retry not in tickets):
                raise ValueError('This ticket is not pending in the selected run.')
        if not resume:
            write_json(job/'binding.json',dict(authority=sha(raw),genesis=p['genesis'],
                                               program=sha((job/'rail.json').read_bytes())))
        elif json.loads((job/'binding.json').read_bytes())!=dict(authority=sha(raw),genesis=p['genesis'],
                                                              program=sha((job/'rail.json').read_bytes())):
            raise ValueError('The original execution binding changed.')
        def start(forward):
            adapter = Recipient(self, job, manifest, forward)
            adapter.run(resume,retry)
            if not adapter.result:
                raise RuntimeError('Host lost before terminal evidence. Inspect '+str(job))
            return adapter.result
        return self._granted(start, lambda name,*args: (model if name=='model' else event)(*args))

    @staticmethod
    def _granted(start, handle):
        channel = queue.Queue()
        def forward(*args):
            future = Future()
            channel.put((args, future))
            return future.result()
        # Native Horus workers ask the granting thread for capabilities. No raw host
        # context, credential, or thread-local grant is copied into model code.
        with ThreadPoolExecutor(max_workers=1) as pool:
            runner = pool.submit(start, forward)
            while not runner.done() or not channel.empty():
                try:
                    args, future = channel.get(timeout=.1)
                except queue.Empty:
                    continue
                try:
                    future.set_result(handle(*args))
                except Exception as exc:
                    future.set_exception(exc)
            return runner.result()


class Recipient:
    def __init__(self, factory, job, manifest, forward):
        self.factory, self.job, self.manifest = factory, job, manifest
        self.forward = forward
        self.result = None
        self.store = factory.slices.Store(job/'ast')
        self.lock = threading.Lock()

    def record(self, name):
        if not re.fullmatch('[0-9a-f]{32}-[a-z.-]+',name):
            return None
        p = self.job / 'records' / name
        if not p.is_file(): return None
        data = p.read_bytes()
        return dict(bytes=data, sha256=sha(data))

    def log(self, op, frame, status, **fields):
        row = dict(utc=datetime.now(timezone.utc).isoformat(), op=op, status=status,
                   ticket=frame['ticket'], phase=frame['phase'], scope=frame['scope'],
                   address=frame['address'], revision=frame['revision'], **fields)
        with self.lock, (self.job/'observations.jsonl').open('a', encoding='utf8') as f:
            f.write(json.dumps(row, ensure_ascii=False)+'\n')
        self.forward('event', op, status, row)

    def run(self,resume,retry):
        try:
            def reconcile(ticket,row):
                # A missing reply is never proof that a provider charge or write did not happen.
                pure={'chiron.install','horus.admit','horus.epochs','horus.port_contract',
                      'horus.swarm_dispatch','horus.settle','ada.checkpoint'}
                unsafe=(self.job/'effects'/ticket).exists()
                sent=(self.job/'inference'/ticket).exists()
                permit=(row['operator'] in pure and not unsafe and not sent)
                if ticket==retry and sent and not unsafe and not self.record(ticket+'-execute'):
                    permit=True
                self.forward('event','reconcile','repeat' if permit else 'held',
                             dict(ticket=ticket,operator=row['operator'],possible_request=sent,possible_write=unsafe))
                return permit
            actors = {a:self.actor(a) for a in [*self.factory.modules, 'chiron-constellation',
                                                'bound reader', 'bound runner', 'independent examiner']}
            self.engine = self.factory.dispatch.bind(
                self.factory.package, self.manifest, self.job, actors,
                record=self.record, tools=lambda actor, op:['Read','Write'],
                resume=resume,reconcile=reconcile)
            (self.engine.resume if resume else self.engine.run)(self.factory.slots)
            reason = 'No independent delivery receipt.'
        except Exception as exc:
            reason = str(exc)
        state = json.loads((self.job/'run.json').read_bytes()) if (self.job/'run.json').is_file() else {}
        self.result = dict(ok=False, status='held', job=self.job.name, accepted=len(state.get('accepted',{})),
                           text='Construction held · '+reason+'\nEvidence: '+str(self.job))
        write_json(self.job/'attempts'/(uuid.uuid4().hex+'.json'),self.result)
        write_json(self.job/'disposition.json', self.result)

    def tool(self,f,scope,reply):
        package=self.factory.package
        script=Path(f['script']['path']).resolve()
        adapter=package.parent/'recovery/engine_adapter.py'
        if sha(adapter.read_bytes())!='c636d4733f4f75cf4421988642157ea45b1d03b9b6a1dd3ecfa4dbd603f727b7':
            raise ValueError('Changed engine adapter')
        self.factory.dispatch.verify(package)
        relative=script.relative_to((package/'references/patrons').resolve()).as_posix()
        # Only input analysis and pure source generation. Oracle test execution
        # requires a separately isolated runner with an actual grant.
        if f['tool']=='english' and relative=='legis/scripts/english.py' and f.get('do')=='holes':
            if Path(f['folder']).resolve()!=(self.job/'rows').resolve():
                raise ValueError('Unexpected analysis path')
        elif (f['tool']=='engine' and relative=='codegen/engine.py'
              and re.fullmatch('[a-z][a-z0-9_]*',f.get('emit',''))):
            module='emit/'+f['emit']+'.py'
            if module not in self.factory.modules['codegen']['files']:
                raise ValueError('Unbound emitter')
            if f['emit']=='python' and not f.get('rows'):
                feature,_=self.engine.feature(f['scope'])
                if feature and not feature.get('operations') and not feature.get('opens') and not feature.get('port'):
                    raise ValueError('No Python operations to emit from rows. Use the approved plan.')
        else:
            raise RuntimeError('Isolated execution recipient required for '+relative)
        write_json(self.job/'effects'/f['ticket'],dict(operation=f['operator'],scope=scope))
        engine=load_script('adapter',adapter)
        engine.subprocess=EngineProcesses
        data=engine.execute(
            f,own_dir=self.job/'source'/sha(scope.encode()),spec=self.engine.spec_file(),
            language='python',paths=[self.job/'source'/sha(c.encode()) for c in self.manifest['cards']],
            tests_dir=self.job/'tests'/sha(scope.encode()),active=f.get('activity'),timeout=60)
        if data.get('error'):raise RuntimeError(data['error'])
        if f['tool']=='engine' and data.get('files'):
            declared=data['value']['files']
            if not isinstance(declared,dict) or len(declared)!=len(data['files']):
                raise ValueError('Missing CodeGen digests')
            for target,expected in zip(data['files'],declared.values()):
                verify_emission(Path(target),expected)
        reply.update({k:v for k,v in data.items() if k!='value'})
        return data['value']

    def actor(self, actor):
        def act(op, frame):
            self.log(op,frame,'dispatch',recipient=actor)
            try:
                if frame.get('standing_rules'): Path(frame['standing_rules']).read_bytes()
                if frame['revision'] != self.manifest['authority']:
                    raise ValueError('Stale worker revision')
                if frame['phase']=='execute':
                    frame['read_instruction']()
                reply = dict(ticket=frame['ticket'],actor=actor+'/'+op,revision=frame['revision'])
                if frame.get('agent'): reply['agent']=frame['agent']['id']
                value = self.perform(op, actor, frame, reply)
                name = frame['ticket']+'-'+frame['phase']
                write_json(self.job/'records'/name,dict(actor=actor,operator=op,result=value))
                self.log(op,frame,'returned',record=name)
                return dict(reply,output=frame['output'],current=True,consumed=True,value=value,evidence=name)
            except Exception as exc:
                self.log(op,frame,'held',cause=str(exc))
                raise
        return act

    def owned_bytes(self, card, kind, path):
        folder = self.job / kind / sha(card.encode())
        if path.parent != folder or path.resolve() != path or not path.is_file():
            raise ValueError('Missing or redirected construction file: ' + path.name)
        with self.engine.lock:
            owner = self.engine.state['owned'].get(str(path), {})
            raw = path.read_bytes()
            if owner.get('scope') != 'card:' + card or owner.get('sha') != sha(raw):
                raise ValueError('Unowned or changed construction file: ' + path.name)
        return raw

    def frozen_tests(self, card):
        with self.engine.lock:
            born = self.engine.state['born'].get('card:' + card, {})
            if (not born.get('files') or born.get('open')
                    or born.get('revision') != self.manifest['authority']):
                raise ValueError('Missing or incomplete frozen tests for ' + card)
            return {Path(p).name:self.owned_bytes(card, 'tests', Path(p)) for p in born['files']}

    def product(self, card):
        feature, _ = self.engine.feature('card:' + card)
        name = (feature or {}).get('path')
        if not name or Path(name).name != name or Path(name).is_reserved():
            raise ValueError('Missing or unsupported module declaration for ' + card)
        path = self.job / 'source' / sha(card.encode()) / name
        raw = self.owned_bytes(card, 'source', path)
        if not raw.strip():
            raise ValueError('Empty module: ' + name)
        if path.suffix.lower() == '.py':
            try:
                tree = ast.parse(raw, filename=name)
                compile(tree, name, 'exec')
            except SyntaxError as exc:
                raise ValueError('Invalid Python module: ' + name) from exc
            if not any(not isinstance(node, ast.Pass) and
                       not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
                       for node in tree.body):
                raise ValueError('Python module contains no implementation: ' + name)
        return dict(name=name, sha256=sha(raw), content=raw.decode('utf8'))

    def perform(self, op, actor, f, reply):
        if actor=='lovelace':
            if f['phase'] not in ('select','admit','review'):raise ValueError('Unknown checkpoint')
            if f['phase']=='review':
                r=f['result']
                if not (r.get('current') and r.get('consumed') and r.get('evidence') and not r.get('error')):
                    raise ValueError('Insufficient current evidence')
                if not self.record(r['evidence']):raise ValueError('Unresolved recipient evidence')
            reply.update(decision='dispatch' if f['phase']=='select' else 'accept',
                         imminent=f['output'],epochal=f.get('job') or 'qualification')
            return dict(address=f['address'],phase=f['phase'])
        if op=='chiron.install': return list(self.factory.dispatch.verify(self.factory.package))
        if op=='horus.admit':
            if sha((self.job/'source.md').read_bytes()) != f['revision']: raise ValueError('Source changed')
            return self.manifest
        if op=='horus.port_contract':
            rows=self.factory.slices.split((self.job/'source.md').read_bytes().decode())
            return [p['row'] for p in rows if p['kind']=='row' and p['columns'][0] in ('Port','Consumer')]
        if op=='horus.epochs':
            if set(self.manifest['cards'])-self.engine.packets.keys():raise ValueError('Unresolved epoch')
            return self.manifest
        if op=='horus.settle':
            def resolve(v):
                return f['read_reference'](v) if isinstance(v,dict) and 'sha256' in v else v
            return dict(cut=list(resolve(f.get('cut',{}))),open=self.engine.open_findings(),
                        residuals=resolve(f.get('residuals')))
        scope=f['scope'].partition(':')[2] or 'ROOT'
        if op=='horus.swarm_dispatch':
            return dict(owner=scope,slice=self.engine.packets[scope][0],job=f['job'])
        if op in ('horus.epoch_join','horus.epoch_qualify'):
            product = self.product(scope)
            tests = self.frozen_tests(scope)
            return dict(module=product['sha256'], tests={k:sha(v) for k,v in tests.items()},
                        scope='Python syntax and frozen inventory only' if product['name'].lower().endswith('.py')
                        else 'file and frozen inventory only')
        if f.get('tool'):
            return self.tool(f,scope,reply)
        if op not in ('hecate.enumerate','megistus.testgen','megistus.root_integration_testgen',
                      'megistus.lower_plan','megistus.lower_code'):
            raise RuntimeError('No qualified recipient for '+op+'. Retain current work.')
        ref,pieces = self.factory.slices.packet(self.store,scope)
        context:dict = dict(source=self.factory.slices.joined(pieces),operator=op,
                       instruction=f['reply_contract']['instruction'],scope=scope,
                       spec_lines=f.get('spec_lines'),sentences=f.get('sentences'),turned_back=f.get('turned_back'))
        if op.startswith('megistus.lower'):
            context['tests']={name:raw.decode('utf8') for name,raw in self.frozen_tests(scope).items()}
        if op=='megistus.lower_code':
            context['plan']=json.loads((self.job/'plans'/sha(scope.encode())).read_bytes())
            context['prerequisites']={edge['from']:self.product(edge['from'])
                                      for edge in self.manifest['crossings'] if edge['to']==scope}
        target = ('Return the case tree as JSON.' if op=='hecate.enumerate' else
                  'Return the plan as a JSON object.' if op=='megistus.lower_plan' else
                  'Return a JSON object mapping safe simple filenames to full UTF-8 text. No directories.')
        doctrine=Path(f['procedure']).read_text(encoding='utf8') if f.get('doctrine') else ''
        write_json(self.job/'inference'/f['ticket'],dict(operation=op,scope=scope))
        content=self.forward('model',[dict(role='system',content=doctrine+'\n'+target),
                                      dict(role='user',content=json.dumps(context,ensure_ascii=False))],op,f['ticket'])
        result=json.loads(content)
        if not isinstance(result,dict) or not result:raise ValueError('Expected a nonempty object')
        write_json(self.job/'effects'/f['ticket'],dict(operation=op,scope=scope))
        if op=='hecate.enumerate':
            key=f['ticket']+'-sentences'
            write_json(self.job/'records'/key,result)
            return key
        if op=='megistus.lower_plan':
            write_json(self.job/'plans'/sha(scope.encode()),result)
            return result
        folder=self.job/('source' if op=='megistus.lower_code' else 'tests')/sha(scope.encode())
        folder.mkdir(parents=True,exist_ok=True)
        if any(not re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+',n)
               or Path(n).is_reserved() or not isinstance(v,str) for n,v in result.items()):
            raise ValueError('Invalid model file response')
        files=[]
        for name,body in result.items():
            file=folder/name
            if file.is_symlink() or file.resolve().parent!=folder.resolve():
                raise ValueError('Invalid output location')
            file.write_text(body,encoding='utf8')
            files.append(str(file))
        reply['files']=files
        return dict(slice=ref,files=files)
