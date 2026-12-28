"""Sequential desktop acceptance tests. Supply a fresh disposable profile directory."""
import sys,os,threading,queue,uuid,json,hashlib,subprocess,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from loom import Channel
out=Path(sys.argv[1]).resolve()
os.environ.pop('LOOM_ENDPOINT',None)
c=Channel(out/'profile')
h=c.host
h.ctx.id='fixture'
h.ctx.stop=threading.Event()
h.ctx.stream=False
h.ctx.files=set()
def send(text='',op='input',**kwargs):
    q=queue.Queue()
    c.send(dict(id=uuid.uuid4().hex,op=op,text=text,**kwargs),q.put)
    return q.get(timeout=60)
def rejects(fn):
    try:fn()
    except (ValueError,PermissionError,FileNotFoundError):return
    raise AssertionError('Expected rejection')
local='http://127.0.0.1:1234/v1'
external='https://review.invalid/v1'


import zipfile
from constellation.application import Conversation
h.approve_process=lambda req:True
project=out/'project.zip'
test=b'import unittest,calc\nclass Cases(unittest.TestCase):\n def test_add(self):self.assertEqual(calc.add(2,3),5)\n'
with zipfile.ZipFile(project,'w') as z:
    z.writestr('calc.py','def add(a,b):return a-b')
    z.writestr('test_calc.py',test)
def attempt(name,text):
    with patch.object(Conversation,'model',return_value=json.dumps({name:text})) as ask:
        result=send('/repair-project Fix addition',attachments=[str(project)])
        assert 'a-b' in ask.call_args.args[0][-1]['content']
        return result
assert not attempt('test_calc.py','')['ok']
assert not attempt('calc.py','def add(a,b):return 4')['ok']
result=attempt('calc.py','def add(a,b):return a+b')
assert result['ok'],result['text']
with zipfile.ZipFile(result['artifact']['path']) as z:
    assert z.read('test_calc.py')==test and b'a+b' in z.read('calc.py')
print('L24 approved test and archive controls passed')

from constellation.environment import proposed_files
assert proposed_files('```json\n{"calc.py":"a=3"}\n```')=={'calc.py':'a=3'}
rejects(lambda:proposed_files('{"a":1,"a":2}'))
rejects(lambda:proposed_files('prose {"a":1}'))
with patch.object(Conversation,'model',return_value='```json\n{"test_calc.py":"pass"}\n```'):
    assert not send('/repair-project change tests',attachments=[str(project)])['ok']
print('L24 repair format and protected tests passed')
