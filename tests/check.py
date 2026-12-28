"""Run with python -B check.py APP_ROOT [NEW_EVIDENCE_DIR]. Disposable profiles only."""
import base64,hashlib,itertools,json,os,queue,subprocess,sys,threading,time,unittest,uuid,io,http.server
from pathlib import Path
app=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else Path.cwd()/uuid.uuid4().hex
out.mkdir()
sys.path.insert(0,str(app))
from loom import Channel
from substrate import encode,decode,digest
from extensions import Catalog,metadata
exe=str(app/'runtime/python.exe') if (app/'runtime/python.exe').exists() else sys.executable
def forbidden(v):raise AssertionError(v)
class Regression(unittest.TestCase):
 def setUp(self):
  self.p=out/self._testMethodName
  self.c=Channel(self.p)
  self.h=h=self.c.host
  h.ctx.id='probe';h.ctx.files=set();h.ctx.stop=threading.Event();h.ctx.stream=False
  self.f=h.exports; self.call=h.call
 def tearDown(self):self.c.close()
 def test_files(self):
  c=self.call
  d=self.f/'Папка α';c('mkdir',path=d)
  p=d/'日本.bin'
  for b in (b'',b'abc',bytes(range(256)),os.urandom(4*1024*1024)):
   c('write',path=p,data=encode(b))
   self.assertEqual(p.read_bytes(),b)
   self.assertEqual(decode(c('read',path=p)['data']),b)
   self.assertEqual(c('stat',path=p)['size'],len(b))
   self.assertEqual(c('hash',path=p)['sha256'],hashlib.sha256(b).hexdigest())
  self.assertEqual(c('enumerate',path=d)['files'],[p.name])
  q=d/'copy';r=d/'moved'
  c('copy',path=p,to=q)
  with self.assertRaises(FileExistsError):c('copy',path=p,to=q)
  c('move',path=q,to=r);self.assertFalse(q.exists());self.assertEqual(r.read_bytes(),b)
  with self.assertRaises(PermissionError):c('delete',path=r,expected='bad')
  c('delete',path=r,expected=digest(b));self.assertFalse(r.exists())
  with self.assertRaises(FileNotFoundError):c('read',path=r)
  with self.assertRaises(PermissionError):c('write',path=d/'../../escape',data='AA==')
  self.assertFalse((self.p/'escape').exists())
 def test_shutdown(self):
  for kind in ['stale','repeat','missing','valid']:
   with self.subTest(kind=kind):
    req=[dict(op='settings',id='a'),dict(op='quit',id='q'),dict(op='settings',id='b'),dict(op='quit',id='end')]
    if kind=='stale':req[1]['session']='old'
    if kind=='repeat':req[1]['id']='a'
    if kind=='missing':del req[1]['id']
    with subprocess.Popen([exe,'-E','-s','-X','utf8','-B','loom.py','--headless','--data',str(self.p/kind)],cwd=app,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
     answers=[]
     for row in req:
      if proc.poll()!=None:break
      try:proc.stdin.write(json.dumps(row).encode()+b'\n');proc.stdin.flush()
      except BrokenPipeError:break
      raw=proc.stdout.readline()
      if not raw:break
      ans=json.loads(raw);answers.append(ans)
      if row['op']=='quit' and ans['ok']:break
     proc.stdin.close();self.assertEqual(proc.wait(5),0)
    (self.p/(kind+'.log')).write_text(json.dumps(answers))
    self.assertEqual(sorted((r['id'] or '-',r['ok']) for r in answers),sorted([(r.get('id','-'),i!=1 or kind=='valid') for i,r in enumerate(req[:2] if kind=='valid' else req)]))
 def test_process(self):
  data=os.urandom(123);self.call('write',path=self.f/'a',data=encode(data))
  code="import pathlib,sys,os; p=pathlib.Path; p('c').write_bytes(p('a').read_bytes()[::-1]+sys.stdin.buffer.read());print(os.environ['EXAMPLE']);print('detail',file=sys.stderr);sys.exit(7)"
  spec=dict(argv=[exe,'-I','-B','-c',code],cwd=str(self.f),stdin=encode(b'end'),env={'EXAMPLE':'exact'},timeout=10)
  with self.assertRaises(PermissionError):self.call('process',**spec)
  self.assertFalse((self.f/'c').exists())
  seen=[]
  self.h.approve_process=lambda request:seen.append(request) or True
  r=self.call('process',**spec)
  self.assertEqual(len(seen),1);self.assertEqual(seen[0]['argv'],spec['argv'])
  self.assertEqual(decode(self.call('read',path=self.f/'c')['data']),data[::-1]+b'end')
  self.assertEqual((r['exit'],decode(r['stdout']).strip(),decode(r['stderr']).strip()),(7,b'exact',b'detail'))
  self.assertGreater(r['pid'],0)
  self.h.approve_process=lambda request:False
  with self.assertRaises(PermissionError):self.call('process',**spec)
 def test_timeout_cancel(self):
  self.h.approve_process=lambda request:True
  for cancel in [False,True]:
   if cancel:threading.Timer(.35,self.h.ctx.stop.set).start()
   start=time.monotonic()
   r=self.call('process',argv=[exe,'-I','-c','import time;time.sleep(7)'],cwd=str(self.f),timeout=5 if cancel else .35)
   self.assertLess(time.monotonic()-start,3)
   self.assertEqual((r['cancelled'],r['timed_out']),(cancel,not cancel))
 def test_channel(self):
  q=queue.Queue();gate=threading.Event()
  class Payload:
   def handle(_,req):
    gate.wait(6);return dict(ok=True,text=req['id'])
  self.c.app=Payload()
  def send(i,op='input',**kw):self.c.send(dict(id=str(i),op=op,**kw),q.put)
  try:
   for i in range(24):send(i)
   for key,rule in [(0,'Repeated occurrence'),(25,'Host at capacity')]:
    send(key);self.assertEqual(q.get(timeout=2)['text'],rule)
   send(27,'cancel',target='7');self.assertTrue(q.get(timeout=2)['ok'])
  finally:gate.set()
  rows=[q.get(timeout=5) for _ in range(24)]
  self.assertEqual({r['id'] for r in rows},set(map(str,range(24))))
  for r in rows:
   self.assertEqual(r['ok'],r['id']!='7')
   if r['ok']:self.assertEqual(r['text'],r['id'])
  send(30);self.assertTrue(q.get(timeout=2)['ok'])
  self.c.close();self.c=Channel(self.p);send(30);self.assertEqual(q.get(timeout=2)['text'],'Repeated occurrence')
 def test_substitution(self):
  files=[app/f for f in ['loom.py','desktop.py','substrate.py','extensions.py']]
  snap=lambda:[digest(p.read_bytes()) for p in files]
  before=snap()
  def ask(text):
   q=queue.Queue();self.c.send(dict(op='input',text=text,id=uuid.uuid4().hex),q.put);return q.get(timeout=8)
  self.assertIn('3.12',ask('/runtime')['text'])
  class B:
   def handle(_,r):
    path=self.f/'novel'
    self.call('write',path=path,data=encode(r['text'][::-1].encode()))
    return dict(ok=True,text=decode(self.call('read',path=path)['data']).decode())
  self.c.app=B()
  self.assertEqual(ask('novel β')['text'],'β levon')
  self.assertEqual((self.f/'novel').read_bytes(),'β levon'.encode())
  self.c.app=object()
  self.assertFalse(ask('unknown')['ok'])
  self.assertEqual(snap(),before)
 def test_addenda(self):
  c=Catalog(self.p)
  for order in itertools.permutations(['atlas','throughway']):
   for name in order:
    raw=(app/'addenda'/(name+'.loom.json')).read_bytes()
    with self.assertRaises(PermissionError):c.install(raw,[])
    c.install(raw,json.loads(raw)['permissions'])
   self.assertEqual(set(c.index()),set(order))
   for name in order:c.remove(name);self.assertNotIn(name,c.index())
  m=json.loads(raw);m.update(id='fresh',version='2');c.install(json.dumps(m).encode(),m['permissions'])
  m.update(api=99)
  with self.assertRaises(ValueError):c.install(json.dumps(m).encode(),m['permissions'])
  self.assertEqual(c.index()['fresh'][0]['version'],'2')
  self.assertNotIn('secret',metadata(dict(id='a',secret='hidden')))
 def test_provider(self):
  class Fixture(http.server.BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_GET(self):
    self.send_response(200);self.end_headers();self.wfile.write(b'{"data":[{"id":"fixture"}]}')
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
    self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
    for word in ['part',body['messages'][0]['content']]:
     self.wfile.write(b'data: '+json.dumps(dict(choices=[dict(delta=dict(content=word))])).encode()+b'\n\n')
    if word!='lost':self.wfile.write(b'data: [DONE]\n\n')
  with http.server.HTTPServer(('127.0.0.1',0),Fixture) as srv:
   threading.Thread(target=srv.serve_forever,daemon=True).start()
   try:
    self.h.settings(dict(endpoint='http://127.0.0.1:'+str(srv.server_port),model='fixture'))
    self.assertEqual(self.call('models')['models'],['fixture'])
    parts=[];self.h.ctx.stream=True;self.h.ctx.callback=parts.append
    self.assertEqual(self.call('infer',messages=[dict(content='Ω')])['text'],'partΩ')
    self.assertEqual([r['text'] for r in parts],['part','Ω'])
    with self.assertRaises(RuntimeError):self.call('infer',messages=[dict(content='lost')])
    with self.assertRaises(PermissionError):self.h.validate_url('https://example.org',False)
   finally:srv.shutdown()
 def test_desktop(self):
  import tkinter as tk
  from desktop import Desktop
  root=tk.Tk();root.withdraw()
  try:
   ui=Desktop(root,self.c.send,self.p)
   def wait():
    for _ in range(600):
     root.update();time.sleep(.015)
     if not ui.pending and not self.c.threads and not self.h.active and ui.inbox.empty():return
    self.fail('desktop did not settle')
   wait()
   marker='test-Ω-'+uuid.uuid4().hex
   for text in ['/source '+marker,'/save result.txt','/runtime']:
    ui.editor.insert('1.0',text);ui.submit();wait()
   self.assertEqual(next(self.f.glob('*result.txt')).read_text(encoding='utf8'),marker)
   self.assertIn('3.12',ui.box.get('1.0','end'))
   old=ui.thread.get();ui.thread.set('other');ui.switch();wait()
   self.assertNotIn(marker,ui.box.get('1.0','end'))
   ui.thread.set(old);ui.switch();wait();self.assertIn(marker,ui.box.get('1.0','end'))
  finally:root.destroy()
if __name__=='__main__':unittest.main(argv=['checks'],verbosity=2)

