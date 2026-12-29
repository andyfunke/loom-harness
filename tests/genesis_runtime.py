"""Headless Genesis boundary controls. No subprocess or generated software runs here."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constellation import genesis_runtime as runtime

def refused(fn):
    try:
        fn()
    except (PermissionError, ValueError, FileNotFoundError):
        return
    raise AssertionError('Expected refusal')

root = Path(sys.argv[1]).resolve()
work = root / 'LoomControl'
inbox = work / 'inbox'
inbox.mkdir(parents=True)
ticket = 'a' * 32
spec = work.with_suffix('.md')
spec.write_bytes(b'approved')
revision = hashlib.sha256(spec.read_bytes()).hexdigest()
frame = dict(ticket=ticket, phase='execute', operator='hecate.enumerate', revision=revision)
request = inbox / (ticket + '.json')
answer = request.with_suffix('.answer')
def write(value):
    request.write_text(json.dumps(value))
seen = []
def respond(directory, data):
    assert directory == work
    seen.append(data)
    return {'title': 'control'}
host = SimpleNamespace(check=lambda: None)
def serve():
    runtime.serve(host, work, ticket, revision, respond)
write(dict(frame, ticket='b' * 32))
refused(serve)
write(dict(frame, revision='changed'))
refused(serve)
write(dict(frame, operator='examiner.independent'))
refused(serve)
assert not seen and not answer.exists()
write(frame)
serve()
assert json.loads(answer.read_bytes()) == {'ticket': ticket, 'value': {'title': 'control'}}
refused(serve)
assert seen == [frame]
refused(lambda:runtime.serve(host, work, '../outside', revision, respond))
refused(lambda:runtime.delivery(work))
print('PASS stale, swapped, duplicate, missing examiner, missing delivery and valid scoped ticket controls')
