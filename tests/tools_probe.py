"""Test actual Tk approval route with deterministic Yes/No decisions and a compatible test payload."""
import sys,os,base64,time,threading,json,queue,uuid
from pathlib import Path
app=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(app))
from loom import Channel
import desktop
from substrate import encode,decode
out=Path(sys.argv[2]).resolve()
out.mkdir()
c=Channel(out)
marker=uuid.uuid4().hex.encode()
source=out/'fresh input.bin';source.write_bytes(marker)
class ToolUser:
 def handle(self,r):
  h=c.host
  if r['op']!='trial':return dict(ok=True,text='Ready')
  path=h.exports/r['dest']
  data=h.call('read',path=r['attachments'][0])['data']
  h.call('write',path=h.exports/'A',data=data)
  code="import pathlib,sys;pathlib.Path(sys.argv[1]).write_bytes(pathlib.Path('A').read_bytes()[::-1])"
  res=h.call('process',argv=[sys.executable,'-I','-B','-c',code,r['dest']],cwd=h.exports)
  assert res['exit']==0
  return dict(ok=True,text=h.call('read',path=path)['data'])
c.app=ToolUser()
root=desktop.tk.Tk();root.withdraw()
desktop.tk.Tk=lambda:root
responses=queue.Queue()
prompts=[]
def decide(title,body,**kwargs):
 prompts.append(body)
 return len(prompts)==2
desktop.messagebox.askyesno=decide
def issue(name):
 c.send(dict(op='trial',id=name,dest=name,attachments=[str(source)]),responses.put)
root.after(100,issue,'refuse')
rows=[]
def poll():
 if not responses.empty():
  rows.append(responses.get())
  if len(rows)==1:issue('allow')
  else:return root.destroy()
 root.after(60,poll)
root.after(20,poll);root.after(15000,root.destroy)
desktop.run(c.send,out,c.host)
assert len(prompts)==2 and 'refuse' in prompts[0] and 'allow' in prompts[1]
assert not rows[0]['ok'] and not (c.host.exports/'refuse').exists()
assert rows[1]['ok'] and decode(rows[1]['text'])==(c.host.exports/'allow').read_bytes()==marker[::-1]
(out/'approval.json').write_text(json.dumps(dict(prompts=prompts,returns=rows)))
h=c.host;h.ctx.id='child';h.ctx.stop=threading.Event();h.approve_process=lambda d:True
script="""import subprocess,sys,time,pathlib
subprocess.Popen([sys.executable,'-I','-B','-c',"import time,pathlib;pathlib.Path('live').touch();time.sleep(2);pathlib.Path('leak').touch()"])
time.sleep(15)"""
r=h.call('process',argv=[sys.executable,'-I','-B','-c',script],cwd=h.exports,timeout=1.5,stdin=encode(b'x'*2000000))
assert r['timed_out'] and (h.exports/'live').exists()
time.sleep(2.2)
assert not (h.exports/'leak').exists()
(out/'descendants.json').write_text(json.dumps(r))
c.close()
print('Tk decision, refusal, authorized file-tool-file return, large unread input and descendant timeout passed')
