"""Installed Windows integration. Run with the bundled interpreter. Never uses the normal user profile."""
from pathlib import Path
import hashlib,json,sys,os,subprocess,uuid,shutil,base64,time,itertools
app=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir()
sys.path.insert(0,str(app))
from extensions import Catalog
exe=app/'runtime/python.exe'
assert Path(sys.executable).samefile(exe)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=(app/'FILES.sha256').read_text().splitlines()
assert all(sha(app/row[66:])==row[:64] for row in manifest)
print('Manifest',len(manifest),flush=True)
env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','TEMP','TMP','SYSTEMDRIVE','COMSPEC')}
env['PATH']=str(exe.parent)+';'+env['SYSTEMROOT']+'\\System32'
profile=out/'profile'
def start(cwd=app):
 return subprocess.Popen([exe,'-E','-s','-X','utf8','-B','loom.py','--headless','--data',profile],cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def ask(op='input',text='',expected=True,**kw):
 req=dict(op=op,id=uuid.uuid4().hex,thread='journey',text=text,**kw)
 p.stdin.write(json.dumps(req).encode()+b'\n');p.stdin.flush()
 r=json.loads(p.stdout.readline())
 with (out/'journey.jsonl').open('a') as f:print(json.dumps([req,r]),file=f)
 assert r['id']==req['id'] and r['ok']==expected,r
 return r
def close():
 ask('quit');assert p.wait(10)==0
p=start()
marker='independent-Ω-'+uuid.uuid4().hex
source=out/'fresh.txt';source.write_bytes(marker.encode())
assert len(ask('status')['modules'])==16
ask(text='/source',attachments=[str(source)])
ask(text='/save fresh.txt')
assert next((profile/'exports').glob('*fresh.txt')).read_bytes()==source.read_bytes()
ask(text='/runtime')
close()
p=start()
history=ask('history')['text']
assert 'fresh.txt' in history or marker in history,history
close()
print('A verified attachment, export, runtime, restart',flush=True)
b=out/'swap'
(b/'constellation').mkdir(parents=True)
for file in ('loom.py','desktop.py','extensions.py','substrate.py','Loom.exe'):
 shutil.copyfile(app/file,b/file)
(b/'constellation/__init__.py').write_text('')
payload=b/'constellation/application.py'
payload.write_text("""import base64
from pathlib import Path
class Application:
 def __init__(self,call):self.call=call
 def handle(self,r):
  if r['text']!='reverse attachment':raise ValueError('unknown command')
  data=base64.b64decode(self.call('read',path=r['attachments'][0])['data'])
  path=Path(self.call('resource')['data_root'])/'exports'/'novel.bin'
  self.call('write',path=path,data=base64.b64encode(data[::-1]).decode())
  return dict(ok=True,text=self.call('hash',path=path)['sha256'])
""")
p=start(b)
response=ask(text='reverse attachment',attachments=[str(source)])
dest=profile/'exports/novel.bin'
assert dest.read_bytes()==source.read_bytes()[::-1] and response['text']==sha(dest)
close()
print('B verified changed behavior',flush=True)
payload.write_text("""class Application:
 def __init__(self,call):self.call=call
""")
p=start(b)
answer=ask(text='incompatible',expected=False)
assert 'handle' in answer['text']
close()
assert all(sha(f)==sha(app/f.name) for f in b.iterdir() if f.is_file())
p=start();assert ask('history')['text']==history;close()
print('C missing method rejected, A history preserved',flush=True)
# Abrupt process loss after an independently observable effect.
payload.write_text("""import os,base64
from pathlib import Path
class Application:
 def __init__(self,call):self.call=call
 def handle(self,r):
  self.call('write',path=Path(self.call('resource')['data_root'])/'exports/crash.bin',data='YWJj')
  os._exit(17)
""")
p=start(b)
r=dict(id='crash',op='input')
p.communicate(json.dumps(r).encode()+b'\n',timeout=15);assert p.returncode==17
assert (profile/'exports/crash.bin').read_bytes()==b'abc'
p=start()
p.stdin.write(json.dumps(r).encode()+b'\n');p.stdin.flush()
assert json.loads(p.stdout.readline())['text']=='Repeated occurrence'
close()
assert any(v.get('id')=='crash' and v.get('phase')=='uncertain' for v in map(json.loads,(profile/'events.jsonl').read_text(encoding='utf8').splitlines()))
print('Loss retained the file, marked uncertainty, rejected duplicate',flush=True)
cat=Catalog(profile)
try:
 for order in itertools.permutations(['atlas','throughway']):
  for k in order:
   raw=(app/'addenda'/(k+'.loom.json')).read_bytes()
   cat.install(raw,json.loads(raw)['permissions'])
   cat.start(k)
  cat.events([dict(id='entry',op='read',phase='returned',sequence=1)])
  time.sleep(2)
  for k in order:
   assert all(view.process.poll()==None and 'entry' in view.allowed for view in cat.running.values())
   v=cat.running[k];cat.remove(k);v.process.wait(8)
  assert not cat.index()
finally:
 for k in tuple(cat.running):cat.stop(k)
print('Both addendum lifecycle orders verified, viewer rendering not measured',flush=True)
