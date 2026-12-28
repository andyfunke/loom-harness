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


mode=os.getenv('LOOM_LIVE_TEST')
if mode not in ('local','remote','paired'):
    raise SystemExit('Set LOOM_LIVE_TEST to local, remote or paired. External modes can incur charges.')
routes=[]
def capture(event,args):
    if event=='http.client.send' and isinstance(args[1],bytes) and args[1].startswith(b'{'):
        payload=json.loads(args[1])
        routes.append([args[0].host,payload['model']])
sys.addaudithook(capture)
loopback=['127.0.0.1','loom-l25']
def select_local(**options):
    assert send(op='settings',endpoint=local,model=loopback[1],**options)['ok']
if mode=='local':
    select_local()
    reply=send('Reply with only the digits for the sum 2+3.')
    assert reply['ok'] and reply['text'].strip()=='5',reply['text'][:150]
    assert routes==[loopback],routes
    print('L25 local only',routes,'5')
