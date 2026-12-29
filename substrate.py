"""Physical facilities. No application-specific commands or verdicts."""
import base64, ctypes, hashlib, http.client, json, os, platform, shutil, sqlite3, subprocess, sys, tempfile, threading, time, uuid
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone

def encode(b): return base64.b64encode(b).decode('ascii')
def decode(s): return base64.b64decode(s,validate=True)
def digest(b): return hashlib.sha256(b).hexdigest()

def tool_identity(path):
    stat = path.stat()
    changed = stat.st_ctime_ns
    if os.name == 'nt':
        # Windows st_ctime is creation time. Query FileBasicInfo.ChangeTime
        # through a shared, metadata-only handle without reading PATH binaries.
        api = ctypes.windll.kernel32
        create = api.CreateFileW
        create.restype = ctypes.c_void_p
        handle = ctypes.c_void_p(create(str(path), 0, 7, None, 3, 0, None))
        if handle.value == ctypes.c_void_p(-1).value:
            raise ctypes.WinError()
        try:
            info = (ctypes.c_int64 * 5)()
            if not api.GetFileInformationByHandleEx(handle, 0, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError()
            changed = info[3]
        finally:
            api.CloseHandle(handle)
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, changed)

def executable_digest(path, identity):
    if path.resolve(strict=True) != path or tool_identity(path) != identity:
        raise PermissionError('Executable changed since selection')
    with path.open('rb') as source:
        value = hashlib.file_digest(source, 'sha256').hexdigest()
    if tool_identity(path) != identity:
        raise PermissionError('Executable changed during verification')
    return value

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
            CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS models(url TEXT,model TEXT,details TEXT DEFAULT '{}',PRIMARY KEY(url,model));
            CREATE TABLE IF NOT EXISTS pair(id TEXT PRIMARY KEY,first_url TEXT,second_url TEXT,grants TEXT);
            CREATE TABLE IF NOT EXISTS endpoints(url TEXT PRIMARY KEY,model TEXT,remote INTEGER,secret TEXT);
            INSERT OR IGNORE INTO models(url,model) SELECT url,model FROM endpoints WHERE model<>'';
            CREATE TABLE IF NOT EXISTS current(url TEXT);""")
        self._allowance=None
        self.session=uuid.uuid4().hex
        self.seq=0
        self.ctx=threading.local()
        self.active={}
        self.slots=threading.BoundedSemaphore(24)
        self.event(self.session,'lifecycle','start')
        for (k,) in self.db.execute("select id from requests where state='started'").fetchall():
            self.event(k,'interrupted','uncertain')
            with self.db:self.db.execute("update requests set state='uncertain' where id=?",(k,))
    @property
    def allowance(self):
        # Replacement applications may never request bounded inference.
        with self.lock:
            if self._allowance is None:
                from constellation.residual import Allowance
                self._allowance=Allowance(self.db,self.lock)
            return self._allowance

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
                if req.get('model','').strip():
                    self.db.execute('insert or ignore into models(url,model) values(?,?)',(url,req['model'].strip()))
                if 'capabilities' in req:
                    self.db.execute('update models set details=? where url=? and model=?',
                                    (self.describe(req['capabilities']),url,req['model'].strip()))
                self.db.execute('delete from pair')
                if req.get('check_with'):
                    other=req['check_with'].strip().rstrip('/')
                    row=self.db.execute('select model,remote from endpoints where url=?',(other,)).fetchone()
                    if not row or not row[0] or not row[1] or not req.get('model','').strip():
                        raise PermissionError('Pair requires two named models and an authorized reviewer')
                    self.validate_url(url,False)
                    if self.validate_url(other,True).hostname in ('localhost','127.0.0.1','::1'):
                        raise PermissionError('Expected an external reviewer')
                    if os.getenv('LOOM_ENDPOINT'):raise PermissionError('Environment override active')
                    grants=req.get('routes',{'chat':'compare'})
                    if not isinstance(grants,dict) or not grants or any(v not in ('local','reviewer','compare','adaptive') for v in grants.values()):
                        raise ValueError('Expected explicit operation grants')
                    from constellation.intelligence import WORKSHOP
                    if set(grants)-{*WORKSHOP,'chat','hecate.enumerate','megistus.testgen','megistus.root_integration_testgen',
                                    'megistus.lower_plan','megistus.lower_code','loomgen.tool','loomgen.argument'}:
                        raise ValueError('Unknown operation grant')
                    self.db.execute('insert into pair values(?,?,?,?)',(uuid.uuid4().hex,url,other,json.dumps(grants)))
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
    @staticmethod
    def describe(data):
        allowed={'context','structured','tools','usd_per_million_input','usd_per_million_output'}
        if not isinstance(data,dict) or set(data)-allowed:raise ValueError('Unknown model capability')
        for k,v in data.items():
            if k in ('structured','tools'):
                if type(v)!=bool:raise ValueError(k)
            elif k=='context':
                if type(v)!=int or v<=0:raise ValueError(k)
            elif type(v) not in (float,int) or not 0<=v<float('inf'):raise ValueError(k)
        return json.dumps(data,allow_nan=False)

    def discover(self):
        config=self.settings()
        if os.getenv('LOOM_ENDPOINT') or not config['endpoint']:
            raise ValueError('Choose a saved provider first')
        result=self.call('models',expected=config['endpoint'])
        names=sorted({v.strip() for v in result['models'] if isinstance(v,str) and v.strip()})
        with self.lock,self.db:
            if self.settings()!=config:raise PermissionError('Provider changed')
            self.db.executemany('insert or ignore into models(url,model) values(?,?)',
                                [(config['endpoint'],name) for name in names])
        return names

    def revoke(self,url):
        with self.lock,self.db:
            self.db.execute('delete from pair where first_url=? or second_url=?',(url,url))
            for table in ('models','current','endpoints'):
                self.db.execute('delete from '+table+' where url=?',(url,))

    def inventory(self):
        with self.lock:
            rows=self.db.execute('''select m.url,m.model,e.remote,c.url is not null and e.model=m.model,m.details
                from models m join endpoints e on e.url=m.url left join current c on e.url=c.url
                order by m.url,m.model''')
            return [dict(endpoint=url,model=model,remote=bool(remote),current=bool(current),
                         id=digest(json.dumps([url,model]).encode()),details=json.loads(details),
                         locality="local" if urlsplit(url).hostname in ("localhost","127.0.0.1","::1") else "external")
                    for url,model,remote,current,details in rows]

    @staticmethod
    def process_profile(executable):
        # Grant a configuration location only to the standard Windows installation.
        # Never inherit authentication variables or the parent process environment.
        programs=os.environ.get('ProgramFiles')
        roaming=os.environ.get('APPDATA')
        if not programs or not roaming:return {}
        expected=Path(programs)/'GitHub CLI'/'gh.exe'
        if executable!=expected or not expected.is_file() or expected.resolve()!=expected:return {}
        folder=Path(roaming)/'GitHub CLI'
        if not folder.is_absolute() or not folder.is_dir():return {}
        return {'GH_CONFIG_DIR':str(folder),'GH_PROMPT_DISABLED':'1'}

    def runtimes(self):
        # Preserve the bundled interpreter and compiler. Resolve other tools in PATH order.
        result={'python':str(Path(sys.executable).resolve().with_name('python.exe'))}
        csc=Path(os.environ.get('WINDIR','C:/Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        if csc.is_file():result['csc']=str(csc.resolve())
        for entry in dict.fromkeys(os.get_exec_path()):
            folder=Path(entry.strip('"'))
            if not folder.is_absolute() or folder.drive.startswith('\\'):continue
            try:
                with os.scandir(folder) as items:
                    for item in items:
                        if not item.name.lower().endswith('.exe'):continue
                        name=item.name[:-4].casefold()
                        if not name or not name.isprintable() or name in result:continue
                        try:
                            if not item.is_file():continue
                            path=Path(item.path).resolve(strict=True)
                            if path.suffix.lower()=='.exe' and not path.drive.startswith('\\'):
                                result[name]=str(path)
                        except (OSError,RuntimeError,ValueError):continue
            except (OSError,ValueError):continue
        return result

    def eligible(self):
        with self.lock:
            if os.getenv('LOOM_ENDPOINT'):return []
            pair=self.pair()
            routes=pair.get('routes',{})
            result=[]
            for row in self.inventory():
                if row['current']:
                    role='local' if pair else 'default'
                elif pair and row['endpoint']==pair['recipients'][1] and row['model']==self.db.execute(
                        'select model from endpoints where url=?',(row['endpoint'],)).fetchone()[0]:
                    role='reviewer'
                else:continue
                result.append(dict(row,role=role,operations=[k for k,v in routes.items() if v in (role,'compare','adaptive')]))
            return result

    def pair(self):
        with self.lock:
            if os.getenv('LOOM_ENDPOINT'):return {}
            row=self.db.execute('select id,first_url,second_url,grants from pair join current on current.url=first_url').fetchone()
            if not row:return {}
            return dict(binding=row[0],recipients=list(row[1:3]),routes=json.loads(row[3]))
    def bounded(self,d,key):
        from constellation import residual
        limits=d['limits']
        parent=self.ctx.id
        index=limits['index']
        ticket=limits['ticket']
        if parent!=limits['parent'] or self.pair().get('binding')!=limits['binding']:
            raise PermissionError('Changed parent or binding')
        tokens=residual.input_bound(d['messages'])
        cost=0
        if index:
            if (d.get('operation') not in residual.OPERATIONS or not limits['binding']
                    or d.get('binding')!=limits['binding'] or d.get('index')!=1):
                raise PermissionError('Missing scoped reviewer binding')
            recipients=[r for r in self.eligible() if r['role']=='reviewer'
                        and d['operation'] in r['operations']]
            if len(recipients)!=1 or tokens>residual.MAX_INPUT:
                raise PermissionError('No eligible bounded recipient')
            recipient=recipients[0]
            cost=residual.price(recipient['details'],residual.MAX_INPUT)
            approval=getattr(self,'approve_residual',None)
            packet=dict(parent=parent,revision=limits['revision'],operation=d['operation'],
                        endpoint=recipient['endpoint'],model=recipient['model'],
                        messages=json.loads(json.dumps(d['messages'])),maximum_usd=cost,
                        input_limit=residual.MAX_INPUT,output_limit=residual.MAX_OUTPUT)
            if not approval or approval(packet) is not True:
                raise PermissionError('Exact residual and maximum cost require approval')
            tokens=residual.MAX_INPUT
        elif 'binding' in d:
            raise PermissionError('Unexpected local binding')
        self.check()
        if self.pair().get('binding')!=limits['binding']:
            raise PermissionError('Changed grant before reservation')
        self.allowance.reserve(parent,ticket,index,tokens,limits['depth'],cost)
        self.event(key,'allowance','reserved',parent=parent,ticket=ticket,index=index,
                   revision=limits['revision'],input_bound=tokens,maximum_usd=cost)
        usage=None
        try:
            if index:
                d['deadline']=time.monotonic()+residual.SECONDS
                d['max_tokens']=residual.MAX_OUTPUT
            else:
                d['max_tokens']=4096
            answer=self.timed_review(d,key) if index else self.provider(d,key)
            if self.pair().get('binding')!=limits['binding']:
                raise PermissionError('Changed grant after dispatch')
            usage=answer.get('usage')
            if usage and (usage.get('prompt_tokens',0)>tokens or
                          usage.get('completion_tokens',0)>d['max_tokens']):
                raise ValueError('Provider exceeded declared usage')
            return answer
        finally:
            self.allowance.settle(parent,ticket,usage)

    def timed_review(self,d,key):
        """A slow provider cannot extend the parent deadline by trickling bytes."""
        import queue
        reply=queue.Queue()
        context=vars(self.ctx).copy()
        expired=threading.Event()
        def worker():
            vars(self.ctx).update(context)
            self.ctx.expired=expired
            try:reply.put((True,self.provider(d,key)))
            except Exception as exc:reply.put((False,exc))
        threading.Thread(target=worker,daemon=True).start()
        try:
            while time.monotonic()<d['deadline']:
                self.check()
                try:
                    ok,value=reply.get(timeout=max(0,min(.05,d['deadline']-time.monotonic())))
                except queue.Empty:continue
                if time.monotonic()>=d['deadline']:break
                if not ok:raise value
                return value
            raise TimeoutError('Residual deadline elapsed')
        finally:
            expired.set()

    def provider(self,d,key):
        binding=d.get('binding')
        with self.lock:
            if 'binding' in d:
                pair=self.pair()
                if not binding or binding!=pair.get('binding') or d.get('index') not in (0,1):
                    raise PermissionError('Expired connection grant')
                grant=pair['routes'].get(d.get('operation'))
                if grant not in ('compare','adaptive',('local','reviewer')[d['index']]):
                    raise PermissionError('Recipient outside operation grant')
                url=pair['recipients'][d['index']]
                model,remote,secret=self.db.execute('select model,remote,secret from endpoints where url=?',(url,)).fetchone()
                config=dict(endpoint=url,model=model,remote=bool(remote),token=protect(decode(secret),True).decode() if secret else '')
            else:config=self.settings(private=True)
        if d.get('expected',config['endpoint'])!=config['endpoint']:raise PermissionError('Changed recipient')
        if not config['endpoint']:
            raise RuntimeError('No inference provider configured. Choose a resource in Settings.')
        u=self.validate_url(config['endpoint'],config['remote'])
        if d.get('limits') and not d['limits']['index']:
            self.validate_url(config['endpoint'],False)
        deadline=d.get('deadline')
        def remaining():
            self.check()
            if deadline is None:return 90
            left=deadline-time.monotonic()
            if left<=0:raise TimeoutError('Residual deadline elapsed')
            return left
        conn=(http.client.HTTPSConnection if u.scheme=='https' else http.client.HTTPConnection)(u.hostname,u.port,timeout=remaining())
        headers={'Content-Type':'application/json'}
        if config['token']:headers['Authorization']='Bearer '+config['token']
        def request(method,path,data=None):
            remaining()
            if binding and self.pair().get('binding')!=binding:raise PermissionError('Changed grant')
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
            if binding:
                self.event(key,'inference','dispatch',parent=self.ctx.id,binding=binding,index=d['index'],operation=d.get('operation'),ticket=d.get('ticket'),model=model,host=u.hostname)
            body=dict(model=model,messages=d['messages'],stream=True)
            if 'max_tokens' in d:body['max_tokens']=d['max_tokens']
            if binding and d.get('structured') and d['index']==1:
                body['response_format']={'type':'json_object'}
            r=request('POST','/chat/completions',json.dumps(body,ensure_ascii=False).encode())
            self.event(key,'inference','connected',parent=self.ctx.id,status=r.status)
            if 'event-stream' not in r.getheader('Content-Type',''):
                answer=json.load(r)
                remaining()
                return dict(text=answer['choices'][0]['message']['content'],usage=answer.get('usage'))
            parts=[];usage=None;ended=False
            for raw in r:
                remaining()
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
                        if self.ctx.stream and not d.get('silent'):self.ctx.callback(dict(id=self.ctx.id,partial=True,text=token,ok=True))
                    if item.get('finish_reason')=='stop':ended=True
            remaining()
            if not ended or not parts:raise RuntimeError('Incomplete provider stream')
            return dict(text=''.join(parts),usage=usage)
        finally:conn.close()
    def examine_genesis(self, work, frame):
        from constellation.examination import examine
        return examine(self, work, frame)

    def check(self):
        if getattr(self.ctx,'expired',None) and self.ctx.expired.is_set():
            raise TimeoutError('Expired review')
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
        if op=='genesis':
            from constellation.genesis_runtime import execute
            return execute(self,key,**d)
        if op=='runtimes':
            paths=self.runtimes()
            if not d.get('bindings'):return paths
            # Capture metadata only. Only the selected binary needs a digest.
            bound={}
            for name,path in paths.items():
                try:bound[name]=(path,tool_identity(Path(path)))
                except OSError:continue
            return bound
        if op=='pair':return self.pair()
        if op=='resource':
            base=Path(__file__).resolve().parent/'constellation'
            return dict(intelligence=self.eligible(),data_root=str(self.root),package=str(base/'package'),skill=str(base/'skills/chiron-constellation'),cpu=os.cpu_count(),disk_free=shutil.disk_usage(self.root).free,platform=platform.system(),gpu=None,npu=None)
        if op=='models':return self.provider(d,key)
        if op=='infer':
            started=time.monotonic()
            try:
                answer=self.bounded(d,key) if 'limits' in d else self.provider(d,key)
            except Exception:
                self.event(key,op,'uncertain',parent=self.ctx.id,ticket=d.get('ticket'),
                           elapsed_ms=round(1000*(time.monotonic()-started)))
                raise
            answer['elapsed_ms']=round(1000*(time.monotonic()-started))
            return answer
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
            argv=d['argv']
            if (not isinstance(argv,list) or not argv or not all(isinstance(v,str) and '\0' not in v for v in argv)
                    or not Path(argv[0]).is_absolute() or Path(argv[0]).suffix.lower()!='.exe'):
                raise ValueError('Expected an absolute Windows executable and a list of arguments')
            argv=list(argv)
            cwd=self.path(d['cwd'],True)
            runtime=[str(Path(sys.executable).resolve().with_name('python.exe')),'-I','-B','-c','import sys; print(sys.version)']
            if set(d)-{'argv','cwd','env','stdin','timeout','tool_identity'}:
                raise ValueError('Unsupported process option')
            timeout=d.get('timeout',60)
            if type(timeout) not in (int,float) or not 0<timeout<=3600:
                raise ValueError('Invalid time limit')
            additions=dict(d.get('env',{}))
            if any(not isinstance(k,str) or not k or '=' in k or '\0' in k or
                   not isinstance(v,str) or '\0' in v for k,v in additions.items()):
                raise ValueError('Invalid process environment')
            data=decode(d.get('stdin',''))
            if argv!=runtime or cwd!=self.exports or additions or data or 'tool_identity' in d:
                approve=getattr(self,'approve_process',None)
                if not approve:raise PermissionError('Process grant required')
                executable=Path(argv[0]).resolve(strict=True)
                if executable.suffix.lower()!='.exe':raise PermissionError('Executable required')
                if 'tool_identity' in d and executable!=Path(argv[0]):
                    raise PermissionError('Executable changed since selection')
                identity=d['tool_identity'] if 'tool_identity' in d else tool_identity(executable)
                fingerprint=executable_digest(executable,identity)
                argv[0]=str(executable)
                if not additions:
                    additions=self.process_profile(executable)
                request=dict(argv=argv.copy(),cwd=str(cwd),env=additions.copy(),timeout=timeout,
                             input_bytes=len(data),input_sha256=digest(data),executable_sha256=fingerprint)
                if approve(request) is not True:raise PermissionError('Process grant required')
                if executable_digest(executable,identity)!=fingerprint:
                    raise PermissionError('Executable changed during approval')
            self.check()
            return launch(argv,cwd,self.ctx.stop,
                lambda pid:self.event(key,'process','started',pid=pid,parent=self.ctx.id),
                data,additions,timeout)
        raise NotImplementedError('Capability unavailable')


class ProcessGroup:
    """Bind a suspended child to a kill-on-close Windows job before its first instruction."""
    def __init__(self):
        from ctypes import wintypes as w
        self.api=k=ctypes.WinDLL('kernel32',use_last_error=True)
        for name in ('CreateJobObjectW','CreateToolhelp32Snapshot','OpenThread'):
            getattr(k,name).restype=w.HANDLE
        self.handle=w.HANDLE(k.CreateJobObjectW(None,None))
        if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
        # JOBOBJECT_BASIC_LIMIT_INFORMATION on Windows x64.
        class Limits(ctypes.Structure):
            _fields_=[('process_time',ctypes.c_longlong),('job_time',ctypes.c_longlong),
                      ('flags',w.DWORD),('min_ws',ctypes.c_size_t),('max_ws',ctypes.c_size_t),
                      ('count',w.DWORD),('affinity',ctypes.c_size_t),('priority',w.DWORD),('schedule',w.DWORD)]
        class Extended(ctypes.Structure):
            _fields_=[('limits',Limits),('io',ctypes.c_ulonglong*6),('memory',ctypes.c_size_t*4)]
        limits=Extended()
        limits.limits.flags=0x2000
        if not k.SetInformationJobObject(self.handle,9,ctypes.byref(limits),ctypes.sizeof(limits)):
            err=ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(err)

    def start(self,proc):
        from ctypes import wintypes as w
        k=self.api
        if not k.AssignProcessToJobObject(self.handle,w.HANDLE(int(proc._handle))):
            raise ctypes.WinError(ctypes.get_last_error())
        # Popen closes its primary thread handle. A suspended new process has one thread.
        snap=w.HANDLE(k.CreateToolhelp32Snapshot(4,0))
        if snap.value==w.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry=(w.DWORD*7)()
            entry[0]=ctypes.sizeof(entry)
            more=k.Thread32First(snap,ctypes.byref(entry))
            while more:
                if entry[3]==proc.pid:
                    thread=w.HANDLE(k.OpenThread(2,False,entry[2]))
                    if not thread:raise ctypes.WinError(ctypes.get_last_error())
                    try:
                        if k.ResumeThread(thread)==-1:raise ctypes.WinError(ctypes.get_last_error())
                        return
                    finally:k.CloseHandle(thread)
                more=k.Thread32Next(snap,ctypes.byref(entry))
            raise OSError('No primary process thread')
        finally:k.CloseHandle(snap)

    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle=None


def launch(argv,cwd,stop,announce,data,additions,timeout):
    # Windows communicate writes pipe input synchronously. A non-reading child
    # must not keep the caller from reaching cancellation or its deadline.
    with tempfile.TemporaryFile() as source:
        source.write(data)
        source.seek(0)
        return run_child(argv,cwd,stop,announce,source,additions,timeout)


def run_child(argv,cwd,stop,announce,source,additions,timeout):
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','SYSTEMDRIVE'}}
    env.update(additions)
    job=ProcessGroup()
    try:
        with subprocess.Popen(argv,cwd=cwd,env=env,stdin=source,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW|4) as proc:
            try:
                started=time.monotonic()
                job.start(proc)
                announce(proc.pid)
                cancelled=timed_out=False
                while True:
                    remaining=timeout-(time.monotonic()-started)
                    if stop.is_set() or remaining<=0:
                        cancelled=stop.is_set()
                        timed_out=not cancelled
                        job.close()
                        stdout,stderr=proc.communicate(timeout=5)
                        break
                    try:
                        stdout,stderr=proc.communicate(timeout=min(.1,remaining))
                        break
                    except subprocess.TimeoutExpired:pass
                return dict(pid=proc.pid,exit=proc.returncode,stdout=encode(stdout),stderr=encode(stderr),
                            cancelled=cancelled,timed_out=timed_out,elapsed_ms=int((time.monotonic()-started)*1000))
            finally:
                job.close()
                if proc.poll() is None:proc.kill()
    finally:job.close()
