"""Native SpecGen and owner continuation with a controlled transport."""
import json
from pathlib import Path
import sys
import threading

root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from constellation.factory import Factory

bundle = root / 'constellation'
factory = Factory(dict(package=bundle / 'package', skill=bundle / 'skills/chiron-constellation',
                       data_root=sys.argv[1]))
first = 'daedalus.construct'
requests = []
grant_thread = threading.get_ident()


def question(folder, request):
    assert threading.get_ident() == grant_thread, 'Lost inference grant'
    assert request['operator'] == first
    assert request['selection']['ticket'] == request['ticket']
    assert all(Path(request[k]).read_bytes() for k in ('procedure', 'rules'))
    assert request['contract']
    requests.append(request)
    return dict(ticket=request['ticket'], next='ask', value={'question': 'Which unit?'},
                why='A unit is needed for the requested measurement.')


one = factory.workshop('Measure lengths.', first, question)
result = json.loads((one / 'result.json').read_bytes())
assert result['workshop'] == 'ask' and result['build'] is False and result['audit']['exchanges']
two = factory.workshop('Meters', first, question, answer_to=one)
assert one != two and two.parent == factory.root.resolve()
carried = json.loads(requests[1]['inputs']['premise'])
assert carried['owner_answer'] == 'Meters' and carried['ticket'] == requests[0]['ticket']
for args, kwargs in [(('janus.compare',), {}), ((first,), {'answer_to': one.parent}),
                     (('janus.compare',), {'consultation': {}})]:
    try:
        factory.workshop('New request', *args, question, **kwargs)
    except ValueError:
        continue
    raise AssertionError('Unauthorized intake')
assert len(requests) == 2
print('PASS native Workshop, audit, isolated owner continuation, intake guards')
