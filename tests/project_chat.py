"""Controlled model proposals, real persistence, authorization and Windows compiler."""
import os, queue, subprocess, sys, uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

out = Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT', None)
c = Channel(out / 'p')


def send(text, thread='main', project='one', ok=True, **kwargs):
    q = queue.Queue()
    c.send(dict(id=uuid.uuid4().hex, op='input', text=text, project=project,
                thread=thread, **kwargs), q.put)
    r = q.get(timeout=90)
    assert r['ok'] == ok, r['text']
    return r


private, selected = uuid.uuid4().hex, uuid.uuid4().hex
send('/source ' + private)
rev = send('/source ' + selected)['revision']
file = send('/save note.txt')['artifact']
send('/project-open', 'other', ok=False)
send('/project-share unknown', ok=False)
send('/project-share ' + file['name'])
send('/agent-tools project-on')
c = Channel(out / 'p')
send('/project-open', project='two', ok=False)
opened = send('/project-open', 'other')
assert opened['text'] == selected and opened['project_revision'] == rev
assert opened['artifact'] == file and private not in str(send('/history', 'other'))
Path(file['path']).write_bytes(b'changed')
send('/project-open', 'fresh', ok=False)
assert not send('/history', 'fresh')['messages']
send('/project-unshare')
send('/project-open', 'other', ok=False)
assert send('/history', 'other')['messages']  # earlier explicit import remains

with patch.object(Conversation, 'model', return_value='ok') as model:
    for t,p,mode in [('other','one','loomgen.proposal'), ('other','two','chat')]:
        send('Hello', t, p)
        assert model.call_args.args[1] == mode
    send('/agent-tools off', 'other')
    send('Hello', 'other')
    assert model.call_args.args[1] == 'chat'


def regrant(*args, **kwargs):
    send('/agent-tools project-off', 'admin')
    send('/agent-tools project-on', 'admin')
    return '{"tool":"python","arguments":["--version"]}'


attempts = []
c.host.approve_process = lambda req: attempts.append(req) or False
with patch.object(Conversation, 'model', side_effect=regrant):
    held = send('Hello', ok=False)
    assert 'grant changed' in held['text'].lower() and not attempts
send('/agent-tools project-off')
with patch.object(Conversation, 'model', return_value='ok') as model:
    send('Hello')
    assert model.call_args.args[1] == 'chat'

number = uuid.uuid4().int
src = f'print({number})'
prompt = 'Can you make a Windows executable?\n```python\n' + src + '\n```'
answer = '{"build":"python-exe"}'
ordinary = '{"build":123}'
with patch.object(Conversation, 'model', return_value=ordinary) as model:
    assert send('Report the current build as JSON')['text'] == ordinary
    assert send(prompt)['text'] == ordinary
    binary = out / 'binary.py'
    binary.write_bytes(b'\xff\xfe\x00')
    assert send('Inspect metadata', attachments=[str(binary)])['text'] == ordinary
    assert answer not in str(model.call_args.args[0][0]) and not attempts
with patch.object(Conversation, 'model', return_value=answer) as model:
    send(prompt, ok=False)
    assert len(attempts) == 1 and answer in str(model.call_args)
    assert send(prompt + '\n' + prompt)['text'] == answer
    assert len(attempts) == 1
    model.return_value = '{"build":"python-exe","source":"other"}'
    send(prompt, ok=False)
    assert len(attempts) == 1
    c.host.approve_process = lambda req: Path(req['argv'][0]).name.lower() == 'csc.exe'
    model.return_value = answer
    attached = out / 'different.py'
    attached.write_text(src)
    got = send('Package this program', attachments=[str(attached)])
    assert subprocess.check_output([got['artifact']['path']], timeout=60).strip() == str(number).encode()
print('PASS explicit project import, isolation, tamper, opt-out, regrant, approved user-source build')
