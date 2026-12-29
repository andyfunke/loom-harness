"""No external calls. Exercise the production examiner's disclosure boundary."""
from pathlib import Path
import hashlib
import json
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate import Host
from constellation.factory import Factory

root = Path(sys.argv[1]).resolve()
host = Host(root)
host.ctx.id = 'control'
host.ctx.stop = threading.Event()
Factory(host.call('resource'))
work = root/'test'
ticket = '1'*32
(work/'own/Card').mkdir(parents=True)
(work/'inbox').mkdir()
spec = work.with_suffix('.md')
spec.write_text('Controlled test')
code = work/'own/Card/card.py'
code.write_text('pass')
digest = lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
frame = dict(ticket=ticket,operator='examiner.independent',recipient='independent examiner',
             scope='ROOT',phase='execute',revision=digest(spec),candidate={'Card/card.py':digest(code)})
def save():
    (work/'inbox'/(ticket+'.json')).write_text(json.dumps(frame))
def reject():
    try:
        host.examine_genesis(work,frame)
    except (ValueError,PermissionError):
        return
    raise AssertionError('Examiner must refuse')
save()
reject()
calls = []
def deny(packet):
    calls.append(packet)
    return False
host.approve_examiner = deny
reject()
assert len(calls)==1 and calls[0]['ticket']==ticket
code.write_text('changed')
reject()
assert len(calls)==1
code.write_text('pass')
def mutate(packet):
    calls.append(packet)
    code.write_text('changed')
    return True
host.approve_examiner=mutate
reject()
assert len(calls)==2 and not list((work/'inbox').glob('*.luna'))
code.write_text('pass')
(work/'inbox'/(ticket+'.answer')).write_text('{}')
reject()
assert len(calls)==2
print('PASS no grant, denial, changed candidate before and after consent, answered ticket')
