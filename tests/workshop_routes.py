"""Controlled recipients, actual Loom grants, native Workshop tickets and selection."""
import json, os, queue, sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from desktop import review_settings

os.environ.pop('LOOM_ENDPOINT', None)
c = Channel(Path(sys.argv[1]).resolve())
host = c.host
external = 'https://review.invalid/v1'
host.settings(dict(endpoint=external, model='reviewer', remote=True))
local = dict(endpoint='http://127.0.0.1:1234/v1', model='primary', check_with=external)
pair = review_settings(['workshop'], '', '', {})['routes']
assert set(pair) == {'daedalus.construct', 'janus.compare', 'hecate.sentences',
                     'megistus.rules', 'megistus.cases'}
assert set(pair.values()) == {'adaptive'}
original = c.app.call
calls = []


def controlled(kind, **kw):
    if kind != 'infer':
        return original(kind, **kw)
    request = json.loads(kw['messages'][-1]['content'])
    index = kw.get('index')
    calls.append(index)
    if index is not None:
        assert kw['operation'] == request['operator'] and kw['ticket'] == request['ticket']
        assert kw['binding'] == host.pair()['binding']
    if revoke:
        host.settings(dict(local, routes={'chat': 'compare'}))
    ticket = request['ticket']
    if index != 1 and stale:
        ticket = 'other-ticket'
    value = {'question': 'Which currency?'} if index == 1 or valid else {'other': True}
    answer = dict(ticket=ticket, value=value, why='Currency is unspecified', next='ask')
    return dict(text=json.dumps(answer), elapsed_ms=2)


def run(routes, expected, ok, *, good=False, wrong=False, cancel=False):
    global valid, stale, revoke
    valid, stale, revoke = good, wrong, cancel
    calls.clear()
    host.settings(dict(local, routes=routes))
    q = queue.Queue()
    c.send(dict(id=uuid.uuid4().hex, text='/workshop Create a budget tool.'), q.put)
    result = q.get(timeout=20)
    assert result['ok'] == ok and calls == expected, (calls, result['text'])
    if ok:
        assert result['text'] == 'Which currency?'


c.app.call = controlled
run(pair, [0], True, good=True)
run(pair, [0, 1], True)
run(pair, [0, 1], True, good=True, wrong=True)
run(pair, [0], False, cancel=True)
run({'chat':'compare'}, [None], False)
run({'daedalus.construct':'local'}, [0], False)
run({'daedalus.construct':'reviewer'}, [1], True)
print('PASS scoped Workshop authority, bounded fallback, stale ticket, revocation and exclusions')
