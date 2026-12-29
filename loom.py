"""Loom desktop. UTF-8 JSON-lines front end for the same local endpoint."""
import argparse,os,sys,threading,json,uuid,traceback
from pathlib import Path
from substrate import Host,digest
from constellation.application import Application

class Channel:
    def __init__(self,folder):
        self.host=h=Host(folder)
        self.app=Application(h.call)
        if hasattr(self.app,'observer'):
            def observe(row):
                if getattr(h.ctx,'supervise',False):
                    h.ctx.callback(dict(id=h.ctx.id,partial=True,observation=row))
            self.app.observer=observe
        self.threads=set()
        self.closing=False
    def send(self,req,callback):
        h=self.host
        key=req.get('id')
        if not isinstance(key,str) or not key or len(key)>128:
            callback(dict(id=None,ok=False,text='Invalid occurrence identity'));return
        op=req.get('op','input')
        def reject(why):
            h.event(key,op,'rejected',reason=why)
            callback(dict(id=key,ok=False,text=why))
        if req.get('session',h.session)!=h.session:return reject('Stale session')
        with h.lock:
            if self.closing:return reject('Channel closing')
            return self._admit(req,callback,key,op,reject)

    def _admit(self,req,callback,key,op,reject):
        h=self.host
        with h.db:
            if h.db.execute('select 1 from requests where id=?',(key,)).fetchone():
                return reject('Repeated occurrence')
            if op in ('cancel','quit'):
                if op=='quit':self.closing=True
                found=False
                for target,flag in h.active.items():
                    if op=='quit' or target==req.get('target'):
                        flag.set(); found=True
                ok=found or op=='quit'
                h.event(key,op,'returned',ok=ok,parent=req.get('target'))
                h.db.execute('insert into requests values(?,?,?)',(key,'returned',None))
                callback(dict(id=key,ok=ok,text='Cancellation requested' if found else 'No active operation'))
                return op=='quit'
            if not h.slots.acquire(False):return reject('Host at capacity')
            flag=h.active[key]=threading.Event()
            stamp=None if op=='settings' else digest(json.dumps(req,sort_keys=True).encode())
            h.db.execute('insert into requests values(?,?,?)',(key,'started',stamp))
            if op=='service':h.db.execute('insert into services values(?)',(key,))
            h.event(key,op,'received',sha256=stamp)
        def process():
            h.ctx.id=key
            h.ctx.callback=callback
            h.ctx.stream=bool(req.get('stream'))
            h.ctx.supervise=op=='input' and req.get('supervise') is True
            h.ctx.stop=flag
            try:
                h.ctx.files={Path(p).resolve() for p in req.get('attachments',[])}
                h.event(key,op,'started')
                if op=='processes':
                    with h.lock:
                        result=dict(ok=True,text='Process history',jobs=[dict(id=i,state=s) for i,s in
                            h.db.execute("select id,state from requests where id in (select id from services) order by rowid desc limit 50")])
                elif op=='service':
                    result=self.app.handle(dict(req,thread='service-'+key,text='/service '+req['text']))
                elif op=='revoke':
                    h.revoke(req['endpoint'])
                    result=dict(ok=True,text='Connection removed')
                elif op=='discover':
                    result=dict(ok=True,text='Discovered models',models=h.discover())
                elif op=='inventory':
                    result=dict(ok=True,text='Models',models=h.inventory(),pair=h.pair())
                elif op=='settings':
                    result=dict(ok=True,text='Provider settings',**h.settings(req))
                else:result=self.app.handle(req)
                h.check()
            except Exception as e:
                result=dict(ok=False,text=type(e).__name__+(': '+str(e) if op!='settings' else ': verify provider configuration'))
            with h.lock,h.db:
                h.active.pop(key,None)
                if flag.is_set():result=dict(ok=False,text='Interrupted. Check recorded effects before retrying.')
                phase='interrupted' if flag.is_set() else 'completed' if result.get('ok') else 'failed'
                h.db.execute('update requests set state=? where id=?',(phase,key))
                h.event(key,op,phase,ok=result.get('ok',False))
                h.slots.release()
            try:
                callback(dict(result,id=key))
                h.event(key,op,'returned',ok=result.get('ok',False))
            finally:
                with h.lock:self.threads.discard(threading.current_thread())
        thread=threading.Thread(target=process,daemon=True)
        self.threads.add(thread)
        thread.start()
    def close(self):
        h=self.host
        with h.lock:
            self.closing=True
            for flag in h.active.values():flag.set()
            pending=list(self.threads)
        for t in pending:t.join(.15)
        h.event(h.session,'lifecycle','close',pending=len(h.active))
        if not h.active:h.db.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--headless',action='store_true')
    p.add_argument('--data',type=Path)
    args=p.parse_args()
    if args.data is None:
        args.data=Path(os.environ.get('LOCALAPPDATA') or Path.home())/'Loom'/'Profile'
    channel=Channel(args.data)
    try:
        if args.headless:
            lock=threading.Lock()
            def output(row):
                with lock:
                    sys.stdout.buffer.write(json.dumps(row,ensure_ascii=False).encode()+b'\n')
                    sys.stdout.buffer.flush()
            for line in sys.stdin.buffer:
                try:
                    req=json.loads(line)
                    if not isinstance(req,dict) or not isinstance(req.get('op'),str):raise ValueError()
                except (ValueError,TypeError):
                    output(dict(id=None,ok=False,text='Invalid JSON request'));continue
                if channel.send(req,output):break
            else:
                for t in list(channel.threads):t.join()
        else:
            import desktop
            desktop.run(channel.send,channel.host.root,channel.host)
    finally:channel.close()
if __name__=='__main__':main()
