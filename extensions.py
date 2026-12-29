"""Data-only addenda. No user-supplied executable or expression is loaded."""
import datetime
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path

SOURCE = Path(__file__).resolve()
BUNDLED = SOURCE.parent / 'addenda'
FIELDS = ('utc','id','parent','op','action','phase','status','ok','scope','actor',
          'recipient','worker','sequence','resource','revision','reason','evidence',
          'ticket','stage','record','address')
PERMISSIONS = {'observations','selection'}


def manifest(raw):
    if len(raw) > 16384:
        raise ValueError('Addendum exceeds the 16 KiB limit.')
    m = json.loads(raw)
    required = {'id','name','layout','api','permissions','version','description'}
    if not isinstance(m, dict) or set(m) != required or m['api'] != 1:
        raise ValueError('Incompatible addendum format. A v1 manifest is required.')
    if not re.fullmatch('[a-z][a-z0-9_-]{0,47}', m['id']):
        raise ValueError('Invalid addendum ID.')
    if m['layout'] not in ('timeline','graph'):
        raise ValueError('Unsupported view capability.')
    if not isinstance(m['permissions'], list) or 'observations' not in m['permissions'] or set(m['permissions']) - PERMISSIONS:
        raise ValueError('Invalid permission request.')
    if not all(isinstance(m[k], str) and 0 < len(m[k]) <= 200 for k in ['name','description','version']):
        raise ValueError('Invalid package metadata.')
    return m


def metadata(e):
    """Project only declared scalar observations. Never send message bodies or settings."""
    return {k: v[:256] if isinstance(v,str) else v for k,v in e.items()
            if k in FIELDS and type(v) in (str,bool,float,int)}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Catalog:
    def __init__(self, root):
        self.root = Path(root)/'addenda'
        self.root.mkdir(exist_ok=True, parents=True)
        self.running = {}

    def audit(self, action, name, **extra):
        with (self.root/'activity.jsonl').open('a',encoding='utf-8') as fh:
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            print(json.dumps(dict(utc=now,action=action,package=name,**extra)),file=fh)

    def index(self):
        entries = {}
        for path in self.root.glob('*.loom.json'):
            try:
                raw = path.read_bytes()
                info = manifest(raw)
                if path.name == info['id']+'.loom.json':
                    entries[info['id']] = (info,digest(raw))
            except (OSError,ValueError,TypeError):
                continue
        return entries

    def install(self, raw, approved):
        info = manifest(raw)
        if set(approved) != set(info['permissions']):
            raise PermissionError('Required permissions not granted.')
        key = info['id']
        self.stop(key)
        path = self.root/(key+'.loom.json')
        tmp = path.with_suffix('.partial')
        tmp.write_bytes(raw)
        os.replace(tmp,path)
        self.audit('install',key,version=info['version'],sha256=digest(raw),grants=sorted(approved))
        return info

    def remove(self,key):
        if key not in self.index():
            raise KeyError(key)
        self.stop(key)
        (self.root/(key+'.loom.json')).unlink()
        self.audit('revoke',key)

    def stop(self,key):
        view = self.running.pop(key,None)
        if view:
            view.close()
            self.audit('stop',key)

    def start(self,key):
        info,revision = self.index()[key]
        self.stop(key)
        self.running[key] = Viewer(info,revision)
        self.audit('activate',key,sha256=revision)
        return self.running[key]

    def events(self,entries):
        for key,view in tuple(self.running.items()):
            if self.index().get(key,(None,None))[1] != view.revision:
                self.stop(key)
                continue
            try:
                view.put({'events':[metadata(row) for row in entries if isinstance(row,dict)]})
            except queue.Full:
                self.audit('observer-overflow',key)
                self.stop(key)

    def poll(self,on_select):
        for key,view in tuple(self.running.items()):
            if view.process.poll() is not None:
                self.audit('exit',key,returncode=view.process.returncode)
                self.stop(key)
                continue
            if self.index().get(key,(None,None))[1] != view.revision:
                self.stop(key)
                continue
            while not view.incoming.empty():
                target=view.incoming.get_nowait()
                if 'selection' in view.info['permissions'] and target in view.allowed:
                    self.audit('inspect',key,target=target)
                    on_select(target)


class Viewer:
    def __init__(self,info,revision):
        self.info,self.revision=info,revision
        self.outgoing=queue.Queue(128)
        self.incoming=queue.Queue(128)
        self.allowed=set()
        env={k:v for k,v in os.environ.items() if k.upper() in
             {'SYSTEMROOT','TEMP','TMP','WINDIR','TCL_LIBRARY','TK_LIBRARY','SYSTEMDRIVE'}}
        self.process=subprocess.Popen([sys.executable,'-I','-B',str(SOURCE),'--view'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=env)
        threading.Thread(target=self.write,daemon=True).start()
        threading.Thread(target=self.read,daemon=True).start()
        self.put({'manifest':info})

    def put(self,msg):
        if 'events' in msg:
            if not hasattr(self,'observed'):self.observed=set()
            novel=[]
            for e in msg['events']:
                if e.get('id'):self.allowed.add(e['id'])
                signature=tuple(e.get(k) for k in ('utc','id','phase','action','sequence'))
                if e.get('id') and signature in self.observed:continue
                self.observed.add(signature)
                novel.append(e)
            if not novel:return
            msg={'events':novel}
        self.outgoing.put_nowait(msg)

    def write(self):
        if self.process.stdin is None:return
        try:
            while (data:=self.outgoing.get()) is not None:
                self.process.stdin.write(json.dumps(data).encode()+b'\n')
                self.process.stdin.flush()
        except (OSError,ValueError):
            pass

    def read(self):
        if self.process.stdout is None:return
        try:
            for line in self.process.stdout:
                key=json.loads(line)['target']
                if isinstance(key,str):
                    self.incoming.put_nowait(key)
        except (KeyError,TypeError,ValueError,OSError,queue.Full):
            pass

    def close(self):
        try:
            self.outgoing.put_nowait(None)
        except queue.Full:
            pass
        if self.process.poll() is None:
            self.process.terminate()
        threading.Thread(target=self.process.wait,daemon=True).start()


def run_view():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    info=json.loads(sys.stdin.buffer.readline())['manifest']
    manifest(json.dumps(info))
    graph=info['layout']=='graph'
    root=tk.Tk()
    root.title(info['name']+'  ·  Loom')
    root.geometry('1000x670')
    root.minsize(760,450)
    bar=tk.Frame(root,bg='#122633',padx=16,pady=12)
    bar.pack(fill='x')
    tk.Label(bar,text=info['name'],bg='#122633',fg='#ecf3ef',font=('Segoe UI Semibold',16)).pack(side='left')
    state=tk.StringVar(value='Live')
    tk.Label(bar,textvariable=state,bg='#122633',fg='#8de0ce').pack(side='left',padx=10)
    detail=tk.Text(root,height=7,wrap='word',font=('Consolas',10),relief='flat',padx=14,pady=10)
    detail.pack(side='bottom',fill='x')
    board=tk.Frame(root)
    board.pack(fill='both',expand=True)
    if graph:
        panel=tk.Canvas(board,bg='#eef2f3',highlightthickness=0)
    else:
        panel=ttk.Treeview(board,columns=('utc','op','phase','id','parent'),show='headings')
        for key,width in [('utc',128),('op',190),('phase',125),('id',230),('parent',170)]:
            panel.heading(key,text=key.upper())
            panel.column(key,width=width)
    sy=ttk.Scrollbar(board,orient='vertical',command=panel.yview)
    sx=ttk.Scrollbar(board,orient='horizontal',command=panel.xview)
    panel.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
    sy.pack(side='right',fill='y')
    sx.pack(side='bottom',fill='x')
    panel.pack(fill='both',expand=True)
    live=[]
    archive=None
    chosen=None
    zoom=1
    timer=None
    def show(row):
        nonlocal chosen
        chosen=row
        detail.configure(state='normal')
        detail.delete('1.0','end')
        detail.insert('1.0',json.dumps(row,indent=2,ensure_ascii=False))
        detail.configure(state='disabled')
    def send():
        if chosen and archive is None and chosen.get('id'):
            print(json.dumps({'target':chosen['id']}),flush=True)
    def follow():
        if not chosen or not chosen.get('ticket'):return
        rows=live if archive is None else archive
        for i,row in enumerate(rows):
            if (row.get('ticket')==chosen['ticket'] and
                    (row.get('parent')==chosen.get('id') or chosen.get('parent')==row.get('id'))):
                show(row)
                if graph:
                    panel.yview_moveto(i/max(len(rows),1))
                else:
                    panel.selection_set(str(i))
                    panel.see(str(i))
                return
        state.set('No linked observation yet')
    def render():
        rows=live if archive is None else archive
        state.set(('Live' if archive is None else 'Replay')+'   /   '+str(len(rows))+' records')
        if isinstance(panel,ttk.Treeview):
            panel.delete(*panel.get_children())
            for i,row in enumerate(rows):
                panel.insert('','end',iid=str(i),values=(str(row.get('utc',''))[11:23],row.get('op',row.get('action','')),
                    row.get('phase',row.get('status','')),row.get('id',''),row.get('parent','')))
            panel.yview_moveto(1)
            return
        panel.delete('all')
        positions={}
        for i,row in enumerate(rows):
            key=row.get('id')
            parent=row.get('parent')
            phase=str(row.get('phase',row.get('status','')))
            returned=phase.lower() in ('result','returned','response','complete','failed','done')
            col=2 if parent else 1
            x,y=(40+col*225)*zoom,(26+i*76)*zoom
            prev=positions.get(key) or positions.get(parent)
            if prev:
                panel.create_line(prev[0]+88*zoom,prev[1]+52*zoom,x+88*zoom,y,arrow='last',fill='#6d8793',width=2)
            elif parent:
                panel.create_text(x-15,y+18,anchor='e',fill='#a64b33',text='Missing parent · '+str(parent)[:12])
            if returned and parent in positions:
                px,py=positions[parent]
                panel.create_line(x+180*zoom,y+22*zoom,820*zoom,y+22*zoom,fill='#167362')
                panel.create_line(820*zoom,y+22*zoom,820*zoom,py+18*zoom,fill='#167362')
                panel.create_line(820*zoom,py+18*zoom,px+180*zoom,py+18*zoom,arrow='last',fill='#167362')
            color='#e8cbbd' if row.get('ok') is False or phase=='held' else '#bee1d9' if returned else '#d5e0eb'
            tag='row'+str(i)
            panel.create_rectangle(x,y,x+180*zoom,y+52*zoom,fill=color,outline='#93a7af',tags=tag)
            title=str(row.get('op',row.get('action','event')))[:21]
            panel.create_text(x+10*zoom,y+25*zoom,text=title+'\n'+str(key)[:10]+'  '+phase[:10],
                anchor='w',font=('Segoe UI',max(7,int(10*zoom))),fill='#132738',tags=tag)
            panel.tag_bind(tag,'<Button-1>',lambda event,r=row:show(r))
            if key:positions[key]=(x,y)
        panel.configure(scrollregion=panel.bbox('all') or (0,0,1,1))
    def adjust(mult):
        nonlocal zoom
        zoom=max(.6,min(2,zoom*mult))
        render()
    def select(event):
        if isinstance(panel,ttk.Treeview) and panel.selection():
            rows=live if archive is None else archive
            show(rows[int(panel.selection()[0])])
    def replay():
        nonlocal archive,chosen,timer
        path=filedialog.askopenfilename(parent=root,filetypes=[('Event archive','*.jsonl')])
        if not path:return
        try:
            entries=[metadata(json.loads(line)) for line in Path(path).read_text(encoding='utf8').splitlines() if line.strip()]
        except Exception as e:
            messagebox.showerror('Replay failed',str(e),parent=root)
            return
        archive=[]
        chosen=None
        if timer:root.after_cancel(timer)
        def step():
            nonlocal timer
            if archive is None or len(archive)>=len(entries):return
            archive.append(entries[len(archive)])
            render()
            timer=root.after(200,step)
        step()
    def save():
        path=filedialog.asksaveasfilename(parent=root,defaultextension='.jsonl')
        if path: Path(path).write_text(''.join(json.dumps(row)+'\n' for row in live),encoding='utf8')
    def resume():
        nonlocal archive,chosen
        archive=chosen=None
        render()
    def btn(label,command):
        ttk.Button(bar,text=label,command=command).pack(side='right',padx=3)
    if 'selection' in info['permissions']:btn('Inspect',send)
    btn('Follow',follow)
    btn('Live',resume)
    btn('Replay…',replay)
    btn('Export…',save)
    if graph:
        btn('+',lambda:adjust(1.2))
        btn('−',lambda:adjust(1/1.2))
        panel.bind('<MouseWheel>',lambda e:panel.yview_scroll(-int(e.delta/120),'units'))
    else:
        panel.bind('<<TreeviewSelect>>',select)
    pending=queue.Queue()
    def receive():
        try:
            for line in sys.stdin.buffer:pending.put(json.loads(line)['events'])
        finally:pending.put(None)
    def tick():
        changed=False
        while not pending.empty():
            batch=pending.get_nowait()
            if batch is None:return root.destroy()
            live.extend(batch)
            changed=True
        if changed and archive is None:render()
        root.after(300,tick)
    threading.Thread(target=receive,daemon=True).start()
    tick()
    root.mainloop()


if __name__=='__main__' and '--view' in sys.argv:
    run_view()
