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

req=out/'requirements.txt'
req.write_bytes(b'loom-demo==2.0')
assets=[str(req),str(wheel)]
assert not send('/dependencies',attachments=assets)['ok']
req.write_bytes(b'loom-demo==1.0')
r=send('/dependencies',attachments=assets)
assert r['ok'],r
assert send('/python import loom_demo; print(loom_demo.number)')['text'].strip()=='17'
print('L23 project pins passed')
