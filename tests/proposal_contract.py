"""LA10. Preserve malformed-proposal refusal and avoid unsolicited construction."""
from pathlib import Path
import json
import sys
import queue
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation
from constellation import drafting

channel = Channel(Path(sys.argv[1]))
tool = 'orchard-current-' + uuid.uuid4().hex[:8]


def ask(text):
    q = queue.Queue()
    channel.send(dict(id=uuid.uuid4().hex, op='input', text=text), q.put)
    return q.get(timeout=10)


assert ask('/agent-tools on')['ok']
with patch('constellation.environment.tools', return_value={tool: 'inert'}), \
        patch('constellation.environment.invoke') as invoke, \
        patch.object(Conversation, 'model', return_value='{"commission":"workshop"}'), \
        patch.object(drafting, 'commission', return_value=dict(ok=True, text='draft')) as start:
    result = ask('What is the latest gauge reading?')
    assert not start.called and not result['ok'] and '?' in result['text']
    assert ask('Build a software utility for me')['text'] == 'draft'
    start.assert_called_once()
    invoke.assert_not_called()

# Exercise the actual proposal validator with an observed incomplete response.
real = channel.app.call
prompts = []


def call(op, **kwargs):
    if op == 'infer':
        prompts.append(kwargs['messages'][0]['content'])
        return dict(text=json.dumps(dict(tool=tool)))
    return real(op, **kwargs)


channel.app.call = call
with patch('constellation.environment.tools', return_value={tool: 'inert'}), \
        patch('constellation.environment.invoke') as invoke:
    assert not ask('Show the current orchard reading')['ok']
    assert len(prompts) == 1 and '"arguments":[]' in prompts[0]
    invoke.assert_not_called()
channel.close()
print('LA10 default operand contract, malformed reply, clarification and ordinary Workshop passed')
