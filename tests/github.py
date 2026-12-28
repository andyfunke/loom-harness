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
import shutil
# Explicitly opt in to this single public repository. No write, login or token command.
if os.environ.get('LOOM_GITHUB_CHECK')!='andyfunke/loom-harness':
    raise SystemExit('Set LOOM_GITHUB_CHECK=andyfunke/loom-harness for read-only integration')
installed=Path(os.environ['ProgramFiles'])/'GitHub CLI'/'gh.exe'
assert installed.is_file() and installed==Path(h.runtimes()['gh'])
profile=h.process_profile(installed)
assert set(profile)=={'GH_CONFIG_DIR','GH_PROMPT_DISABLED'}
assert h.process_profile(out/'gh.exe')=={} and h.process_profile(installed.with_name('other.exe'))=={}
assert send('/agent-tools on')['ok']
calls=[]
def ask(name,args,approve):
    proposal=dict(tool=name,arguments=args)
    def permit(request):
        calls.append(request)
        expected=installed if name=='gh' else Path(shutil.which('git.exe')).resolve()
        return (approve and request['argv']==[str(expected),*args]
                and request['env']==(profile if name=='gh' else {}))
    h.approve_process=permit
    with patch.object(Conversation,'model',return_value=json.dumps(proposal)) as actor:
        r=send('Inspect the Loom desktop branch')
        instruction=actor.call_args.args[0][0]['content']
        assert '"'+name+'"' in instruction and profile['GH_CONFIG_DIR'] not in instruction
        return r
repo='andyfunke/loom-harness'
query=['repo','view',repo,'--json','nameWithOwner']
assert not ask('gh',query,False)['ok']
info=ask('gh',query,True)
assert info['ok'] and json.loads(info['text'])['nameWithOwner']==repo,info['text'][:150]
api=ask('gh',['api','repos/'+repo+'/commits/loom-desktop','--jq','.sha'],True)
git=ask('git',['ls-remote','https://github.com/'+repo+'.git','refs/heads/loom-desktop'],True)
assert git['ok'] and api['ok'] and api['text'].strip()==git['text'].split()[0]
assert len(calls)==4 and not send('/history')['messages']
print('PASS denied call, approved account, independent branch tips, no chat spill',api['text'].strip())
