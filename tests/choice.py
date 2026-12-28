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

from constellation import intelligence as intel
from constellation.application import Conversation
h.settings(dict(endpoint=external,model='R',remote=True))
h.settings(dict(endpoint=local,model='L',check_with=external))
seen=[]
def select_local(q):
    seen.append(q)
    return dict(ticket=q['ticket'],value=dict(move='0',reason='independent local evidence',
        expected='local',alternative='1',next_trigger='changed observation',conflicts=[]))
def infer(op,**kw):
    if op=='infer':return dict(text=['A','B'][kw['index']],elapsed_ms=5,usage=None)
    return h.call(op,**kw)
c.app.call=infer
c.app.counsel=select_local
assert send('pick')['text']=='A'
assert seen[-1]['options']==['0','1']
assert {v['model'] for v in seen[-1]['resources'].values()}=={'L','R'}
assert set(seen[-1]['observations'])=={'0','1'}
c.app.counsel=lambda q:dict(select_local(q),ticket='wrong')
assert not send('stale')['ok']
c.app.counsel=None
assert send('default')['text']=='B'
def reader(req,answer):
    return dict(req,actual=answer=='A')
c.app.effect_reader=reader
assert send('checked')['text']=='A'
c.app.effect_reader=lambda req,answer:None
assert not send('unknown')['ok']
for order in [(0,1),(1,0)]:
    values={i:str(i) for i in order}
    observed={i:intel.observe('t','chat',[],dict(id=str(i)),str(i)) for i in order}
    assert intel.choose('t',[],values,observed)['target']=='1'
    assert intel.choose('t',[],{0:'changed',1:'changed'},observed)['status']=='held'
print('PASS both options, native continuation, reversed evidence, missing, stale and order controls')
