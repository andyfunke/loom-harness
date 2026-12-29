"""Transport controls using real ticket files. No generated code execution."""
import json, sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constellation import construction, genesis_runtime as runtime
from constellation.factory import sha, write_json

work = Path(sys.argv[1]).resolve() / 'LoomChecks'
(work / 'inbox').mkdir(parents=True)
spec = work.with_suffix('.md')
spec.write_bytes(b'approved')
revision = sha(spec.read_bytes())
source = work / 'own/Count/count.py'
source.parent.mkdir(parents=True)
source.write_bytes(b'old')
root = construction.native_root(work)
file = root + '/own/Count/count.py'
owner = dict(sha=sha(source.read_bytes()), scope='card:Count')
rows = [{'status':'red','feature':'Count','test':'test_empty'}]


def ref(data):
    raw = json.dumps(data).encode()
    p = work / 'refs' / sha(raw)
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(raw)
    return dict(sha256=p.name, path=str(p))


def exchange(op, sequence, value, expire=False):
    ticket = f'{sequence:032x}'
    frame = dict(job='Healing', operator=op, phase='execute', revision=revision,
                 ticket=ticket, scope=owner['scope'], address='Healing/card:Count/01',
                 modules={'Count':'count.py'}, slice=ref('Count'), inputs={}, procedure=ref('instructions')['path'])
    if op == 'horus.flash':
        frame.update(offenders=ref(rows), attempts=ref([]))
    else:
        frame.update(survivor=ref(dict(rows=rows)))
    write_json(work/'run.json', dict(active={ticket:frame}, owned={file:owner}))
    write_json(work/'inbox'/(ticket+'.json'), frame)
    def model(messages, operation, identity, **kw):
        assert operation == op and identity == ticket
        packet = json.loads(messages[-1]['content'])
        assert packet['offenders'] == rows if op == 'horus.flash' else packet['survivor']['rows'] == rows
        if expire:
            write_json(work/'run.json', dict(active={}, owned={file:owner}))
        return json.dumps(dict(ticket=ticket, value=value))
    runtime.serve(SimpleNamespace(check=lambda:None),work,ticket,revision,
                  lambda w,f:construction.respond(SimpleNamespace(model=model),'guide',w,f))
    return runtime.read(work/'inbox'/(ticket+'.answer'))['value']


ruling = dict(cause='Regression (Direct)', owner='Count', why='Output differs')
assert exchange('ariadne.audit', 1, ruling)['cause'] == ruling['cause']
reply = exchange('horus.flash', 2, {'count.py':'replacement'})
target, staged = next(iter(reply['files'].items()))
assert target == file and (work / staged.removeprefix(root+'/')).read_text() == 'replacement'
assert source.read_bytes() == b'old'
for i, candidate in enumerate([{'other.py':'x'}, {'../tests.py':'x'}, {'count.py':''}],3):
    try:
        exchange('horus.flash', i, candidate)
    except ValueError:
        continue
    raise AssertionError('Invalid repair accepted')
for op, value, expire in [
        ('ariadne.audit', dict(ruling, decision='accept'), False),
        ('ariadne.audit', ruling, True), ('horus.flash', {'count.py':'x'}, True)]:
    i += 1
    try:
        exchange(op, i, value, expire)
    except ValueError:
        assert not (work / 'inbox' / f'{i:032x}.answer').exists()
    else:
        raise AssertionError('Invalid or expired healing request accepted')
owner['engine'] = True
try:
    exchange('horus.flash', 10, {'count.py':'x'})
except ValueError:
    pass
else:
    raise AssertionError('Engine output writable')
print('PASS survivor ruling, scoped staging, untouched original, invalid candidate and engine guards')
