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

import shutil
from constellation.application import Conversation
first=out/'one'
second=out/'two'
first.mkdir()
second.mkdir()
fixture='loom-unknown-47'
source=out/'fixture.cs'
source.write_text('class Probe { static void Main(){System.Console.WriteLine("loom-unknown-47");} }')
subprocess.run([h.runtimes()['csc'],'/nologo','/out:'+str(first/(fixture+'.EXE')),source],check=True)
shutil.copyfile(first/(fixture+'.EXE'),second/(fixture+'.EXE'))
(first/'script.cmd').write_bytes(b'echo ignored')
(first/'fake.exe').mkdir()
env=os.pathsep.join(['.',str(first),str(second)])
with patch.dict(os.environ,{'PATH':env}):
    assert h.runtimes()[fixture]==str((first/(fixture+'.EXE')).resolve())
    assert send('/agent-tools on')['ok']
    assert not {'script','fake'}&set(h.runtimes())
    proposal=json.dumps(dict(tool=fixture,arguments=[]))
    with patch.object(Conversation,'model',return_value=proposal) as model:
        assert not send('denied')['ok']
        prompt=model.call_args.args[0][0]['content']
        assert fixture in prompt and str(first) not in prompt
        approved=[]
        h.approve_process=lambda req:approved.append(req) or True
        result=send('inspect')
        assert result['ok'] and fixture in result['text'],result['text'][:120]
        assert approved[0]['argv'][0]==h.runtimes()[fixture]
    def switch(*a):
        os.environ['PATH']=str(second)
        return proposal
    with patch.object(Conversation,'model',side_effect=switch):
        assert not send('changed path')['ok'] and len(approved)==1
    assert not send('/tool '+json.dumps(dict(tool='../escape',arguments=[])))['ok']
    assert send('/agent-tools off')['ok']
from constellation.environment import tool_prompt
assert 'GitHub CLI' not in tool_prompt({'other':'C:/other.exe'})
assert 'gh = GitHub CLI' in tool_prompt({'gh':'C:/gh.exe'})
print('PASS arbitrary executable, order, removal, approval and stale binding')
