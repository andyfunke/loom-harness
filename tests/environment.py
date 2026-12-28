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


from constellation import environment as env
rejects(lambda:env.container_argv({},['local']))
rejects(lambda:env.container_argv({'docker':'d'},['--privileged']))
argv=env.container_argv({'podman':'p'},['image','hello'])
assert argv[-2:]==['image','hello'] and '--network=none' in argv and '--pull=never' in argv
print('L16 container contract passed')


assert 'python' in send('/tools')['text']
assert not send('/tool {"tool":"unknown","arguments":[]}')['ok']
from constellation.application import Conversation
proposal=json.dumps(dict(tool='python',arguments=['-I','-c','print(47)']))
assert send('/agent-tools on')['ok']
with patch.object(Conversation,'model',return_value=proposal) as model:
    assert not send('Compute')['ok']
    assert 'python' in model.call_args.args[0][0]['content']
    h.approve_process=lambda req: req['argv'][-1]=='print(47)'
    assert send('Compute')['text'].strip()=='47'
assert send('/agent-tools off')['ok']
print('L17 discovery and approval passed')


skill=out/'SKILL.md'
skill.write_bytes(b'First')
def attach(cmd):return send(cmd,attachments=[str(skill)])['ok']
assert attach('/install-skill sample') and not attach('/install-skill sample')
assert not attach('/install-skill jacquard')
assert send('/inspect-skill sample')['text']=='First'
skill.write_bytes(b'Second')
assert attach('/update-skill sample')
assert send('/inspect-skill sample')['text']=='Second'
assert send('/remove-skill sample')['ok'] and not send('/inspect-skill sample')['ok']
print('L18 skill lifecycle passed')


import time
h.approve_process=lambda req:True
finished=queue.Queue()
ident=uuid.uuid4().hex
c.send(dict(id=ident,op='service',text=json.dumps(dict(tool='python',arguments=['-I','-c','import time;time.sleep(60)']))),finished.put)
for _ in range(100):
    if any(ident==x.get('parent') and x.get('pid') for x in map(json.loads,h.log.read_text().splitlines())):break
    time.sleep(.04)
else:raise AssertionError('Child never ran')
assert send(op='processes')['jobs'][0]==dict(id=ident,state='started')
assert send(op='cancel',target=ident)['ok'] and not finished.get(timeout=10)['ok']
assert send(op='processes')['jobs'][0]['state']=='interrupted'
print('L19 service cancellation passed')
