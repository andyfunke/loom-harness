"""Controlled model transport, real admitted crossings, owned source and tests."""
import json, sys, threading, uuid
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from loom import Channel
from constellation.factory import Recipient, sha, write_json, verify_emission

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
emitted = out / 'emission.py'
expected = b'x = 2\n'
emitted.write_bytes(expected.replace(b'\n', b'\r\n') if sys.platform == 'win32' else expected)
verify_emission(emitted, sha(expected))
assert emitted.read_bytes() == expected
emitted.write_bytes(b'x = 3\n')
try:
    verify_emission(emitted, sha(expected))
except ValueError as error:
    assert 'digest mismatch' in str(error)
else:
    raise AssertionError('Accepted altered CodeGen bytes')
channel = Channel(out)
host = channel.host
host.ctx.id = 'probe'
host.ctx.stop = threading.Event()
host.ctx.files = set()
host.ctx.stream = False
factory = channel.app.factory()
spec = Path(__file__).with_name('double.jacquard.md').read_bytes()
job = factory.root / factory.admit(spec)['execution']
manifest = json.loads((job / 'manifest.json').read_bytes())
first, second = manifest['cards']
calls = []


def controlled(kind, messages, op, ticket):
    assert kind == 'model' and op == 'megistus.lower_code'
    calls.append(json.loads(messages[-1]['content']))
    return json.dumps({'review.txt': 'Unexamined'})


recipient = Recipient(factory, job, manifest, controlled)
state = dict(owned={}, born={})
features = {first: dict(path='double.py'), second: dict(path='review.txt')}
recipient.engine = SimpleNamespace(lock=threading.RLock(), state=state,
                                   feature=lambda scope: (features[scope[5:]], []))


def own(card, kind, name, raw):
    file = job / kind / sha(card.encode()) / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(raw)
    state['owned'][str(file)] = dict(scope='card:' + card, sha=sha(raw),
                                    operator='megistus.testgen' if kind == 'tests' else 'megistus.lower_code')
    return file


for card in (first, second):
    test = own(card, 'tests', 'test_case.py', b'raise AssertionError()')
    state['born']['card:' + card] = dict(files=[str(test)], open=[], revision=manifest['authority'])
write_json(job / 'plans' / sha(second.encode()), {'action': 'inspect inputs'})
hidden = uuid.uuid4().hex
own(first, 'source', 'private.py', hidden.encode())
raw = ('raise RuntimeError()\r\n# ' + uuid.uuid4().hex).encode()
source = own(first, 'source', 'double.py', raw)


def perform(op='megistus.lower_code', card=second):
    frame = dict(ticket=uuid.uuid4().hex, scope='card:' + card, revision=manifest['authority'],
                 doctrine=[], reply_contract=dict(instruction='Review the supplied source.'))
    return recipient.perform(op, 'trismegistus', frame, {})


def rejects():
    before = len(calls)
    try:
        perform()
    except (ValueError, PermissionError, FileNotFoundError):
        assert len(calls) == before
        return
    raise AssertionError('An invalid dependency reached the model')


perform()
assert hidden not in json.dumps(calls)
assert calls[-1]['prerequisites'] == {first: {'name': 'double.py', 'sha256': sha(raw), 'content': raw.decode()}}
for op in ('horus.epoch_join', 'horus.epoch_qualify'):
    result = perform(op, first)
    assert result['module'] == sha(raw) and result['tests'] and 'syntax' in result['scope']
source.write_bytes(b'changed')
rejects()
source.unlink()
rejects()
for broken in (b'"empty stub"\n', b'def broken(:'):
    source = own(first, 'source', 'double.py', broken)
    rejects()
source = own(first, 'source', 'double.py', raw)
state['owned'][str(source)]['scope'] = 'card:' + second
rejects()
state['owned'][str(source)]['scope'] = 'card:' + first
test.write_bytes(b'changed')
rejects()
print('PASS controlled recipient, direct owned bytes, syntax-only join, missing, tampered and unrelated files')
