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


import http.server,time
spec=Path(__file__).with_name('double.jacquard.md')
received=threading.Event()
release=threading.Event()
calls=[]
class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        context=json.loads(payload['messages'][-1]['content'])
        calls.append((context['operator'],context['scope']))
        received.set()
        if len(calls)==1:
            release.wait(45)
            return
        self.send_error(503)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Server)
threading.Thread(target=server.serve_forever,daemon=True).start()
profile=out/'restart'
def start():
    return subprocess.Popen([sys.executable,'-B','-X','utf8',root/'loom.py','--headless','--data',profile],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def request(text,op='input',wait=True,**kwargs):
    proc.stdin.write(json.dumps(dict(op=op,id=uuid.uuid4().hex,text=text,**kwargs)).encode()+b'\n')
    proc.stdin.flush()
    if wait:return json.loads(proc.stdout.readline())
proc=start()
try:
    assert request('','settings',endpoint='http://127.0.0.1:'+str(server.server_port),model='fixture')['ok']
    entry=request('/admit',attachments=[str(spec)])['admission']
    assert request('/approve '+entry['sha256'])['ok']
    request('/build',wait=False)
    assert received.wait(40),calls
    proc.kill()
    proc.wait(10)
    release.set()
    job=entry['execution']
    folder=profile/'jobs'/job
    saved=json.loads((folder/'run.json').read_bytes())
    ticket=next(p.name for p in (folder/'inference').iterdir() if json.loads(p.read_bytes())['scope']==calls[0][1])
    assert saved['active'][ticket]['operator']=='hecate.enumerate' and saved['accepted']
    proc=start()
    pending=request('/jobs')['jobs'][0]
    assert pending['execution']==job and ticket in pending['tickets']
    # Horus can continue other independent scopes. A held scope must never be resent implicitly.
    for _ in range(5):
        count=len(calls)
        assert not request('/resume '+job)['ok']
        assert calls.count(calls[0])==1,calls
        pending=request('/jobs')['jobs'][0]
        assert ticket in pending['tickets']
        if len(calls)==count:break
    else:raise AssertionError('Unbounded recovery')
    assert not request('/retry '+job+' stale')['ok'] and len(calls)==count
    result=request('/retry '+job+' '+ticket)
    assert calls[count:]==[calls[0]],(calls,result['text'])
    assert result['status']=='held' and '503' in result['text'],result['text']
    print('Scope order',calls)
    after=json.loads((folder/'run.json').read_bytes())
    assert set(saved['accepted'])<=set(after['accepted'])
    print('L28 restored',job,ticket,'retained',len(saved['accepted']),'retry returned 503 and held')
finally:
    release.set()
    if proc.poll() is None:
        proc.kill()
        proc.wait(10)
    server.shutdown()
    server.server_close()
