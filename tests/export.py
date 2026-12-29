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


h.approve_process=lambda req:Path(req['argv'][0]).name.lower()=='csc.exe'
assert not send('/exe if ???')['ok']
result=send('/exe import hashlib; print(6*7)')
assert result['ok'],result.get('text')
artifact=result['artifact']
program=Path(artifact['path'])
assert len(program.name)<=len('0'*32+'-program.exe'),program
assert hashlib.sha256(program.read_bytes()).hexdigest()==artifact['sha256']
clean={k:v for k,v in os.environ.items() if k.upper() in ('WINDIR','SYSTEMROOT','TEMP','TMP')}
assert subprocess.check_output([program],cwd=out,env=clean,timeout=60).strip()==b'42'
print('L21 verified executable',program)


import urllib.request
html='<html><button onclick="this.textContent=42">Run</button></html>'
preview=send('/preview '+html)
uri=Path(preview['artifact']['path']).as_uri()
assert uri in preview['text'] and urllib.request.urlopen(uri).read()==html.encode()
print('L22 local preview bytes read from file URI')
