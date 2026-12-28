import subprocess,sys,hashlib,os
from pathlib import Path
setup=Path(sys.argv[1]).resolve()
root=Path(sys.argv[2]).resolve()
assert not root.exists()
def run(action,ok=True):
 r=subprocess.run([setup,'--'+action,root],timeout=100)
 print(action,r.returncode,flush=True)
 assert (r.returncode==0)==ok
run('extract')
p=root/'loom.py'
orig=p.read_bytes()
guard=root/'keep.txt';guard.write_text('user')
p.write_bytes(b'corrupt')
run('extract',False)
run('repair')
assert p.read_bytes()==orig and guard.read_text()=='user'
run('extract')
run('uninstall',False)
assert p.exists() and guard.exists()
guard.unlink()
run('uninstall')
assert not root.exists()
print('verified')
