"""Offline Windows x64 developer build. Output stays separate from delivery."""
from pathlib import Path
import hashlib,shutil,sys,os,subprocess,zipfile,json
base=Path(__file__).resolve().parent
temp=Path(sys.argv[1]).resolve()
temp.mkdir(parents=True,exist_ok=False)
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def compile_cs(src,output,*opts):
    subprocess.run([str(csc),'/nologo','/target:winexe','/platform:x64','/optimize+','/out:'+str(output),'/reference:System.Windows.Forms.dll',*opts,str(base/src)],check=True)
def hashed(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def include(p):return p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc'
exe=temp/'Loom.exe'
compile_cs('Launcher.cs',exe)
contents={'Loom.exe':exe}
for name in ('loom.py','substrate.py','desktop.py','extensions.py','README.md'):
    contents[name]=base/name
for name in ('constellation','addenda'):
    for p in (base/name).rglob('*'):
        if include(p):contents[p.relative_to(base).as_posix()]=p
runtime=Path(sys.base_prefix)
for p in runtime.iterdir():
    if p.is_file() and (p.suffix=='.dll' or p.name in ('LICENSE.txt','python.exe','pythonw.exe')):contents['runtime/'+p.name]=p
for name in ('DLLs','tcl','Lib'):
    for folder,dirs,files in os.walk(runtime/name):
      dirs[:]=[d for d in dirs if d not in {'site-packages','test','tests','ensurepip','idlelib','turtledemo','__pycache__'}]
      for p in (Path(folder)/f for f in files):
        if not include(p) or {'site-packages','test','tests','ensurepip','idlelib','turtledemo'} & set(p.parts):continue
        contents['runtime/'+p.relative_to(runtime).as_posix()]=p
zip_path=temp/'files.zip'
with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    indexes=[]
    for name,p in sorted(contents.items()):
        raw=p.read_bytes()
        indexes.append(hashlib.sha256(raw).hexdigest()+'  '+name)
        z.writestr(zipfile.ZipInfo(name),raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=3)
    z.writestr('FILES.sha256','\n'.join(indexes)+'\n')
setup=temp/'LoomSetup-DEV.exe'
compile_cs('Installer.cs',setup,'/reference:System.IO.Compression.dll','/reference:System.IO.Compression.FileSystem.dll','/reference:Microsoft.CSharp.dll','/resource:'+str(zip_path)+',payload')
receipt=dict(installer=hashed(setup),status='UNQUALIFIED',runtime=sys.version,files=len(contents),python=hashed(runtime/'python.exe'),compiler=hashed(csc),source={p.name:hashed(p) for p in base.iterdir() if p.is_file()})
(temp/'build.json').write_text(json.dumps(receipt,indent=2))
print(receipt['installer'],len(contents),setup.stat().st_size)
