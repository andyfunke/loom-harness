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


from constellation.application import Conversation
h.settings(dict(endpoint=external,model='R',remote=True))
h.settings(dict(endpoint=local,model='L',check_with=external))
class Delayed:
    def __init__(self,host,*args,**kw):self.host=host
    def request(self,*a,**kw):calls.append(self.host)
    def getresponse(self):
        if self.host=='review.invalid':
            pending.set()
            release.wait(10)
        r=io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=self.host))])).encode())
        r.status=200
        r.getheader=lambda k,d:d
        return r
    def close(self):pass
pending=threading.Event()
release=threading.Event()
calls=[]
with patch('http.client.HTTPConnection',Delayed),patch('http.client.HTTPSConnection',Delayed):
    done=queue.Queue()
    c.send(dict(id=uuid.uuid4().hex,op='input',text='Compare'),done.put)
    assert pending.wait(5)
    assert send(op='revoke',endpoint=external)['ok']
    release.set()
    held=done.get(timeout=10)
    assert not held['ok'] and 'Grant changed' in held['text']
    assert not send('/history')['messages']
    assert send('Repeat locally')['text']=='127.0.0.1'
    assert calls==['127.0.0.1','review.invalid','127.0.0.1']
print('L29 late reply held, local recovery passed')
