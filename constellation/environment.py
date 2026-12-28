"""Project workspaces. Every nontrivial process uses the host approval channel."""
from pathlib import Path
import base64
import hashlib
import json


def workspace(conversation):
    base=Path(conversation.call('resource')['data_root']).resolve()/'exports'
    path=base/('project-'+hashlib.sha256(conversation.key.encode()).hexdigest())
    if base.resolve()!=base or path.resolve()!=path:raise PermissionError('Redirected workspace')
    path.mkdir(exist_ok=True)
    return path


def execute(c,argv,cwd,timeout=180):
    result=c.call('process',argv=list(map(str,argv)),cwd=str(cwd),timeout=timeout)
    for key in ('stdout','stderr'):
        result[key]=base64.b64decode(result[key]).decode('utf8','replace')
    c.event('environment','returned',dict(exit=result['exit'],pid=result['pid'],elapsed_ms=result['elapsed_ms']))
    if result['cancelled'] or result['timed_out'] or result['exit']:
        raise RuntimeError(result['stderr'][-1000:] or 'Process did not complete')
    return result


def prepare(c):
    path=workspace(c)
    env=path/'venv'
    binary=env/'Scripts'/'python.exe'
    if binary.resolve()!=binary:raise PermissionError('Redirected interpreter')
    if not env.exists():
        execute(c,[c.call('runtimes')['python'],'-I','-B','-m','venv','--without-pip',env],path)
    if not binary.is_file():raise ValueError('Incomplete project environment')
    return binary


def install(c,paths):
    # Local wheelhouse only. No package indexes, build backends or implicit downloads.
    if not paths or any(Path(p).suffix.lower()!='.whl' for p in paths):
        raise ValueError('Attach trusted Python wheels including all dependencies')
    binary=prepare(c)
    folder=workspace(c)
    wheels=[]
    for source in paths:
        raw=c.attachment(source)
        stage=folder/hashlib.sha256(raw).hexdigest()
        if stage.resolve()!=stage:raise PermissionError('Redirected wheel cache')
        stage.mkdir(exist_ok=True)
        target=stage/Path(source).name
        if target.resolve()!=target:raise PermissionError('Redirected wheel')
        c.call('write',path=str(target),data=base64.b64encode(raw).decode())
        wheels.append(target)
    execute(c,[binary,'-I','-B','-m','ensurepip','--default-pip'],folder)
    result=execute(c,[binary,'-I','-B','-m','pip','--isolated','install','--no-index',
                      '--no-deps','--disable-pip-version-check',*wheels],folder)
    execute(c,[binary,'-I','-B','-m','pip','--isolated','check'],folder)
    return result['stdout']


def run_python(c,text):
    binary=prepare(c)
    folder=workspace(c)
    program=folder/('run-'+hashlib.sha256(text.encode()).hexdigest()+'.py')
    if program.resolve()!=program:raise PermissionError('Redirected program')
    c.call('write',path=str(program),data=base64.b64encode(text.encode()).decode())
    return execute(c,[binary,'-I','-B',program],folder)


def container_argv(tools,args):
    provider=tools.get('docker') or tools.get('podman')
    if not provider:raise ValueError('Install Docker or Podman first')
    if not isinstance(args,list) or not args or not all(isinstance(s,str) and s for s in args) or args[0].startswith('-'):
        raise ValueError('Supply a JSON array with a local image and optional arguments')
    return [provider,'run','--pull=never','--rm','--network=none','--read-only','--cap-drop=ALL',
            '--security-opt=no-new-privileges','--pids-limit=128','--memory=512m',*args]


def tools(c):
    return {k:v for k,v in c.call('runtimes').items() if k not in ('docker','podman')}


def invoke(c,request,timeout=180):
    if not isinstance(request,dict) or set(request)!={'tool','arguments'}:
        raise ValueError('Expected tool and arguments')
    executable=tools(c).get(request['tool'])
    args=request['arguments']
    if not executable or not isinstance(args,list) or not all(isinstance(v,str) for v in args):
        raise PermissionError('Unregistered tool or arguments')
    return execute(c,[executable,*args],workspace(c),timeout)
