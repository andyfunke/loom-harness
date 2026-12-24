"""Run from the development kit with Node, jsonschema, Python Playwright and Chromium."""
import hashlib,json,sys,time,os,shutil,subprocess,socket,urllib.request as u,urllib.error as err
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'atlas'
sys.path.insert(0,str(root))
import adapter as a
assert hashlib.sha256((root/'rail.json').read_bytes()).hexdigest()=='a3444dae25a8f0b61fd947dba6458b9434f09afd0c2354c831e14748672f206b'
print('PASS rail matches Loom wire-1 engine-lock.json')
def report(uid):
 e=json.loads((root/'adapter.example.jsonl').read_text().splitlines()[0])
 route=a.ROUTES['R012']
 n=a.STATIONS[route['from']]
 e.update(route=route['id'],source_port=route['source'],target_port=route['target'],adapter=route['adapter'],guard=route['guard'],event_id=uid,source_revision='sample/code@1')
 e['record'].update(node_id=n['id'],module=n['entry'],procedure=n['procedure'],actor=n['actor'],recipient=route['to'],output_revision_refs=[e['source_revision']],occurrence='sample/feature1')
 d=a.snapshot([json.dumps(e)])
 assert not d['issues'],d
 return d
left,right=report('demo-producer'),report('demo-observer')
with socket.socket() as s:
 s.bind(('127.0.0.1',0));port=s.getsockname()[1]
base=f'http://127.0.0.1:{port}'
def boot():
 p=subprocess.Popen(['node',str(root/'server.mjs')],env=dict(os.environ,ATLAS_PORT=str(port)),stdout=subprocess.DEVNULL)
 for _ in range(100):
  try:
   assert json.load(u.urlopen(base+'/api/v1/manifest'))==a.MANIFEST
   return p
  except OSError:time.sleep(.03)
 p.terminate()
 raise RuntimeError('server unavailable')
def post(name,data):
 url=base+'/api/v1/'+name
 assert json.load(u.urlopen(u.Request(url,json.dumps(data).encode(),{'Content-Type':'application/json'})))['ok']
 assert json.load(u.urlopen(url))==data
def stop(p):
 p.terminate();p.wait(timeout=5)
p=boot()
try:
 post('rha',left);post('artifact',right)
 print('PASS manifest, both report slots and R012 adapter validation')
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=shutil.which('chromium'))
  t=b.new_page(reduced_motion='reduce')
  t.set_default_timeout(4000)
  t.goto(base)
  t.locator('#lens button').last.click()
  t.locator('#fluxToggle').click()
  def matches(r):
   return t.evaluate("""([l,r])=>{Atlas.report('rha',l);Atlas.report('artifact',r);return Atlas.capture().correlations.map(v=>v.route)}""",[left,r])
  assert matches(right)==['R012']
  assert matches(left)==[]
  right['records'][0]['record']['record']['attempt']=2
  print('PASS distinct IDs correlate, identical IDs excluded')
  print('Current cross-attempt match (risk):',matches(right))
  b.close()
finally:stop(p)
p=boot()
try:
 try:u.urlopen(base+'/api/v1/rha')
 except err.HTTPError as e:print('After server restart, RHA GET returned',e.code)
 else:print('Snapshot retained')
finally:stop(p)
