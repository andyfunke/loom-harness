"""LA19. A moved project rebuilds in a fresh profile under fresh grants."""
import hashlib, io, json, os, queue, shutil, subprocess, sys, uuid, zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

out = Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT', None)
channel = Channel(out / 'a')


def send(text, path=None, ok=True, thread='main'):
    q = queue.Queue()
    channel.send(dict(op='input', id=uuid.uuid4().hex, thread=thread, text=text,
                      attachments=[str(path)] if path else []), q.put)
    reply = q.get(timeout=120)
    assert reply['ok'] == ok, (text, reply['text'])
    return reply


def compile_and_check():
    channel.host.approve_process = lambda req: Path(req['argv'][0]).name.lower() == 'csc.exe'
    program = send('/exe')['artifact']['path']
    actual = subprocess.check_output([program], cwd=out, timeout=60)
    assert int(actual) == number * 3


number = uuid.uuid4().int
private = uuid.uuid4().hex
note = uuid.uuid4().hex
source = f'print({number} * 3)'
send('/agent-tools project-on')
send('/agent-tools on')
send('/source ' + private)
send('/source ' + note)
item = send('/save note.txt')['artifact']
revision = send('/source ' + source)['revision']
send('/project-export nonexistent.bin', ok=False)
single = send('/project-export')['artifact']
export = send('/project-export ' + item['name'])
archive = export['artifact']
moved = out / 'renamed.zip'
shutil.copyfile(archive['path'], moved)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(moved) == archive['sha256'] and archive['sha256'] in export['text']
with zipfile.ZipFile(moved) as z:
    assert set(z.namelist()) == {'manifest.json', 'source.txt', 'artifact.bin'}
    parts = {name:z.read(name) for name in z.namelist()}
    assert parts['source.txt'] == source.encode() and parts['artifact.bin'] == note.encode()
    assert private.encode() not in b''.join(parts.values())
Path(item['path']).write_bytes(b'substituted')
send('/project-export ' + item['name'], ok=False)
compile_and_check()
channel.close()

channel = Channel(out / 'b')
restore = '/project-restore ' + sha(moved)
send('/project-restore', moved, ok=False)
send('/project-restore ' + '0'*64, moved, ok=False)
for change in ({'source.txt':b'wrong'}, {'artifact.bin':b'wrong'}, {'../other':b'x'},
               {'manifest.json':json.dumps(dict(json.loads(parts['manifest.json']), approved=True)).encode()}):
    bad = out / 'changed.zip'
    with zipfile.ZipFile(bad, 'w') as z:
        for name, data in (parts | change).items():
            z.writestr(name, data)
    send('/project-restore ' + sha(bad), bad, ok=False)
    state = send('/history')
    assert not state['messages'] and not state['artifacts']
assert not list((out / 'b/exports').rglob('*'))
restored = send(restore, moved)
assert restored['revision'] != revision and restored['project_revision'] == revision
copy = Path(restored['artifact']['path'])
assert copy.is_relative_to(out / 'b/exports') and copy.read_bytes() == note.encode()
send(restore, moved, ok=False)
assert [m['content'] for m in send('/history')['messages']] == [source]
send('/exe', ok=False)
compile_and_check()
with patch.object(Conversation, 'model', return_value='ok') as model:
    send('Hello')
    assert model.call_args.args[1] == 'chat'
assert not send('/project-restore ' + single['sha256'], single['path'], thread='single')['artifacts']
channel.close()
print('LA19 moved archive, source and file, tamper refusal, fresh grants and rebuild passed')
