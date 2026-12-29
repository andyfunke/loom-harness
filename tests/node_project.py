"""LA07. Restore an attached local project with a fresh, integrity-pinned module."""
import base64, hashlib, io, json, os, queue, shutil, sys, tarfile, uuid
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import Channel

out=Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT',None)
c=Channel(out/'p')
source=out/'a'
source.mkdir()
number=uuid.uuid4().int % 1000000
name='pkg'+uuid.uuid4().hex[:6]
archive=source/'local.tgz'
hook={'postinstall':'node -e "process.exit(9)"'}
with tarfile.open(archive,'w:gz') as t:
    for path,data in [('index.js',f'module.exports={number}'),
                      ('package.json',json.dumps(dict(name=name,version='1.0.0',scripts=hook)))]:
        b=data.encode()
        member=tarfile.TarInfo('package/'+path)
        member.size=len(b)
        t.addfile(member,io.BytesIO(b))
raw=archive.read_bytes()
integrity='sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()
dep='file:'+archive.name
manifest=dict(name='client',version='1.0.0',dependencies={name:dep})
lock=dict(name='client',version='1.0.0',lockfileVersion=3,packages={
    '':manifest,'node_modules/'+name:dict(version='1.0.0',resolved=dep,integrity=integrity,hasInstallScript=True)})
(source/'package.json').write_text(json.dumps(dict(manifest,scripts=hook)))
(source/'package-lock.json').write_text(json.dumps(lock))
(source/'smoke.js').write_text(f'console.log(require("{name}")+1)')
(source/'typed.cts').write_text(f'const n: number = require("{name}");console.log(n+1)')
requests=[]
def send(entry='smoke.js'):
    q=queue.Queue()
    c.send(dict(op='input',id=uuid.uuid4().hex,text='/node '+entry,
                attachments=[str(p) for p in source.iterdir()]),q.put)
    return q.get(timeout=90)
def approve(req):
    requests.append(req)
    return Path(req['argv'][0]).name.lower()=='node.exe'

c.host.approve_process=approve
first=send()
assert first['ok'] and first['text'].strip()==str(number+1),first
assert len(requests)==2 and {'--offline','--ignore-scripts'}<=set(requests[0]['argv'])
assert requests[0]['cwd']==requests[1]['cwd'] and requests[1]['argv'][-1].endswith('smoke.js')
assert first['lifecycle_scripts'] is False
prior=Path(requests[0]['cwd'])
source=Path(shutil.copytree(source,out/'moved'))
again=send()
assert again['ok'] and again['text']==first['text'] and requests[-1]['cwd']!=str(prior),again
typed=send('typed.cts')
assert typed['ok'] and typed['text']==first['text'],typed
print('LA07 approved JS, TS and restored relocation passed')
requests.clear()
archive=source/'local.tgz'
archive.write_bytes(raw+b'changed')
assert not send()['ok'] and not requests
archive.write_bytes(raw)
assert not send('../smoke.js')['ok'] and not requests
lock['packages']['']['dependencies'][name]='file:other.tgz'
(source/'package-lock.json').write_text(json.dumps(lock))
assert not send()['ok'] and not requests
lock['packages']['']['dependencies'][name]=dep
(source/'package-lock.json').write_text(json.dumps(lock))
c.host.approve_process=lambda req:requests.append(req) or False
assert not send()['ok'] and len(requests)==1
assert (prior/'local.tgz').read_bytes()==raw
print('LA07 tamper, mismatched lock, traversal, denial and prior project controls passed')
c.close()
