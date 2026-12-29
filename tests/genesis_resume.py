from pathlib import Path
from types import SimpleNamespace
import json, sys, hashlib
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from constellation import genesis_runtime as runtime
root=Path(sys.argv[1]).resolve()
name='Loom'+'3'*32
work=root/name
work.mkdir(parents=True)
spec=work.with_suffix('.md')
spec.write_bytes(b'authorized')
revision=hashlib.sha256(spec.read_bytes()).hexdigest()
row=dict(operator='examiner.independent',phase='execute',revision=revision,run=name)
ticket='8'*32
state=dict(identity=dict(authority=revision,execution=name),started=True,complete=False,
           active={ticket:row},deferred={},accepted={'one':{}})
def store():
    (work/'run.json').write_text(json.dumps(state))
def check():
    store()
    return runtime.checkpoint(work)
def reject():
    try:check()
    except (ValueError,PermissionError):return
    raise AssertionError('Unsafe resume')
assert check()['tickets']==[ticket]
row['operator']='megistus.gates'
assert check()['tickets']==[ticket]
row['operator']='megistus.lower_code'
reject()
row['operator']='examiner.independent'
state['complete']=True
reject()
state['complete']=False
spec.write_bytes(b'changed')
reject()
spec.write_bytes(b'authorized')
state['deferred']={'other':{'active':{'writer':{'operator':'horus.flash'}}}}
reject()
state['deferred']={}
(work/'delivery').mkdir()
reject()
print('PASS native read-only boundary, changed bytes, uncertain writer and existing delivery')
