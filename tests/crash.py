"""LA11. Interrupt the process between a durable save and the caller's read."""
import sys,os,subprocess,queue,uuid,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import Channel
base=Path(sys.argv[1]).resolve()
def ask(c,text,key=None,**kw):
 q=queue.Queue()
 c.send(dict(id=key or uuid.uuid4().hex,op='input',thread='a',text=text,**kw),q.put)
 return q.get(timeout=15)
if len(sys.argv)>2:
 c=Channel(base)
 assert ask(c,'/source preserved')['ok']
 orig=c.app.call
 def interrupt(op,**kw):
  result=orig(op,**kw)
  if op=='write':os._exit(76)
  return result
 c.app.call=interrupt
 ask(c,'/save result.txt','save-1')
 raise AssertionError('did not interrupt')
fail=[]
for variant in ['unchanged','tampered','missing']:
 p=base/variant
 assert subprocess.run([sys.executable,'-I','-B',__file__,p,'start'],timeout=40).returncode==76
 file,=(p/'exports').glob('*result.txt')
 assert file.read_bytes()==b'preserved'
 if variant=='tampered':file.write_bytes(b'changed')
 if variant=='missing':file.unlink()
 before=file.stat().st_mtime_ns if file.exists() else None
 for attempt in range(2):
  c=Channel(p)
  history=ask(c,'/history')
  artifacts=history.get('artifacts',[])
  replay=ask(c,'/save result.txt','save-1')
  c.close()
  print(variant,attempt,history['ok'],len(artifacts),replay['text'],flush=True)
  if variant=='unchanged':
   if not (history['ok'] and len(artifacts)==1 and Path(artifacts[0]['path'])==file and artifacts[0]['sha256']==__import__('hashlib').sha256(b'preserved').hexdigest()):fail.append(variant)
  elif artifacts or 'save-1' not in str(history) or 'held' not in str(history).lower():fail.append(variant)
  assert not replay['ok'] and (file.stat().st_mtime_ns if file.exists() else None)==before
  assert len(list((p/'exports').glob('*result.txt')))==int(variant!='missing')
assert not fail,fail
