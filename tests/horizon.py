"""Sequential desktop acceptance tests. Supply a fresh disposable profile directory."""
import sys,os,threading,queue,uuid,json,hashlib,subprocess,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from loom import Channel
out=Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT',None)
c=Channel(out/'profile')
h=c.host
h.ctx.id='fixture'
h.ctx.stop=threading.Event()
h.ctx.stream=False
h.ctx.files=set()
def send(text='',op='input',**kwargs):
    q=queue.Queue()
    c.send(dict(id=uuid.uuid4().hex,op=op,text=text,**kwargs),q.put)
    return q.get(timeout=60)
def rejects(fn):
    try:fn()
    except (ValueError,PermissionError,FileNotFoundError):return
    raise AssertionError('Expected rejection')
local='http://127.0.0.1:1234/v1'
external='https://review.invalid/v1'


for url,name in [(external,'R'),(local,'A'),(local,'B'),(local,'B')]:
    assert send(op='settings',endpoint=url,model=name,remote=url==external)['ok']
rows=send(op='inventory')['models']
assert len(rows)==len({r['id'] for r in rows})==3
assert [r['model'] for r in rows if r['current']]==['B']
assert all('secret' not in r and 'token' not in r for r in rows)
print('L01 registry passed')


class Provider:
    calls=[]
    def __init__(self,host,*a,**kw):self.host=host
    def request(self,method,path,body,headers):
        self.method=method
        self.calls.append((self.host,method,path,json.loads(body) if body else None))
    def getresponse(self):
        payload={'data':[{'id':s} for s in ['C','C','','B']]} if self.method=='GET' else {
            'choices':[{'message':{'content':'local' if self.host=='127.0.0.1' else 'reviewed'}}]}
        r=io.BytesIO(json.dumps(payload).encode())
        r.status=200
        r.getheader=lambda k,d:d
        return r
    def close(self):pass
with patch('http.client.HTTPConnection',Provider):
    assert send(op='discover')['models']==['B','C']
assert Provider.calls==[('127.0.0.1','GET','/v1/models',None)]
assert len(h.inventory())==4 and h.settings()['model']=='B'
print('L02 discovery passed')


caps=dict(context=8192,structured=False,tools=True,usd_per_million_input=0)
h.settings(dict(endpoint=local,model='B',capabilities=caps))
assert next(x for x in h.inventory() if x['current'])['details']==caps
for bad in [dict(context=0),dict(tools=1),dict(usd_per_million_input=-1),dict(fake=True)]:
    rejects(lambda:h.settings(dict(endpoint=local,model='B',capabilities=bad)))
assert {x['locality'] for x in h.inventory()}=={'external','local'}
print('L03 capabilities passed')


pair=dict(endpoint=local,model='B',check_with=external)
rejects(lambda:h.settings(dict(pair,routes={'unknown':'reviewer'})))
h.settings(pair)
old=h.pair()['binding']
assert send(op='revoke',endpoint=external)['ok']
assert not h.pair() and not any(x['remote'] for x in h.inventory())
rejects(lambda:h.call('infer',binding=old,index=1,operation='chat'))
h.settings(dict(endpoint=external,model='R',remote=True))
h.settings(pair)
print('L04 revocation passed')


import tkinter as tk
from tkinter import ttk
from desktop import Desktop
window=tk.Tk()
window.withdraw()
try:
    ui=Desktop(window,c.send,out/'profile')
    ui.settings()
    for _ in range(25):
        window.update()
        window.after(10)
    dialog=next(w for w in window.winfo_children() if isinstance(w,tk.Toplevel))
    saved,review=[w for w in dialog.winfo_children() if isinstance(w,ttk.Combobox)]
    assert len(saved['values'])==4 and review.get()==external
    saved.current(0)
    saved.event_generate('<<ComboboxSelected>>')
    window.update()
    assert review.get()==''
finally:window.destroy()
print('L05 desktop passed')


population=send(op='status')['intelligence']
assert {x['model'] for x in population}=={'B','R'}
assert all(x['operations']==['chat'] and not {'token','secret'}&x.keys() for x in population)
print('L06 resources passed')


from constellation import intelligence
def inspect(value):
    return intelligence.observe('t','megistus.lower_plan',[],population[0],value)
bad=inspect('not json')
good=inspect('{"plan":"x"}')
assert bad['effect']=='contradiction' and good['effect']=='corresponds'
assert intelligence.choose('t',[],{}, {0:bad})['status']=='held'
assert intelligence.choose('t',[],{0:'{"plan":"x"}',1:'not json'},{0:good,1:bad})['target']=='0'
print('L07 bound observation passed')


rates=dict(usd_per_million_input=1,usd_per_million_output=2)
assert intelligence.expense(rates,None) is None
assert intelligence.expense(rates,dict(prompt_tokens=2,completion_tokens=4))==0.00001
with patch('http.client.HTTPConnection',Provider):
    assert h.call('infer',messages=[])['elapsed_ms']>=0
print('L08 measured return passed')


from constellation.application import Conversation
class Structured(Provider):
    answer='invalid'
    def getresponse(self):
        value=self.answer if self.host=='127.0.0.1' else '{"ok":true}'
        r=io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=value))])).encode())
        r.status=200
        r.getheader=lambda k,d:d
        return r
h.settings(dict(pair,routes={'megistus.lower_plan':'adaptive'}))
conv=Conversation(c.app,'test')
conv.occurrence='request'
with patch('http.client.HTTPConnection',Structured),patch('http.client.HTTPSConnection',Structured):
    Provider.calls.clear()
    assert conv.model([], 'megistus.lower_plan','same')=='{"ok":true}'
    assert len(Provider.calls)==2
    assert [e['detail']['ticket'] for e in conv.out if e['status']=='observation']==['same','same']
    Structured.answer='{"local":true}'
    assert conv.model([], 'megistus.lower_plan','second')==Structured.answer
    assert len(Provider.calls)==3
print('L09 conditional continuation passed')


h.settings(pair)
with patch('http.client.HTTPConnection',Provider),patch('http.client.HTTPSConnection',Provider):
    Provider.calls.clear()
    assert send('First question')['text']=='reviewed'
    assert send('Next question')['text']=='reviewed'
    assert [x[0] for x in Provider.calls]==['127.0.0.1','review.invalid']*2
    assert Provider.calls[-1][-1]['messages']==Provider.calls[-2][-1]['messages']
    class Broken(Provider):
        def getresponse(self):raise TimeoutError
    with patch('http.client.HTTPConnection',Broken):
        assert not send('Uncertain')['ok']
        assert len(Provider.calls)==5
print('L10 paired routing passed')


runtimes=send('/runtimes')['runtimes']
assert Path(runtimes['python']).is_file()
with patch.dict(os.environ,{'PATH':'.'}):
    assert set(h.runtimes())-{'csc'}=={'python'}
print('L11 runtimes',sorted(runtimes))


assert not send('/environment')['ok']
h.approve_process=lambda request:True
result=send('/environment')
assert result['ok'],result
interpreter=Path(result['interpreter'])
assert interpreter.is_file() and interpreter.is_relative_to(h.exports)
assert send('/environment')['interpreter']==str(interpreter)
print('L12 managed runtime passed')


import zipfile
wheel=out/'loom_demo-1.0-py3-none-any.whl'
with zipfile.ZipFile(wheel,'w') as z:
    z.writestr('loom_demo.py','number=17')
    z.writestr('loom_demo-1.0.dist-info/WHEEL','Wheel-Version: 1.0\nGenerator: loom\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
    z.writestr('loom_demo-1.0.dist-info/METADATA','Metadata-Version: 2.1\nName: loom-demo\nVersion: 1.0\n')
    z.writestr('loom_demo-1.0.dist-info/RECORD','')
assert not send('/install-wheels',attachments=[str(out/'bad.txt')])['ok']
installed=send('/install-wheels',attachments=[str(wheel)])
assert installed['ok'],installed
assert subprocess.check_output([interpreter,'-I','-B','-c','import loom_demo; print(loom_demo.number)']).strip()==b'17'
print('L13 offline installation passed')


if 'csc' in runtimes:
    assert Path(runtimes['csc']).is_file()
    assert b'Compiler' in subprocess.check_output([runtimes['csc'],'/help'])
print('L14 compiler probe passed')


assert send('/python import loom_demo; print(loom_demo.number)')['text'].strip()=='17'
other=send('/python import importlib.util; print(importlib.util.find_spec("loom_demo"))',thread='other')
assert other['text'].strip()=='None',other
h.approve_process=lambda request:False
assert not send('/python print(4)')['ok']
h.approve_process=lambda request:True
print('L15 dependency isolation passed')
