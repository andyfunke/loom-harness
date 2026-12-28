"""576 planned channel cells. State describes a reference occurrence, load is total preexisting work.
Lost means suppress the first return at the recipient and retry. Delayed holds it to a barrier.
Closing begins after a valid quit acknowledgment. Reopened channels re-use the same profile.
Active + restart is exercised by separate abrupt-exit probe, since that occurrence becomes uncertain.
"""
import sys,itertools,json,threading,queue,time,collections
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from loom import Channel
out=Path(sys.argv[2]).resolve()
out.mkdir()
counts=collections.Counter()
log=(out/'matrix.jsonl').open('x')
def record(status,**details):
 counts[status]+=1
 print(json.dumps(dict(case=case,status=status,**details)),file=log,flush=True)
class Echo:
 def handle(self,r):
  if 'block' in r:gate.wait(120)
  hits.append(r['id'])
  return dict(ok=True,text=r['id'])
def send(req):
 q=queue.Queue()
 c.send(req,q.put)
 return q.get(timeout=8)
def start(k):
 q=queue.Queue()
 c.send(dict(id=k,op='input',block=True),q.put)
 return q
axes=[['idle','active','completed','interrupted'],['live','closing','restarted'],[0,2,24]]
for state,life,load in itertools.product(*axes):
 p=out/f'{state}-{life}-{load}'
 reason=('active requires a slot' if state=='active' and load==0 else
         'active becomes uncertain across loss' if state=='active' and life=='restarted' else None)
 if not reason:
  c=Channel(p);c.app=Echo();hits=[];gate=threading.Event()
  if state=='completed':assert send(dict(id='ref',op='input'))['ok']
  if state=='interrupted':
   q=start('ref')
   assert send(dict(id='cancel',op='cancel',target='ref'))['ok']
   gate.set();assert not q.get(timeout=5)['ok'];gate.clear()
  if life=='restarted':
   prev=c.host.session;c.close();c=Channel(p);c.app=Echo();assert c.host.session!=prev
  pending=[start('ref' if state=='active' and i==0 else 'hold'+str(i)) for i in range(load)]
  assert len(c.host.active)==load
  if life=='closing':assert send(dict(id='closing',op='quit'))['ok']
 for identity,delivery in itertools.product(['fresh','duplicate','malformed','stale'],['normal','delayed','repeated','lost']):
  case=[state,life,load,identity,delivery]
  if reason or (identity=='duplicate' and state=='idle'):
   record('excluded',reason=reason or 'no prior occurrence to duplicate');continue
  key={'duplicate':'ref','malformed':''}.get(identity,identity+delivery)
  req=dict(id=key,op='input')
  if identity=='stale':req.update(session='prior')
  expected=identity=='fresh' and life!='closing' and load<24
  before=hits.count(key)
  first=send(req)
  if delivery=='delayed':
   barrier=threading.Event();threading.Timer(.025,barrier.set).start();assert barrier.wait(2)
  second=send(req) if delivery in ('lost','repeated') else None
  effects=hits.count(key)-before
  seen=None if delivery=='lost' else first
  correct=(first['ok']==expected and first['id']==(key or None) and effects==int(expected)
           and (not expected or first['text']==key) and (second is None or not second['ok']))
  record('verified' if correct else 'failed',expected=expected,first=seen,retry=second,effects=effects)
 if not reason:
  gate.set()
  for q in pending:q.get(timeout=8)
  c.close()
print(dict(counts))
assert sum(counts.values())==576 and not counts['failed']
