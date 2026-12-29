"""Loom desktop. The local payload supplies all application actions."""
import json
import math
import os
from pathlib import Path
import queue
import re
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from uuid import uuid4

from extensions import BUNDLED, Catalog, manifest

INK='#142833'
NAVY='#142633'
PAPER='#fafaf7'
MUTED='#576d77'
TEAL='#006d61'
SAGE='#b0edda'
RULE='#d6dfda'
FONT=('Segoe UI',11)
HEAD=('Segoe UI Semibold',11)


def button(parent,title,action,bg=PAPER,fg=INK):
    return tk.Button(parent,text=title,command=action,relief='flat',bd=0,padx=12,pady=7,
                     cursor='hand2',font=('Segoe UI Semibold',10),background=bg,foreground=fg,
                     activebackground='#c9e6df',activeforeground=INK)


def render(box,text):
    """Render supplied Markdown using inert text tags. Never evaluate supplied HTML."""
    fence=False
    for line in str(text).splitlines():
        if line.lstrip().startswith('~~~') or line.lstrip().startswith(chr(96)*3):
            fence=not fence
        elif fence or line.strip().startswith('|'):
            box.insert('end',line+'\n','code')
        elif line.startswith('#'):
            box.insert('end',line.lstrip('# ')+'\n','heading')
        else:
            if line.startswith(('- ','* ')):line='  •   '+line[2:]
            for n,s in enumerate(line.split('**')):
                box.insert('end',s,'strong' if n%2 else 'body')
            box.insert('end','\n','body')


def review_routes(op):
    if op == 'workshop':
        from constellation.intelligence import WORKSHOP
        return dict.fromkeys(WORKSHOP, 'adaptive')
    return {op:'compare' if op=='chat' else 'adaptive'}


def review_settings(operations, input_rate, output_rate, details):
    result={}
    if operations:
        result['routes']={key:value for op in operations for key,value in review_routes(op).items()}
    if input_rate or output_rate:
        try:
            rates=[float(input_rate),float(output_rate)]
        except ValueError:
            raise ValueError('Supply both input and output rates in USD per million tokens.')
        if not all(math.isfinite(n) and n>=0 for n in rates) or not math.isfinite(sum(rates)*1024):
            raise ValueError('Use finite nonnegative token rates.')
        result['capabilities']=dict(details,usd_per_million_input=rates[0],usd_per_million_output=rates[1])
    return result


class Desktop:
    def __init__(self,root,send,data):
        self.root=root
        self.send=send
        self.data=Path(data)
        self.catalog=Catalog(data)
        self.inbox=queue.Queue()
        self.files=[]
        self.pending={}
        self.streams={}
        self.cwd=('default','main')
        self.cursor=0
        self.live_events=set()
        self.thread=tk.StringVar(value='main')
        self.project=tk.StringVar(value='default')
        self.signal=tk.StringVar(value='Starting…')
        self.nfiles=tk.StringVar()
        self.info=tk.StringVar(value='Connecting to local runtime')
        self.kit=tk.StringVar(value='Addenda')
        root.title('Loom  ·  Constellation')
        root.configure(bg=PAPER)
        root.minsize(820,560)
        try:
            root.geometry((self.data/'window.txt').read_text().strip())
        except (OSError,tk.TclError):
            root.geometry('1120x780')
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<F11>',lambda _:root.attributes('-fullscreen',not root.attributes('-fullscreen')))
        root.bind('<Escape>',lambda _:root.attributes('-fullscreen',False))
        root.bind('<Control-f>',lambda _:(self.find.focus_set(),self.find.select_range(0,'end')))
        root.bind('<Control-o>',lambda _:self.attach())
        side=tk.Frame(root,width=208,bg=NAVY,padx=16,pady=20)
        side.pack(side='left',fill='y')
        side.pack_propagate(False)
        logo=tk.Canvas(side,bg=NAVY,height=52,width=170,bd=0,highlightthickness=0)
        logo.pack(fill='x')
        for k in range(4):
            logo.create_line(3+k*6,13,3+k*6,35,fill=SAGE,width=3)
            logo.create_line(1,16+k*5,25,16+k*5,fill=SAGE,width=2)
        logo.create_text(37,24,text='Loom',anchor='w',fill='white',font=('Segoe UI Semibold',21))
        for label,var in [('PROJECT',self.project),('CONVERSATION',self.thread)]:
            tk.Label(side,text=label,bg=NAVY,fg='#97b5be',font=('Segoe UI Semibold',9)).pack(anchor='w',pady=(24,5))
            e=tk.Entry(side,textvariable=var,relief='flat',font=FONT,fg='white',bg='#233f50',insertbackground='white')
            e.pack(fill='x',ipady=6)
            e.bind('<Return>',lambda _:self.switch())
        button(side,'Open conversation',self.switch,'#315565','white').pack(fill='x',pady=(9,5))
        button(side,'＋  New conversation',self.new,NAVY,SAGE).pack(fill='x')
        tk.Label(side,textvariable=self.info,bg=NAVY,fg='#afc4ce',font=('Segoe UI',9),justify='left',
                 wraplength=171).pack(side='bottom',anchor='w',pady=(12,0))
        for title,fn in [('Settings',self.settings),('Addenda',self.addenda),('Activity',self.activity)]:
            b=button(side,title,fn,NAVY,'#ebf0f6')
            b.configure(anchor='w',padx=0)
            b.pack(side='bottom',fill='x')
        content=tk.Frame(root,bg=PAPER,padx=26,pady=18)
        content.pack(fill='both',expand=True)
        top=tk.Frame(content,bg=PAPER)
        top.pack(fill='x')
        tk.Label(top,text='Constellation',bg=PAPER,fg=INK,font=('Segoe UI Semibold',16)).pack(side='left')
        tk.Label(top,textvariable=self.signal,bg=PAPER,fg=TEAL,font=('Segoe UI',10)).pack(side='left',padx=12)
        button(top,'Find',self.search).pack(side='right')
        self.find=ttk.Entry(top,width=18)
        self.find.pack(side='right',padx=(4,0))
        self.find.bind('<Return>',lambda _:self.search())
        tk.Frame(content,height=1,bg=RULE).pack(fill='x',pady=12)
        hints=tk.Frame(content,bg=PAPER)
        hints.pack(fill='x',side='bottom',pady=(6,0))
        tk.Label(hints,text='Enter to send   ·   Shift + Enter for a new line',font=('Segoe UI',9),
                 fg=MUTED,bg=PAPER).pack(side='left')
        self.stop=button(hints,'Stop last',self.cancel,PAPER,'#a23523')
        self.stop.pack(side='right')
        composer=tk.Frame(content,bg='white',highlightbackground=RULE,highlightthickness=1,padx=10,pady=9)
        composer.pack(fill='x',side='bottom')
        self.editor=tk.Text(composer,bg='white',fg=INK,relief='flat',height=4,font=FONT,wrap='word',undo=True)
        self.editor.pack(fill='x',pady=4)
        self.editor.bind('<Return>',self.enter)
        button(composer,'Send  →',self.submit,TEAL,'white').pack(side='right')
        button(composer,'＋  File',self.attach,'white').pack(side='left')
        button(composer,'Folder',self.directory,'white').pack(side='left')
        tk.Label(composer,textvariable=self.nfiles,bg='white',fg=MUTED).pack(side='left')
        button(composer,'Clear',self.clear,'white',MUTED).pack(side='left')
        self.actions=tk.Frame(content,bg=PAPER)
        self.actions.pack(fill='x',side='bottom',pady=8)
        self.review_slot=tk.Frame(content,bg=PAPER)
        self.review_slot.pack(fill="x")
        log=tk.Frame(content,bg=PAPER)
        log.pack(fill='both',expand=True)
        box=self.box=tk.Text(log,wrap='word',font=FONT,bg=PAPER,fg=INK,relief='flat',highlightthickness=0,
                             padx=6,pady=10,spacing3=4,state='disabled',width=1,height=1)
        bar=ttk.Scrollbar(log,command=box.yview)
        box.configure(yscrollcommand=bar.set)
        bar.pack(fill='y',side='right')
        box.pack(fill='both',expand=True)
        for key,color in [('user',MUTED),('assistant',TEAL),('error','#a23523')]:
            box.tag_configure(key,font=('Segoe UI Semibold',9),foreground=color,spacing1=15,spacing3=6)
        box.tag_configure('body',spacing3=4)
        box.tag_configure('heading',font=('Segoe UI Semibold',14),spacing1=9)
        box.tag_configure('code',font=('Consolas',10),background='#edf2f1',lmargin1=12,lmargin2=12)
        box.tag_configure('strong',font=HEAD)
        box.tag_configure('hit',background='#ffda85')
        self.editor.focus_set()
        self.tick()
        self.request('status',self.status)
        self.request('history',self.history)

    def request(self,op,callback,**payload):
        key=uuid4().hex
        project,thread=self.cwd
        msg:dict=dict(id=key,op=op,project=project,thread=thread,**payload)
        if op=='input':
            msg['stream']=True
            msg['supervise']=True
            self.pending[key]=self.cwd
            self.signal.set('Working…')
        try:
            self.send(msg,lambda response:self.inbox.put((key,(project,thread),callback,response)))
        except Exception as exc:
            self.inbox.put((key,self.cwd,callback,dict(ok=False,text=str(exc))))
        return key

    def tick(self):
        try:
            while not self.inbox.empty():
                key,scope,callback,result=self.inbox.get_nowait()
                if not result.get('partial'):
                    self.pending.pop(key,None)
                if scope==self.cwd:
                    if result.get('partial'):
                        row=result.get('observation')
                        if row:
                            actor='Ada' if row['action']=='ada.checkpoint' else 'Horus'
                            self.signal.set(f"{actor} · {row['action']} · {row['status']}")
                            self.forward(dict(events=[row]))
                        else:
                            self.stream(key,result.get('text',''))
                    else:
                        tag=self.streams.pop(key,None)
                        if tag:
                            self.box.configure(state='normal')
                            self.box.delete(tag+'start',tag+'end')
                            self.box.mark_unset(tag+'start',tag+'end')
                            self.box.configure(state='disabled')
                        callback(result)
            if self.catalog.running:
                self.catalog.poll(lambda key:self.request('observe',self.output,target=key))
                path=self.data/'events.jsonl'
                if path.exists():
                    with path.open('rb') as f:
                        if path.stat().st_size<self.cursor:self.cursor=0
                        f.seek(self.cursor)
                        batch=[]
                        for _ in range(250):
                            line=f.readline()
                            if not line.endswith(b'\n'):break
                            self.cursor=f.tell()
                            try:batch.append(json.loads(line))
                            except ValueError:batch.append({'phase':'observation gap'})
                    if batch:self.catalog.events(batch)
        except Exception as exc:
            self.info.set('Interface error · '+str(exc)[:160])
        finally:
            self.root.after(90,self.tick)

    def status(self,r):
        self.signal.set('Ready' if r.get('ok') else 'Unavailable')
        self.info.set(str(r.get('text','Local runtime'))[:150])
        self.controls(r)

    def append(self,role,body):
        self.box.configure(state='normal')
        self.box.insert('end',str(role).upper()+'\n',role if role in ('assistant','error','user') else 'assistant')
        render(self.box,body)
        self.box.configure(state='disabled')
        self.box.see('end')

    def stream(self,key,fragment):
        tag=self.streams.get(key)
        self.box.configure(state='normal')
        if tag is None:
            tag=self.streams[key]='fragment'+key
            self.box.mark_set(tag+'start','end-1c')
            self.box.mark_gravity(tag+'start','left')
            self.box.insert('end','CONSTELLATION   /   '+key[:8]+'\n','assistant')
            self.box.mark_set(tag+'end','end-1c')
            self.box.insert('end','\n')
            self.box.mark_set(tag+'end','end-2c')
        self.box.insert(tag+'end',fragment)
        self.box.configure(state='disabled')
        self.box.see('end')

    def controls(self,r):
        if 'actions' not in r:return
        for b in self.actions.winfo_children():b.destroy()
        menu=tk.Menu(self.actions,tearoff=False)
        for i,action in enumerate(r['actions']):
            label=str(action.get('label','Select'))
            invoke=lambda a=action:self.submit(a)
            if i<3:
                button(self.actions,label,invoke,'#e9f0ec',TEAL).pack(side='left',padx=(0,4))
            else:menu.add_command(label=label,command=invoke)
        if menu.index('end') is not None:
            m=tk.Menubutton(self.actions,menu=menu,text='More  ▾',font=HEAD,bg=PAPER,fg=TEAL,cursor='hand2')
            m.pack(side='left')

    def history(self,r):
        if not r.get('ok'):return self.output(r)
        for tag in self.streams.values():self.box.mark_unset(tag+'start',tag+'end')
        self.streams.clear()
        self.box.configure(state='normal')
        self.box.delete('1.0','end')
        self.box.configure(state='disabled')
        for msg in r.get('messages',[]):
            self.append(msg['role'],msg['content'])
            if msg.get('select'):
                action=msg['select']
                self.box.configure(state='normal')
                self.box.window_create('end',window=button(self.box,action['label'],lambda a=action:self.submit(a),PAPER,TEAL))
                self.box.insert('end','\n')
                self.box.configure(state='disabled')
        if not r.get('messages'):self.append('assistant',r.get('text',''))
        self.controls(r)

    def output(self,r):
        if r.get('messages') and r.get('ok'):return self.history(r)
        self.signal.set('Working…' if self.pending else 'Ready' if r.get('ok') else 'Check response')
        if r.get('status')=='held' and r.get('job'):
            self.signal.set('Horus · held · review jobs')
        self.append('assistant' if r.get('ok') else 'error',r.get('text') or r.get('error') or str(r))
        self.controls(r)
        if r.get('artifact'):
            path=r['artifact'].get('path')
            if path:
                self.append('Artifact',path)
                self.box.configure(state='normal')
                self.box.window_create('end',window=button(self.box,'Show in folder',lambda p=path:self.reveal(p),PAPER,TEAL))
                self.box.insert('end','\n')
                self.box.configure(state='disabled')
        if r.get('events'):self.forward(r)

    def reveal(self,path):
        directory=Path(path).resolve().parent
        if messagebox.askyesno('Open folder',str(directory),parent=self.root):
            if directory.is_dir():os.startfile(str(directory))

    def enter(self,event):
        if event.state&1:return
        self.submit()
        return 'break'

    def submit(self,action=None):
        if (self.project.get().strip(),self.thread.get().strip())!=self.cwd:
            return messagebox.showwarning('Conversation','Open the selected conversation first.')
        text=action['text'] if action else self.editor.get('1.0','end-1c')
        paths=[] if action else self.files[:]
        if not (text or paths):return
        if not action:
            self.editor.delete('1.0','end')
            self.clear()
        self.append('user',text+''.join('\n＋ '+p for p in paths))
        self.request('input',self.output,text=text,attachments=paths,**({'target':action['target']} if action and 'target' in action else {}))

    def switch(self):
        scope=(self.project.get().strip(),self.thread.get().strip())
        if not all(scope):return
        self.cwd=scope
        self.clear()
        self.editor.delete('1.0','end')
        self.controls({'actions':[]})
        self.request('history',self.history)
        self.editor.focus_set()

    def new(self):
        name=simpledialog.askstring('Conversation','Conversation name',parent=self.root)
        if name:
            self.thread.set(name)
            self.switch()

    def search(self):
        q=self.find.get()
        if not q:return
        ranges=self.box.tag_ranges('hit')
        start=ranges[-1] if ranges else '1.0'
        self.box.tag_remove('hit','1.0','end')
        pos=self.box.search(q,start,'end',nocase=True) or self.box.search(q,'1.0','end',nocase=True)
        if pos:
            self.box.tag_add('hit',pos,pos+'+'+str(len(q))+'c')
            self.box.see(pos)
        else:self.root.bell()

    def cancel(self):
        for key,target in reversed(self.pending.items()):
            if target==self.cwd:
                self.request('cancel',self.output,target=key)
                break

    def attach(self):
        self.files.extend(filedialog.askopenfilenames(parent=self.root))
        self.nfiles.set(str(len(self.files))+' selected' if self.files else '')

    def directory(self):
        path=filedialog.askdirectory(parent=self.root)
        if path:
            self.files.append(path)
            self.nfiles.set(str(len(self.files))+' selected')

    def clear(self):
        self.files=[]
        self.nfiles.set('')

    def dialog(self,title):
        w=tk.Toplevel(self.root,bg=PAPER,padx=20,pady=18)
        w.title(title+'  ·  Loom')
        w.transient(self.root)
        tk.Label(w,text=title,bg=PAPER,fg=INK,font=('Segoe UI Semibold',15)).pack(anchor='w',pady=(0,15))
        return w

    def review(self,packet,resolve):
        panel=tk.Frame(self.review_slot,bg=PAPER)
        panel.pack(fill='x')
        genesis=packet.get('operation')=='genesis'
        examiner=packet.get('operation')=='examiner.independent'
        title=('Run generated software in Ubuntu with your user permissions? Approve only trusted work.'
               if genesis else 'Send the approved specification and candidate files to Codex for a fresh read-only examination?'
               if examiner else 'Send this identifier request externally? Names may be private.')
        tk.Label(panel,text=title,
                 bg=PAPER,fg=INK,font=HEAD).pack(anchor='w')
        controls=tk.Frame(panel,bg=PAPER)
        controls.pack(side='bottom',fill='x')
        button(controls,'Deny',lambda:resolve(False)).pack(side='right')
        button(controls,'Approve once',lambda:resolve(True),TEAL,'white').pack(side='right')
        if not genesis and not examiner:
            tk.Label(controls,text='Maximum USD '+str(packet['maximum_usd']),bg=PAPER,fg=INK).pack(side='left')
        view=tk.Text(panel,height=7,width=1,wrap='char',font=('Consolas',10))
        bar=ttk.Scrollbar(panel,command=view.yview)
        bar.pack(side='right',fill='y')
        view.configure(yscrollcommand=bar.set)
        view.pack(fill='x')
        view.insert('end',json.dumps(packet,ensure_ascii=True,indent=2))
        view.configure(state='disabled')
        return panel.destroy

    def settings(self):
        w=self.dialog('Intelligence connection')
        saved=ttk.Combobox(w,state='readonly',width=61)
        saved.pack(fill='x',pady=(0,8))
        choices=[]
        inputs={}
        for k,label in [('endpoint','Endpoint · OpenAI-compatible base URL'),('model','Model'),('secret','API key · Leave blank to keep stored credential')]:
            tk.Label(w,text=label,font=FONT,bg=PAPER,fg=MUTED).pack(anchor='w')
            inputs[k]=ttk.Entry(w,width=55,show='●' if k=='secret' else '')
            inputs[k].pack(pady=(4,12),fill='x',ipady=4)
        remote=tk.BooleanVar()
        forget=tk.BooleanVar()
        for label,var in [('Allow external transmission and potential provider charges',remote),('Forget stored key',forget)]:
            tk.Checkbutton(w,bg=PAPER,text=label,variable=var).pack(anchor='w')
        rates=tk.Frame(w,bg=PAPER)
        rates.pack(fill='x')
        tk.Label(rates,text='Reviewer USD per million tokens',bg=PAPER,fg=INK).pack(side='left')
        prices=[]
        for label in ('Input','Output'):
            tk.Label(rates,text=label,bg=PAPER).pack(side='left',padx=6)
            entry=ttk.Entry(rates,width=10)
            entry.pack(side='left')
            prices.append(entry)
        tk.Label(w,text='Optional HTTPS reviewer for a local model',bg=PAPER,fg=MUTED).pack(anchor='w')
        reviewer=ttk.Combobox(w,state='readonly')
        reviewer.pack(fill='x')
        toggles=tk.Frame(w,bg=PAPER)
        toggles.pack(fill='x')
        grants={}
        for op,label in [('chat','Share full chat and files'),('loomgen.tool','Review tool names'),
                         ('loomgen.argument','Review arguments')]:
            grants[op]=tk.BooleanVar()
            tk.Checkbutton(toggles,text=label,variable=grants[op],bg=PAPER).pack(side='left')
        grants['workshop']=tk.BooleanVar()
        tk.Checkbutton(w,text='Allow one full Workshop ticket per failed local reply to the reviewer (automatic)',
                       variable=grants['workshop'],bg=PAPER).pack(anchor='w')
        tk.Label(w,text='Tool reviews ask each time. Saving replaces custom routes.',
                 bg=PAPER,fg=MUTED).pack(anchor='w')
        def details():
            return next((x['details'] for x in choices
                         if x['model']==inputs['model'].get().strip()
                         and x['endpoint']==inputs['endpoint'].get().strip().rstrip('/')), {})
        def refresh_prices(*_):
            rates=details()
            for entry,name in zip(prices,('input','output')):
                entry.delete(0,'end')
                entry.insert(0,str(rates.get('usd_per_million_'+name,'')))
        identities=w.identities=[]
        for key in ('endpoint','model'):
            identity=tk.StringVar()
            inputs[key].configure(textvariable=identity)
            identity.trace_add('write',refresh_prices)
            identities.append(identity)
        def clear_grants(_=None):
            for choice in grants.values():choice.set(False)
        reviewer.bind('<<ComboboxSelected>>',clear_grants)
        def inventory(r):
            if not w.winfo_exists() or not r.get('ok'):return
            choices[:]=r['models']
            saved['values']=[x['model']+'   '+x['endpoint'] for x in choices]
            reviewer['values']=['']+sorted({x['endpoint'] for x in choices if x['locality']=='external'})
            current=r.get('pair') or {}
            refresh_prices()
            if current:
                reviewer.set(current['recipients'][1])
                for op,choice in grants.items():
                    choice.set(all(current['routes'].get(k)==v for k,v in review_routes(op).items()))
        def select(_):
            x=choices[saved.current()]
            for name,field in inputs.items():
                field.delete(0,'end')
                if name!='secret':field.insert(0,x[name])
            remote.set(x['remote'])
            forget.set(False)
            reviewer.set('')
            clear_grants()
            refresh_prices()
        saved.bind('<<ComboboxSelected>>',select)
        def discover(r):
            if not w.winfo_exists():return
            if not r.get('ok'):messagebox.showerror('Discovery',r['text'],parent=w)
            else:self.request('inventory',inventory)
        def remove():
            url=inputs['endpoint'].get().strip().rstrip('/')
            if messagebox.askyesno('Remove connection','Remove all models and the stored credential for '+url+'?',parent=w):
                self.request('revoke',applied,endpoint=url)
        actions=tk.Frame(w,bg=PAPER)
        actions.pack(fill='x',pady=6)
        ttk.Button(actions,text='Discover on active connection',command=lambda:self.request('discover',discover)).pack(side='left')
        ttk.Button(actions,text='Remove connection',command=remove).pack(side='right')
        self.request('inventory',inventory)
        def loaded(r):
            if not w.winfo_exists():return
            cfg=r.get('settings',r)
            for k in ['endpoint','model']:
                if not inputs[k].get():inputs[k].insert(0,cfg.get(k,''))
            remote.set(bool(cfg.get('remote')))
            refresh_prices()
        def applied(r):
            if r.get('ok'):
                if w.winfo_exists():w.destroy()
                self.request('status',self.status)
            else:messagebox.showerror('Settings',r.get('text','Settings were not saved.'))
        warning=tk.Label(w,bg=PAPER,fg='#a23523')
        warning.pack(anchor='w')
        def apply():
            selected=[op for op,var in grants.items() if var.get()]
            try:
                if bool(reviewer.get())!=bool(selected):
                    raise ValueError('Choose both a reviewer and its allowed operations, or clear both.')
                options=review_settings(selected,prices[0].get().strip(),prices[1].get().strip(),details())
            except ValueError as e:
                warning.configure(text=str(e))
                return
            self.request('settings',applied,**{k:v.get() for k,v in inputs.items()},remote=remote.get(),
                         forget=forget.get(),check_with=reviewer.get(),**options)
            inputs['secret'].delete(0,'end')
        button(w,'Save connection',apply,TEAL,'white').pack(anchor='e',pady=(16,0))
        self.request('settings',loaded)

    def activity(self):
        self.request('events',self.output)

    def forward(self,r):
        fresh=[]
        for row in r.get('events',[]):
            key=(row.get('id'),row.get('utc'))
            if key not in self.live_events:
                fresh.append(row)
                self.live_events.add(key)
        self.catalog.events(fresh)

    def addenda(self):
        w=self.dialog('Addenda')
        items=tk.Frame(w,bg=PAPER)
        items.pack(fill='x')
        def open_view(key):
            self.catalog.start(key)
            self.cursor=0
            self.live_events.clear()
            self.request('events',self.forward)
        def perform(fn,*a):
            try:fn(*a)
            except Exception as e:messagebox.showerror('Addenda',str(e),parent=w)
            redraw()
        def install(path):
            if not path:return
            raw=Path(path).read_bytes()
            spec=manifest(raw)
            if messagebox.askyesno('Install or replace',spec['name']+'  '+spec['version']+'\n'+spec['description']+
                                     '\n\nGrant access to '+', '.join(spec['permissions'])+' until removed?',parent=w):
                self.catalog.install(raw,spec['permissions'])
        def redraw():
            for child in items.winfo_children():child.destroy()
            entries=self.catalog.index()
            for key,(info,_) in entries.items():
                row=tk.Frame(items,bg=PAPER)
                row.pack(fill='x',pady=5)
                tk.Label(row,text=info['name']+'  '+info['version'],font=HEAD,fg=INK,bg=PAPER).pack(side='left')
                for title,fn in [('Remove',self.catalog.remove),('Stop',self.catalog.stop),('Open',open_view)]:
                    button(row,title,lambda k=key,f=fn:perform(f,k),PAPER,TEAL).pack(side='right')
            for p in sorted(BUNDLED.glob('*.loom.json')):
                if p.name[:-10] not in entries:
                    button(items,'Install '+p.name[:-10].title(),lambda path=p:perform(install,path),'#e9f0ec',TEAL).pack(fill='x',pady=2)
        redraw()
        button(w,'Install from file…',lambda:perform(install,filedialog.askopenfilename(parent=w,filetypes=[('Loom manifest','*.loom.json')])),TEAL,'white').pack(fill='x',pady=12)

    def close(self):
        if self.pending and not messagebox.askyesno('Close Loom','Work is in progress. Request shutdown now?'):return
        (self.data/'window.txt').write_text(self.root.geometry())
        for key in tuple(self.catalog.running):self.catalog.stop(key)
        self.request('quit',lambda _:self.root.destroy())
        self.root.after(3500,self.root.destroy)


def run(send,data_root,host=None):
    root=tk.Tk()
    if host is not None:
        prompts=queue.Queue()
        def approve(request,residual=False):
            answer=queue.Queue(1)
            stop=host.ctx.stop
            prompts.put((request,answer,stop,residual))
            while not stop.is_set():
                try:return answer.get(timeout=.1)
                except queue.Empty:pass
            return False
        def poll():
            nonlocal active
            try:
                if active:
                    if active['stop'].is_set() or ui.pending.get(active['parent'])!=ui.cwd:
                        active['resolve'](False)
                    return
                request,answer,stop,residual=prompts.get_nowait()
                if residual:
                    parent=request['parent']
                    if stop.is_set() or ui.pending.get(parent)!=ui.cwd:
                        answer.put(False)
                        return
                    slot=dict(stop=stop,parent=parent)
                    def resolve(allowed):
                        nonlocal active
                        if active is not slot:return
                        active=None
                        answer.put(allowed is True and not stop.is_set() and ui.pending.get(parent)==ui.cwd)
                        slot['close']()
                    slot['resolve']=resolve
                    try:slot['close']=ui.review(request,resolve)
                    except Exception:
                        answer.put(False)
                        raise
                    active=slot
                    return
                if not stop.is_set():
                    details=json.dumps(request,ensure_ascii=True,indent=2)
                    answer.put(messagebox.askyesno('Allow one local process?',
                        'This program runs with your Windows account permissions. '
                        'Only approve trusted commands.\n\n'+details,
                        parent=root,default='no'))
            except queue.Empty:pass
            finally:root.after(100,poll)
        active=None
        host.approve_process=approve
        host.approve_residual=lambda packet:approve(packet,True)
        host.approve_genesis=lambda packet:approve(packet,True)
        host.approve_examiner=lambda packet:approve(packet,True)
        root.after(100,poll)
    ui=Desktop(root,send,data_root)
    root.mainloop()
