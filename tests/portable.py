"""Sequential desktop acceptance tests. Supply a fresh disposable profile directory."""
import sys,os,threading,queue,uuid,json,hashlib,subprocess,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from loom import Channel
out=Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT',None)
c=Channel(out/'profile')
h=c.host
h.ctx.id='fixture'
h.ctx.stop=threading.Event()
h.ctx.stream=False
h.ctx.files=set()
def send(text='',op='input',**kwargs):
    q=queue.Queue()
    c.send(dict(id=uuid.uuid4().hex,op=op,text=text,**kwargs),q.put)
    return q.get(timeout=60)
def rejects(fn):
    try:fn()
    except (ValueError,PermissionError,FileNotFoundError):return
    raise AssertionError('Expected rejection')
local='http://127.0.0.1:1234/v1'
external='https://review.invalid/v1'


import zipfile
h.approve_process=lambda req:True
wheel=out/'loom_demo-1.0-py3-none-any.whl'
with zipfile.ZipFile(wheel,'w') as z:
    z.writestr('loom_demo.py','number=17')
    z.writestr('loom_demo-1.0.dist-info/WHEEL','Wheel-Version: 1.0\nGenerator: loom\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
    z.writestr('loom_demo-1.0.dist-info/METADATA','Metadata-Version: 2.1\nName: loom-demo\nVersion: 1.0\n')
    z.writestr('loom_demo-1.0.dist-info/RECORD','')
assert not send('/install-wheels',attachments=[str(out/'bad.txt')])['ok']
installed=send('/install-wheels',attachments=[str(wheel)])
assert installed['ok'],installed

snapshot=send('/export-environment')['artifact']
assert send('/restore-environment',thread='clean',attachments=[snapshot['path']])['ok']
assert send('/python import loom_demo;print(loom_demo.number)',thread='clean')['text'].strip()=='17'
bad=out/'altered.zip'
with zipfile.ZipFile(snapshot['path']) as z,zipfile.ZipFile(bad,'w') as dest:
    for name in z.namelist():
        dest.writestr(name,z.read(name) if name=='manifest.json' else b'bad')
assert not send('/restore-environment',thread='fresh',attachments=[str(bad)])['ok']
print('L20 dependency restore passed')

# LA02. A project import and an unrelated standalone program can both work
# while an exported dependency silently disappears.
import shutil
away=out/'relocated'
away.mkdir()
minimal={k:v for k,v in os.environ.items() if k.upper() in ('WINDIR','SYSTEMROOT','TEMP','TMP')}
def relocated(thread,source):
    reply=send('/exe '+source,thread=thread)
    assert reply['ok'],reply
    artifact=reply['artifact']
    program=Path(shutil.copy(artifact['path'],away))
    assert hashlib.sha256(program.read_bytes()).hexdigest()==artifact['sha256']
    return subprocess.check_output([program],cwd=away,env=minimal,timeout=60).strip()

assert relocated('clean','import loom_demo;print(loom_demo.number)')==b'17'
assert relocated('independent','import importlib.util;print(importlib.util.find_spec("loom_demo"))')==b'None'
digest=hashlib.sha256(wheel.read_bytes()).hexdigest()
cached=Path(snapshot['path']).parent/digest/wheel.name
assert cached.read_bytes()==wheel.read_bytes()
cached.write_bytes(b'substituted')
failure=send('/exe print(1)')
assert not failure['ok'] and 'Changed wheel' in failure['text'],failure
print('LA02 verified relocated dependency, isolation and substitution rejection')

from constellation.environment import package_wheels
def payload(name):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as wheelzip:
        wheelzip.writestr(name,b'data')
    # The Windows ZIP writer normalizes separators before serializing.
    return stream.getvalue().replace(name.replace('\\','/').encode(),name.encode())

def pack(*paths):
    with zipfile.ZipFile(io.BytesIO(),'w') as archive:
        package_wheels(archive,map(payload,paths))

rejects(lambda:pack('pkg/item.py','PKG/Item.py'))
rejects(lambda:pack('file','file/item.py'))
rejects(lambda:pack('pkg/../../escape.py'))
rejects(lambda:pack('pkg\\outside'))
rejects(lambda:pack('pkg.data/scripts/installer'))
print('LA02 conflicting and unsupported payloads rejected')
