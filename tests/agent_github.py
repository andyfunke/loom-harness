import os,sys,queue,uuid,json
from pathlib import Path
base=Path(__file__).resolve().parent
if os.getenv('LOOM_LIVE_GITHUB')!='loom-lc':
    raise SystemExit('Set LOOM_LIVE_GITHUB=loom-lc to test local inference and a read-only GitHub lookup')
app=base.parent
sys.path.insert(0,str(app))
os.environ.pop('LOOM_ENDPOINT',None)
from loom import Channel
out=Path(sys.argv[1]).resolve()
c=Channel(out)
print(out,flush=True)
def send(text='',op='input',**kw):
 q=queue.Queue()
 c.send(dict(op=op,text=text,id=uuid.uuid4().hex,**kw),q.put)
 return q.get(timeout=135)
repo='andyfunke/loom-harness'
attempts=[]
def approve(req):
 path,*args=req['argv']
 attempts.append([Path(path).name,args])
 return Path(path)==Path(os.environ['ProgramFiles'])/'GitHub CLI/gh.exe' and args in [
 ['repo','view',repo,'--json','nameWithOwner'],['repo','view',repo,'--json=nameWithOwner'],
 ['repo','view','https://github.com/'+repo,'--json','nameWithOwner'],
 ['api','repos/'+repo,'--jq','.full_name']]
c.host.approve_process=approve
try:
 assert send(op='settings',endpoint='http://127.0.0.1:1234/v1',model='loom-lc')['ok']
 assert send('/agent-tools on')['ok']
 r=send('Look up the repository andyfunke/loom-harness on GitHub. Use an installed tool to view its nameWithOwner field as JSON. Return only the tool invocation object.')
 print(attempts, r['ok'],r['text'][:280])
 (out/'observed.json').write_text(json.dumps(dict(attempts=attempts,ok=r['ok'],text=r['text'][:400],process=r.get('process',{}).get('exit'))))
 assert attempts and r['ok'] and 'process' in r and repo in r['text']
finally:c.close()
