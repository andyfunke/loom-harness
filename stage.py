"""Build-time materialization. No network at startup."""
from pathlib import Path
import argparse, hashlib,json,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parent
PIN='067a809e9c0c0f7eceb391f26cf2ffb3ccec5912'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage(source,package):
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=PIN:raise ValueError('Incorrect payload base')
    if subprocess.check_output(['git','-C',str(source),'status','--porcelain','--','skills','recovery/engine_adapter.py']):raise ValueError('Changed payload sources')
    dest=ROOT/'constellation'
    skill=dest/'skills/chiron-constellation'
    for f in subprocess.check_output(['git','-C',str(source),'ls-files','skills','recovery/engine_adapter.py'],text=True).splitlines():
        target=dest/f
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/f,target)
    lock=json.loads((skill/'references/constellation-lock.json').read_bytes())['skills']
    for m in lock.values():
        for row in m['files'].values():
            src=package/row['path']
            if sha(src)!=row['sha256']:raise ValueError(row['path'])
            target=dest/'package'/row['path']
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,target)
    sys.path.insert(0,str(skill/'scripts'))
    import importlib
    dispatch=importlib.import_module('dispatch')
    assert dispatch.verify(dest/'package')==lock
    print('Verified',len(lock),'modules',PIN)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('package',type=Path)
    a=p.parse_args()
    stage(a.source,a.package)
