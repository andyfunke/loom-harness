"""Windowless transport for the pinned native Genesis host on prepared Ubuntu."""
import base64
import io
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
import uuid
import zipfile

from .factory import load_script, sha


# The native CLI fixes capacity at one. Wider runs keep CLI preparation,
# then give the registered Host the approved Horus capacity directly.
PARALLEL = """
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path('recovery').resolve()))
import genesis
from materialize import dispatch, pkg, ROOT
work = ROOT/'runs'/sys.argv[1]
spec = work.with_suffix('.md')
plan = genesis.read(ROOT/'runs/plan.json')
approved = genesis.compose(ROOT/'runs/workshop', plan)
genesis.require(spec.read_bytes() == approved, 'Changed commission after preparation')
dispatch.verify(pkg)
pat = pkg/'references/patrons'
os.environ['SUPERGIT'] = str(pat/'supergit/scripts/supergit/hashing.py')
sys.path[:0] = [str(pat/'legis/scripts'), str(pat/'testgen'), str(pat/'archimedes')]
import slices
genesis.slices = slices
resume = len(sys.argv)>3 and sys.argv[3]=='resume'
host = genesis.Host(work, spec, resume)
genesis.require(host.cards == list(plan['cards']), 'Changed card order')
(host.run.resume if resume else host.run.run)(int(sys.argv[2]))
genesis.require(host.delivered and host.run.complete, 'No delivery')
genesis.write(work/'delivery.json', host.delivered)
host.event('DELIVERED', files=host.delivered['files'])
genesis.write(work/'audit.json', genesis.audit(work))
"""


def capacity():
    value = os.environ.get('LOOM_GENESIS_WORKERS', '1')
    if not re.fullmatch('[1-9][0-9]*', value):
        raise ValueError('LOOM_GENESIS_WORKERS must be a positive integer.')
    return int(value)


# No shell. All arguments are separate, and the child receives no model command.
# Closing the transport's stdin also retires the Linux process group on a hold.
SUPERVISOR = """
import os, pathlib, select, signal, subprocess, sys
root = pathlib.Path(sys.argv[1])
battery = root / 'battery'
if subprocess.check_output(['/usr/bin/git','-C',battery,'rev-parse','HEAD']).strip() != b'11dd53b0e8fdacfb362066a3314303fb65ce384b':
    raise SystemExit('Wrong False Battery revision')
if not all(os.access(root/'runtime/bin'/exe, os.X_OK) for exe in ('node','pyright')):
    raise SystemExit('Missing Node or Pyright')
os.environ.update(PATH=str(root/'runtime/bin')+':/usr/bin:/bin', FALSE_BATTERY_HOME=str(battery),
                  CONSTELLATION_LIGHTBOARD='off', PYTHONNOUSERSITE='1')
import fcntl
lock = open(root/'.loom-active', 'a')
fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
job_lock = open('../.genesis-active', 'a')
fcntl.flock(job_lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
cmd = [sys.executable,'-B','-u','recovery/genesis.py','runs/workshop','runs/plan.json',sys.argv[2]]
resume = len(sys.argv)>5 and sys.argv[5]=='resume'
build = cmd + ['--go'] + (['--resume'] if resume else []) if sys.argv[3] == '1' else [
    sys.executable,'-I','-B','-u','-c',sys.argv[4],sys.argv[2],sys.argv[3],*sys.argv[5:]]
for command in ((build,) if resume else (cmd, build)):
    proc = subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL)
    while proc.poll() is None:
        if select.select([sys.stdin],[],[],.2)[0]:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise SystemExit('Transport closed')
    if proc.returncode:
        raise SystemExit(proc.returncode)
"""


def read(path):
    if path.resolve(strict=True) != path:
        raise ValueError('Redirected Genesis input')
    return json.loads(path.read_bytes())


def inventory(folder):
    result = {}
    if folder.resolve(strict=True) != folder:
        raise ValueError('Redirected Genesis directory')
    for path in folder.rglob('*'):
        if path.resolve(strict=True) != path:
            raise ValueError('Indirect Genesis content')
        if path.is_file():
            result[path.relative_to(folder).as_posix()] = sha(path.read_bytes())
    return result


def checkpoint(work):
    """Only the native read-only reconciliation cases can be offered again."""
    state = read(work/'run.json')
    identity = state['identity']
    spec = work.with_suffix('.md')
    if (not state['started'] or state['complete'] or (work/'delivery').exists()
            or identity['execution']!=work.name or spec.resolve(strict=True)!=spec
            or sha(spec.read_bytes())!=identity['authority']):
        raise ValueError('Changed or completed Genesis session')
    pending = dict(state['active'])
    for held in state['deferred'].values():
        if not held.get('reconcile') or not held.get('active'):
            raise ValueError('Unresolved deferred work')
        pending.update(held['active'])
    if not pending or any(not re.fullmatch('[a-f0-9]{32}', t) for t in pending) or any(
            row.get('operator') not in ('megistus.gates','examiner.independent')
            or row.get('phase')!='execute' or row.get('run')!=work.name
            or row.get('revision')!=identity['authority'] for row in pending.values()):
        raise ValueError('No safe read-only Genesis checkpoint')
    return dict(tickets=sorted(pending), accepted=len(state['accepted']),
                checkpoint=sha((work/'run.json').read_bytes()))


def bind(host, directory, name, resume=None):
    if (directory.parent.parent != host.root/'jobs' or directory.name != 'host'
            or not re.fullmatch('genesis-[a-f0-9]{32}',directory.parent.name)
            or not re.fullmatch('Loom[a-zA-Z0-9]{1,44}',name)
            or directory.resolve(strict=True) != directory):
        raise ValueError('Unexpected Genesis workspace')
    bundle = Path(__file__).resolve().parent
    for source, dest in [('skills','skills'), ('recovery','recovery'), ('package','runs/package')]:
        expected = {k:v for k,v in inventory(bundle/source).items() if '__pycache__' not in Path(k).parts}
        if inventory(directory/dest) != expected:
            raise ValueError('Genesis payload mismatch in '+source)
    runs = directory/'runs'
    expected = {'workshop','package','plan.json'}
    if resume is not None:
        expected.update((name,name+'.md'))
    if {p.name for p in runs.iterdir()} != expected:
        raise ValueError('Unexpected Genesis workspace')
    if {p.name for p in directory.iterdir()} != {'skills','runs','recovery'}:
        raise ValueError('Unexpected Genesis host content')
    plan = read(runs/'plan.json')
    session = inventory(runs/'workshop')
    if not plan['approval'].strip() or session.get('draft.md') != plan['draft']:
        raise ValueError('Changed Workshop approval')
    binding = dict(draft=plan['draft'], plan=sha((runs/'plan.json').read_bytes()),
                   cards=list(plan['cards']), session=sha(json.dumps(session,sort_keys=True).encode()))
    if resume is not None:
        if binding['plan']!=resume['plan'] or binding['draft']!=resume['workshop']['sha256']:
            raise ValueError('Changed Genesis plan')
        binding.update(checkpoint(runs/name))
    return binding


def serve(host, work, ticket, revision, respond):
    if not re.fullmatch('[0-9a-f]{32}', ticket):
        raise ValueError('Invalid Genesis ticket')
    request = work/'inbox'/(ticket+'.json')
    answer = request.with_suffix('.answer')
    frame = read(request)
    if (frame['ticket'] != ticket or frame['revision'] != revision
            or frame['phase'] != 'execute' or answer.exists()):
        raise ValueError('Stale or duplicate Genesis request')
    if frame['operator'] == 'examiner.independent':
        reviewer = getattr(host, 'examine_genesis', None)
        if not reviewer or reviewer is respond:
            raise PermissionError('Independent examiner required. Preserved '+str(request))
        value = reviewer(work, frame.copy())
    elif frame['operator'] in ('hecate.enumerate','megistus.testgen','megistus.root_integration_testgen',
                                'megistus.lower_plan','megistus.lower_code', 'ariadne.audit', 'horus.flash'):
        value = respond(work, frame.copy())
    else:
        raise PermissionError('No bound Genesis recipient for '+frame['operator'])
    host.check()
    if read(request) != frame or answer.exists() or sha(work.with_suffix('.md').read_bytes()) != revision:
        raise ValueError('Genesis request changed during response')
    tmp = answer.with_suffix('.'+uuid.uuid4().hex+'.pending')
    with tmp.open('xb') as f:
        f.write(json.dumps(dict(ticket=ticket,value=value),allow_nan=False).encode())
    tmp.rename(answer)


def delivery(work):
    actual = read(work/'delivery.json')
    proof = read(work/'audit.json')
    audit = load_script('genesis_audit',Path(__file__).resolve().parent/
                        'skills/chiron-constellation/scripts/audit_session.py')
    state = read(work/'run.json')
    # Historical HOLD rows remain visible in completed native audits. Establish
    # release from the current examiner, gate, battery and recipient exchanges.
    if audit.audit(work) != proof:
        raise ValueError('Changed native audit')
    final = proof['exchanges'][-1]
    battery = state['false_battery'].get(final['ticket'],{})
    exams = [row for row in proof['exchanges'] if row['operator']=='examiner.independent']
    if not exams:
        raise ValueError('Missing independent examination')
    exam = read(work/'refs'/exams[-1]['reply'])['value']
    if (not state.get('complete') or not actual.get('battery')
            or not actual['files'] or inventory(work/'delivery') != actual['files']
            or final['operator']!='horus.deliver' or read(work/'refs'/final['reply'])['value']!=actual
            or battery.get('run')!=actual['battery'] or battery.get('verdict')!='PASS'
            or exam['candidate']!=actual['files'] or exam['verdict']!='PASS'
            or exam['unsatisfied'] or not exam['checks']):
        raise ValueError('Missing or changed native delivery')
    return dict(files=actual['files'], battery=actual['battery'], audit=proof['last_line_sha256'],
                contracts=proof['contracts'], unresolved=proof['unresolved'])


def transport(proc, host, work, respond, observe, log, offset=0):
    output = queue.Queue()
    def collect():
        try:
            for line in proc.stdout:
                output.put(line)
        finally:
            output.put(None)
    threading.Thread(target=collect,daemon=True).start()
    deadline = time.monotonic()+3600
    dispatched = {}
    while True:
        host.check()
        if time.monotonic() >= deadline:
            raise TimeoutError('Genesis time limit')
        try:
            raw = output.get(timeout=.2)
        except queue.Empty:
            continue
        if raw is None:
            break
        log.write(raw)
        events = work/'events.jsonl'
        if events.is_file():
            with events.open('rb') as stream:
                stream.seek(offset)
                for row in stream:
                    if not row.endswith(b'\n'):
                        break
                    offset += len(row)
                    event = json.loads(row)
                    if 'ticket' in event and 'phase' in event:
                        event['revision'] = sha(work.with_suffix('.md').read_bytes())
                        dispatched[event['ticket']] = event
                        observe(event['op'],'dispatch',event)
        if raw.startswith(b'AWAIT '):
            ticket = raw.decode('utf8').strip().rsplit('/',1)[-1]
            event = dispatched.get(ticket)
            if not event or not re.fullmatch('[0-9a-f]{32}',ticket):
                raise ValueError('Unbound Genesis exchange')
            frame = read(work/'inbox'/(ticket+'.json'))
            if (frame['operator'],frame['phase']) != (event['op'],event['phase']):
                raise ValueError('Mismatched Genesis operation')
            try:
                serve(host, work, ticket, event['revision'], respond)
            except Exception:
                observe(event['op'],'held',event)
                raise
            observe(event['op'],'returned',event)
    if proc.wait(timeout=5):
        raise RuntimeError('Genesis held. See '+str(log.name))
    return delivery(work)


def execute(host, key, *, directory, name, respond, observe, resume=None):
    from substrate import tool_identity, executable_digest
    home = os.environ.get('LOOM_GENESIS_HOME','')
    if not re.fullmatch(r'/[\w./-]+',home) or '..' in home.split('/'):
        raise ValueError('Set LOOM_GENESIS_HOME to the prepared Ubuntu directory containing battery and runtime.')
    path = Path(directory)
    binding = bind(host,path,name,resume)
    exe = (Path(os.environ['SystemRoot'])/'System32/wsl.exe').resolve(strict=True)
    identity = tool_identity(exe)
    digest = executable_digest(exe,identity)
    workers = capacity()
    argv = [str(exe),'-d','Ubuntu','--cd',str(path),'--exec','/usr/bin/python3',
            '-I','-B','-c',SUPERVISOR,home,name,str(workers),PARALLEL]
    if resume is not None:
        argv.append('resume')
    approve = getattr(host,'approve_genesis',None)
    packet = dict(parent=host.ctx.id,operation='genesis',workers=workers,executable=str(exe),
                  executable_sha256=digest,host=str(path),runtime=home,job=name,
                  resume=resume is not None,
                  scope='Run native Genesis, including generated Python and tests in Ubuntu.',**binding)
    if not approve or approve(packet) is not True:
        raise PermissionError('Genesis process approval required')
    host.check()
    if capacity()!=workers or bind(host,path,name,resume)!=binding or executable_digest(exe,identity)!=digest:
        raise PermissionError('Genesis inputs changed during approval')
    env = {k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','SYSTEMDRIVE','TEMP','TMP'}}
    offset = 0
    logfile = 'genesis.log'
    if resume is not None:
        offset = (path/'runs'/name/'events.jsonl').stat().st_size
        logfile = 'resume-'+uuid.uuid4().hex+'.log'
    with (path.parent/logfile).open('xb',buffering=0) as log:
        with subprocess.Popen(argv, cwd=path, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            try:
                host.event(key,'genesis','started',pid=proc.pid,parent=host.ctx.id)
                return transport(proc,host,path/'runs'/name,respond,observe,log,offset)
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()


def run(c, host, name, respond, *, resume=None):
    result = c.call('genesis',directory=str(host),name=name,respond=respond,observe=c.event,resume=resume)
    work = host/'runs'/name
    output = io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for rel, expected in sorted(result['files'].items()):
            source = work/'delivery'/rel
            if source.resolve(strict=True) != source or not source.is_relative_to(work/'delivery'):
                raise ValueError('Invalid delivery path')
            raw = source.read_bytes()
            if sha(raw) != expected:
                raise ValueError('Delivered file changed')
            archive.writestr(rel,raw)
    dest = Path(c.call('resource')['data_root'])/'exports'/(name+'.zip')
    digest = sha(output.getvalue())
    c.call('write',path=str(dest),data=base64.b64encode(output.getvalue()).decode())
    if c.call('hash',path=str(dest))['sha256']!=digest:
        raise ValueError('Export verification failed')
    item=dict(name=dest.name,path=str(dest),sha256=digest)
    c.state['artifacts'].append(item)
    return c.reply('Genesis delivered '+str(dest)+'\nNative audit counts '+json.dumps(result['contracts']),
                   artifact=item,genesis=result)
