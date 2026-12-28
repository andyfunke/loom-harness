"""Sequential desktop acceptance tests. Supply a fresh disposable profile directory."""
import sys,os,threading,queue,uuid,json,hashlib,subprocess,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1] if len(sys.argv)==2 else Path(sys.argv[2]).resolve()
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


# Use only a disposable tree. Run the actual installed interpreter with a minimal environment.
import time
def invoke(*argv,**kw):
    subprocess.run(list(map(str,argv)),check=True,timeout=145,**kw)
if len(sys.argv)==2:
    build=out/'build'
    installed=out/'installed'
    invoke(sys.executable,'-B',root/'build.py',build)
    setup=build/'LoomSetup-DEV.exe'
    invoke(setup,'--extract',installed)
    exe=installed/'runtime/python.exe'
    clean={k:v for k,v in os.environ.items() if k.upper() in {'WINDIR','SYSTEMROOT','COMSPEC','TEMP','TMP','SYSTEMDRIVE'}}
    clean['PATH']=str(exe.parent)+';'+clean['SYSTEMROOT']+'\\System32'
    for line in (installed/'FILES.sha256').read_text().splitlines():
        assert hashlib.sha256((installed/line[66:]).read_bytes()).hexdigest()==line[:64]
    invoke(exe,'-B','-I','-X','utf8',Path(__file__).resolve(),out/'isolated',installed,cwd=installed,env=clean)
    invoke(exe,'-B','-X','utf8',root/'tests/check.py',installed,out/'checks',cwd=installed,env=clean)
    print('L30 fresh installation and packaged regression passed',flush=True)
else:
    import tkinter as tk
    import loom
    assert Path(loom.__file__).resolve().parent==Path(sys.argv[2]).resolve()
    assert Path(sys.executable).resolve().parent==Path(sys.argv[2])/'runtime'
    from desktop import Desktop
    window=tk.Tk()
    window.withdraw()
    grants=[]
    def approve(request):
        grants.append(request['argv'])
        return Path(request['argv'][0]).name.lower()=='csc.exe'
    h.approve_process=approve
    try:
        ui=Desktop(window,c.send,h.root)
        def wait():
            for _ in range(6000):
                window.update()
                time.sleep(.015)
                if not ui.pending and not c.threads and not h.active and ui.inbox.empty():return
            raise RuntimeError('Desktop did not settle')
        wait()
        ui.editor.insert('1.0','/exe print(6 * 7)')
        ui.submit()
        wait()
        programs=list(h.exports.rglob('*-program.exe'))
        assert len(programs)==1 and len(grants)==1,ui.box.get('1.0','end')[-400:]
        assert programs[0].name in ui.box.get('1.0','end')
        assert subprocess.check_output([programs[0]],cwd=out,timeout=60).strip()==b'42'
        print('Desktop delivery returned 42',hashlib.sha256(programs[0].read_bytes()).hexdigest(),flush=True)
    finally:window.destroy()
