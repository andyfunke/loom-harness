"""Run with a fresh scratch folder. Exercise a new wheel through the actual channel."""
import os, queue, shutil, subprocess, sys, uuid, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel

out = Path(sys.argv[1]).resolve()
channel = Channel(out / 'profile')
channel.host.approve_process = lambda req: Path(req['argv'][0]).name.lower() in ('python.exe', 'csc.exe')


def send(text, **kwargs):
    q = queue.Queue()
    channel.send(dict(id=uuid.uuid4().hex, op='input', text=text, **kwargs), q.put)
    return q.get(timeout=120)


name = 'pkg_' + uuid.uuid4().hex[:10]
wheel = out / (name + '-1.0-py3-none-any.whl')
info = name + '-1.0.dist-info/'
with zipfile.ZipFile(wheel, 'w') as z:
    z.writestr(name + '/__init__.py', 'from pathlib import Path\nvalue=Path(__file__).with_name("sample.bin").read_bytes()[0]')
    z.writestr(name + '/sample.bin', bytes([53]))
    z.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
    z.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: ' + name + '\nVersion: 1.0\n')
    z.writestr(info + 'RECORD', '')
installed = send('/install-wheels', attachments=[str(wheel)])
assert installed['ok'], installed
source = 'import ' + name + '; print(' + name + '.value)'
assert send('/python ' + source)['text'].strip() == '53'
result = send('/exe ' + source)
assert result['ok'], result
dest = out / 'recipient'
dest.mkdir()
program = shutil.copy(result['artifact']['path'], dest)
clean = {k:v for k,v in os.environ.items() if k.upper() in ('WINDIR','SYSTEMROOT','TEMP','TMP')}
assert subprocess.check_output([program], cwd=dest, env=clean, timeout=60).strip() == b'53'
cached, = (out / 'profile').rglob(wheel.name)
cached.write_bytes(b'changed')
bad = send('/exe ' + source)
assert not bad['ok'] and 'Changed wheel' in bad['text'], bad
print('Relocated package and binary resource returned 53. Changed wheel refused.')
