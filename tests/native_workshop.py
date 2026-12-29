"""Controlled inference boundaries on the native Workshop rail. No construction."""
from pathlib import Path
import sys, json, queue, uuid

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root if (root / 'loom.py').exists() else Path('LoomDesktop').resolve()))
from loom import Channel

out = Path(sys.argv[1]).resolve()
c = Channel(out)
actual = c.app.call
requests = []
premise = 'Create a utility that calculates the total for my order.'
question = 'Should tax be included?'

def transport(kind, **kw):
    if kind != 'infer':
        return actual(kind, **kw)
    last = kw['messages'][-1]['content']
    if last == premise:
        assert 'workshop' in kw['messages'][0]['content'].lower(), 'No Workshop route offered'
        return dict(text='{"commission":"workshop"}')
    if last == 'Hello':
        return dict(text='Hello there')
    payload = json.loads(last)
    assert payload['operator'] == 'daedalus.construct' and payload['selection']['decision'] == 'dispatch'
    assert payload['contract'] and payload['procedure'] and payload['rules']
    requests.append(payload)
    answer = dict(ticket=payload['ticket'], value={'question': question}, why='Tax affects the result.', next='ask')
    if len(requests) == 3:
        answer['ticket'] = requests[0]['ticket']
    return dict(text=json.dumps(answer))

def send(text):
    q = queue.Queue()
    c.send(dict(id=uuid.uuid4().hex, text=text), q.put)
    return q.get(timeout=25)

c.app.call = transport
assert send('Hello')['text'] == 'Hello there'
first = send(premise)
assert first['ok'] and first['text'] == question, first
assert requests[0]['inputs']['premise'] == premise
assert not send('/build')['ok']
assert not send('/approve ' + 'a' * 64)['ok']
second = send('/answer Include tax')
assert second['ok'] and second['text'] == question, second
carried = json.loads(requests[1]['inputs']['premise'])
assert carried['ticket'] == requests[0]['ticket'] and carried['owner_answer'] == 'Include tax'
assert not send('/workshop A new project')['ok']
assert len(requests) == 3
print('PASS natural route, ordinary chat, native question and return, mismatched ticket and no build')
