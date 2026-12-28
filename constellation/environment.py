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
