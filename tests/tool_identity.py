"""Inert LA10 regression. The launch boundary is intercepted in every case."""
import hashlib, json, os, queue, sys, uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

folder = Path(sys.argv[1]).resolve()
channel = Channel(folder / 'profile')
name = 'tool' + uuid.uuid4().hex
tool = folder / (name + '.exe')
original = os.urandom(64)
expected = hashlib.sha256(original).hexdigest()
request = json.dumps(dict(tool=name, arguments=['read']))

def ask(text):
    replies = queue.Queue()
    channel.send(dict(id=uuid.uuid4().hex, op='input', text=text), replies.put)
    return replies.get(timeout=20)

def check(stage):
    tool.write_bytes(original)
    grants = []

    def change():
        before = tool.stat()
        if stage.endswith('replace'):
            other = folder / 'next'
            other.write_bytes(os.urandom(len(original)))
            other.replace(tool)
        else:
            tool.write_bytes(os.urandom(len(original)) if stage.startswith('approval') else b'changed')
        if stage != 'selection-edit':
            os.utime(tool, ns=(before.st_atime_ns, before.st_mtime_ns))

    def model(messages, *args, **kwargs):
        prompt = json.dumps(messages)
        assert name in prompt and folder.name not in prompt and expected not in prompt
        if stage.startswith('selection'):
            change()
        return request

    def approve(details):
        grants.append(details)
        if stage.startswith('approval'):
            change()
        return stage != 'deny'

    channel.host.approve_process = approve
    with patch.object(Conversation, 'model', side_effect=model) as infer, \
            patch('substrate.launch', side_effect=RuntimeError('Intercepted before launch')) as launch:
        result = ask('Read the current entry')
    assert infer.call_count == 1 and not result['ok'], (stage, result['text'])
    return launch.call_count, grants, result['text']

with patch.dict(os.environ, {'PATH':str(folder)}):
    assert ask('/agent-tools on')['ok']
    cases = {s:check(s) for s in ('unchanged', 'selection-replace', 'selection-edit',
                                  'approval-replace', 'approval-edit', 'deny')}
    assert channel.host.runtimes()[name] == str(tool)
    print({s:(n,len(g),text[:90]) for s,(n,g,text) in cases.items()})
    for s,(n,g,text) in cases.items():
        assert n == int(s == 'unchanged'), s
        assert len(g) == int(not s.startswith('selection')), s
        if g:
            assert g[0]['argv'] == [str(tool), 'read']
            assert g[0]['executable_sha256'] == expected
        if s not in ('unchanged','deny'):
            assert 'changed' in text.lower(), (s, text)
channel.close()
print('PASS inert election, same path, approval, private prompt and refusal controls')
