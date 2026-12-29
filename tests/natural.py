"""Controlled proposal, actual source, compiler, desktop channel and independent reader."""
import json, os, queue, subprocess, sys, uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

out = Path(sys.argv[1]).resolve()
channel = Channel(out / 'profile')
approvals = []
channel.host.approve_process = lambda req: approvals.append(req) or False


def ask(text, thread='first', project='alpha', **kwargs):
    q = queue.Queue()
    channel.send(dict(id=uuid.uuid4().hex, op='input', project=project, thread=thread,
                      text=text, **kwargs), q.put)
    return q.get(timeout=100)


number = int(uuid.uuid4().hex[:5], 16)
source = f'print({number} * 3)'
request = 'Make a Windows program from this please.\n```python\n' + source + '\n```'
with patch.object(Conversation, 'model', return_value='{"deliver":"exe"}') as model:
    denied = ask(request)
    assert not denied['ok'] and len(approvals) == 1, denied
    assert 'deliver' in model.call_args.args[0][0]['content']
    channel.host.approve_process = lambda req: Path(req['argv'][0]).name.lower() == 'csc.exe'
    result = ask(request)
    assert result['ok'], result
    assert subprocess.check_output([result['artifact']['path']], cwd=out, timeout=60).strip() == str(number * 3).encode()
    model.return_value = '{"deliver":"exe","source":"print(999)"}'
    assert not ask(request)['ok']
    page = out / 'page.html'
    page.write_bytes(b'<p>original</p>')
    model.return_value = '{"deliver":"preview"}'
    view = ask('Let me see this page.', attachments=[str(page)])
    assert Path(view['artifact']['path']).read_bytes() == page.read_bytes()
    def replace(*args):
        page.write_bytes(b'changed')
        return '{"deliver":"preview"}'
    model.side_effect = replace
    assert not ask('Open it.', attachments=[str(page)])['ok']
    model.side_effect = None
    model.return_value = 'ordinary answer'
    assert ask('/agent-tools project-on')['ok']
    ask('What is available?', 'second')
    assert model.call_args.args[1] == 'loomgen.proposal'
    ask('What is available?', 'second', 'beta')
    assert model.call_args.args[1] == 'chat'
    assert ask('/agent-tools off', 'private')['ok']
    ask('What is available?', 'private')
    assert model.call_args.args[1] == 'chat'
    assert ask('/agent-tools project-off')['ok']
    ask('What is available?', 'second')
    assert model.call_args.args[1] == 'chat'
print('Natural delivery, refusal, stale input, substitution, inheritance and revocation passed')
