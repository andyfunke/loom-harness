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
