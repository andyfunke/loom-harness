"""Physical facilities. No application-specific commands or verdicts."""
import base64, ctypes, hashlib, http.client, json, os, platform, shutil, sqlite3, subprocess, sys, threading, time, uuid
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone

def encode(b): return base64.b64encode(b).decode('ascii')
def decode(s): return base64.b64decode(s,validate=True)
def digest(b): return hashlib.sha256(b).hexdigest()
def protect(b, decrypt=False):
    from ctypes import wintypes as w
    class Blob(ctypes.Structure):
        _fields_=[('size',w.DWORD),('data',ctypes.c_void_p)]
    buf=ctypes.create_string_buffer(b)
    source=Blob(len(b),ctypes.addressof(buf))
    result=Blob()
    api=ctypes.windll.crypt32
    fn=api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result)):
        raise ctypes.WinError()
    try: return ctypes.string_at(result.data,result.size)
    finally: ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))

class Host:
    def __init__(self,folder):
        self.root=Path(folder).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.exports=self.root/'exports'
        self.exports.mkdir(exist_ok=True)
        self.lock=threading.RLock()
        self.log=self.root/'events.jsonl'
        self.db=sqlite3.connect(self.root/'host.sqlite',timeout=15,check_same_thread=False)
        with self.db:
            self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT);
            CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, state TEXT, digest TEXT);
            CREATE TABLE IF NOT EXISTS endpoints(url TEXT PRIMARY KEY,model TEXT,remote INTEGER,secret TEXT);
            CREATE TABLE IF NOT EXISTS current(url TEXT);""")
        self.session=uuid.uuid4().hex
        self.seq=0
        self.ctx=threading.local()
        self.active={}
        self.slots=threading.BoundedSemaphore(24)
        self.event(self.session,'lifecycle','start')
        for (k,) in self.db.execute("select id from requests where state='started'").fetchall():
            self.event(k,'interrupted','uncertain')
            with self.db:self.db.execute("update requests set state='uncertain' where id=?",(k,))
    def event(self,key,op,phase,**fields):
        with self.lock:
            self.seq+=1
            event=dict(utc=datetime.now(timezone.utc).isoformat(),session=self.session,id=key,op=op,
                       phase=phase,sequence=self.seq,**fields)
            with self.log.open('a',encoding='utf8') as out:
                out.write(json.dumps(event,ensure_ascii=False)+'\n')
    def settings(self,req=None,private=False):
        with self.lock,self.db:
            if req and 'endpoint' in req:
                url=req['endpoint'].strip().rstrip('/')
                u=self.validate_url(url,bool(req.get('remote')))
                row=self.db.execute('select secret from endpoints where url=?',(url,)).fetchone()
                secret=(row or [''])[0]
                if req.get('secret'):secret=encode(protect(req['secret'].encode()))
                if req.get('forget'):secret=''
                self.db.execute('insert or replace into endpoints values(?,?,?,?)',(url,req.get('model','').strip(),int(bool(req.get('remote'))),secret))
                self.db.execute('delete from current')
                self.db.execute('insert into current values(?)',(url,))
            row=self.db.execute('select e.url,e.model,e.remote,e.secret from endpoints e join current c on c.url=e.url').fetchone()
            url,model,remote,secret=row or ('','',0,'')
            if os.getenv('LOOM_ENDPOINT'):
                url,model,remote,secret=os.environ['LOOM_ENDPOINT'],os.getenv('LOOM_MODEL',''),0,''
            result=dict(endpoint=url,model=model,remote=bool(remote),has_key=bool(secret))
            if private:result['token']=protect(decode(secret),True).decode() if secret else ''
            return result
    @staticmethod
    def validate_url(url,remote):
        u=urlsplit(url)
        if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError('Use a provider base URL without embedded credentials')
        if u.hostname not in ('127.0.0.1','localhost','::1') and not (remote and u.scheme=='https'):
            raise PermissionError('Remote inference requires HTTPS and explicit authorization')
        return u
    def provider(self,d,key):
        config=self.settings(private=True)
        if not config['endpoint']:
            raise RuntimeError('No inference provider configured. Choose a resource in Settings.')
        u=self.validate_url(config['endpoint'],config['remote'])
        conn=(http.client.HTTPSConnection if u.scheme=='https' else http.client.HTTPConnection)(u.hostname,u.port,timeout=90)
        headers={'Content-Type':'application/json'}
        if config['token']:headers['Authorization']='Bearer '+config['token']
        def request(method,path,data=None):
            self.check()
            conn.request(method,u.path.rstrip('/')+path,body=data,headers=headers)
            r=conn.getresponse()
            if r.status>=300:raise RuntimeError('Provider HTTP '+str(r.status))
            return r
        try:
            model=config['model']
            if not model or 'messages' not in d:
                models=[x['id'] for x in json.load(request('GET','/models'))['data']]
                if 'messages' not in d:return dict(models=models)
                if len(models)!=1: raise ValueError('Choose an available model in Settings')
                model=models[0]
            body=dict(model=model,messages=d['messages'],stream=True)
            r=request('POST','/chat/completions',json.dumps(body,ensure_ascii=False).encode())
            self.event(key,'inference','connected',parent=self.ctx.id,status=r.status)
            if 'event-stream' not in r.getheader('Content-Type',''):
                answer=json.load(r)
                return dict(text=answer['choices'][0]['message']['content'],usage=answer.get('usage'))
            parts=[];usage=None;ended=False
            for raw in r:
                self.check()
                if not raw.startswith(b'data:'):continue
                data=raw[5:].strip()
                if data==b'[DONE]':ended=True;break
                obj=json.loads(data)
                if obj.get('usage'):usage=obj['usage']
                for item in obj.get('choices',[]):
                    token=item.get('delta',{}).get('content')
                    if token:
                        parts.append(token)
                        self.event(key,'inference','fragment',parent=self.ctx.id,size=len(token))
                        if self.ctx.stream:self.ctx.callback(dict(id=self.ctx.id,partial=True,text=token,ok=True))
                    if item.get('finish_reason')=='stop':ended=True
            self.check()
            if not ended or not parts:raise RuntimeError('Incomplete provider stream')
            return dict(text=''.join(parts),usage=usage)
        finally:conn.close()
    def check(self):
        if self.ctx.stop.is_set():raise InterruptedError('Operation cancelled')
    def path(self,p,write=False):
        path=Path(p).resolve()
        if path.is_relative_to(self.exports.resolve()) and self.exports.resolve().parent==self.root:return path
        if not write and path in self.ctx.files:return path
        raise PermissionError('File outside request grant')
    def call(self,op,**d):
        key=uuid.uuid4().hex
        self.event(key,op,'requested',parent=self.ctx.id)
        try:
            self.check()
            result=self.execute(key,op,d)
            self.event(key,op,'returned',parent=self.ctx.id,ok=True,sha256=digest(json.dumps(result,sort_keys=True).encode()) if op!='settings' else None)
            return result
        except Exception as e:
            self.event(key,op,'failed',parent=self.ctx.id,ok=False,reason=type(e).__name__)
            raise
    def execute(self,key,op,d):
        if op=='resource':
            base=Path(__file__).resolve().parent/'constellation'
            return dict(data_root=str(self.root),package=str(base/'package'),skill=str(base/'skills/chiron-constellation'),cpu=os.cpu_count(),disk_free=shutil.disk_usage(self.root).free,platform=platform.system(),gpu=None,npu=None)
        if op in ('infer','models'):return self.provider(d,key)
        if op in ('store','load','list'):
            with self.lock,self.db:
                if op=='list':return dict(keys=[r[0] for r in self.db.execute('select k from kv') if r[0].startswith(d.get('prefix',''))])
                if op=='store':
                    self.db.execute('insert or replace into kv values(?,?)',(d['key'],json.dumps(d['value'])))
                    return {}
                row=self.db.execute('select v from kv where k=?',(d['key'],)).fetchone()
                return dict(value=json.loads(row[0]) if row else None)
        if op in ('read','hash','stat','enumerate','write','mkdir','copy','move','delete'):
            p=self.path(d['path'],op not in ('read','stat','hash','enumerate','copy'))
            if op=='read':return dict(data=encode(p.read_bytes()))
            if op=='stat':return dict(size=p.stat().st_size,modified=p.stat().st_mtime_ns)
            if op=='hash':return dict(sha256=digest(p.read_bytes()))
            if op=='enumerate':return dict(files=[x.name for x in p.iterdir()])
            if op=='mkdir':p.mkdir(parents=True,exist_ok=True)
            if op=='write':
                b=decode(d['data'])
                p.parent.mkdir(parents=True,exist_ok=True)
                temp=p.with_name('.'+key+'.part')
                try:
                    with temp.open('xb') as out:
                        if out.write(b) != len(b):
                            raise OSError('Incomplete file write')
                        out.flush()
                        os.fsync(out.fileno())
                    if temp.read_bytes() != b:
                        raise OSError('File verification failed')
                    os.replace(temp,p)
                finally:
                    temp.unlink(missing_ok=True)
                return dict(path=str(p),size=len(b),sha256=digest(b))
            if op in ('copy','move'):
                dest=self.path(d['to'],True)
                if dest.exists():raise FileExistsError('Destination exists')
                (shutil.copyfile if op=='copy' else shutil.move)(p,dest)
            if op=='delete':
                if not d.get('expected') or digest(p.read_bytes())!=d['expected']:raise PermissionError('Revision not granted')
                p.unlink()
            return dict(path=str(p))
        if op=='process':
            argv=d['argv']; cwd=self.path(d['cwd'],True)
            runtime=[str(Path(sys.executable).resolve().with_name('python.exe')),'-I','-B','-c','import sys; print(sys.version)']
            if argv!=runtime or cwd!=self.exports:
                raise PermissionError('Process grant required')
            return launch(argv,cwd,self.ctx.stop,lambda pid:self.event(key,'process','started',pid=pid,parent=self.ctx.id))
        raise NotImplementedError('Capability unavailable')

def launch(argv,cwd,stop,announce):
    if not isinstance(argv,list) or not argv or not Path(argv[0]).is_absolute():raise ValueError('Use an absolute executable and argument list')
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','PATH','COMSPEC','LANG','SYSTEMDRIVE'}}
    proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    announce(proc.pid)
    while True:
        if stop.is_set():proc.kill()
        try:stdout,stderr=proc.communicate(timeout=.2);break
        except subprocess.TimeoutExpired:continue
    return dict(pid=proc.pid,exit=proc.returncode,stdout=encode(stdout),stderr=encode(stderr),cancelled=stop.is_set())
