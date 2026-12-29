"""Headless desktop grants and real bounded inference with no external requests."""
import json, os, sys, queue, threading, time, uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
import desktop
from constellation.application import Conversation
from constellation import loomgen

os.environ.pop('LOOM_ENDPOINT', None)
c = Channel(Path(sys.argv[1]))
host = c.host
external = 'https://review.invalid/v1'
local = 'http://127.0.0.1:1234/v1'
remote = dict(endpoint=external, model='judge', remote=True,
              capabilities=dict(tools=True, usd_per_million_input=1, usd_per_million_output=2))
host.settings(remote)
host.settings(dict(endpoint=local, model='primary'))
# Saving scope must not introduce a general chat grant or clear model metadata.
assert not desktop.review_settings([], '', '', {}).get('routes')
details = desktop.review_settings([], '3', '4', dict(tools=True))['capabilities']
assert details == dict(tools=True, usd_per_million_input=3, usd_per_million_output=4)
for rates in [('1',''),('bad','0'), ('-1','0'), ('nan','0'), ('0','inf')]:
    try:
        desktop.review_settings([], *rates, {})
    except ValueError:
        continue
    raise AssertionError(rates)
host.settings(dict(remote, capabilities=details))
pair = dict(endpoint=local, model='primary', check_with=external,
            **desktop.review_settings(['loomgen.argument'], '', '', {}))
host.settings(pair)
assert host.pair()['routes'] == {'loomgen.argument':'adaptive'}
assert desktop.review_settings(['chat','loomgen.tool'], '', '', {})['routes'] == {
    'chat':'compare', 'loomgen.tool':'adaptive'}
assert not hasattr(host, 'approve_residual')

class Clock:
    def __init__(self):
        self.pending = queue.Queue()
    def after(self, ms, fn):
        self.pending.put(fn)
    def mainloop(self):
        pass
    def until(self, condition):
        end = time.monotonic()+10
        while not condition():
            assert time.monotonic()<end
            self.pending.get(timeout=2)()
            time.sleep(.005)

class Display:
    def __init__(self):
        self.pending = {}
        self.cwd = ('one', 'chat')
        self.prompts = []
    def review(self, packet, resolve):
        self.prompts.append((packet, resolve))
        return lambda: self.prompts.clear()

clock, ui = Clock(), Display()
with patch.object(desktop.tk, 'Tk', return_value=clock), patch.object(desktop, 'Desktop', return_value=ui):
    desktop.run(c.send, host.root, host)
assert callable(host.approve_process) and callable(host.approve_residual)
for mode in ('deny','rebind','cancel','allow'):
    calls, result = [], queue.Queue()
    marker = 'item' + uuid.uuid4().hex[:10]
    def provider(d, key):
        calls.append(d)
        return dict(text='?' if len(calls)==1 else marker)
    host.provider=provider
    parent=uuid.uuid4().hex
    stop=threading.Event()
    ui.pending[parent]=ui.cwd
    def trial():
        host.ctx.id=parent
        host.ctx.stop=stop
        host.ctx.stream=False
        conv=Conversation(c.app,parent)
        conv.occurrence=parent
        try:
            result.put(loomgen.select(conv,'amount',[marker,'createdAt']))
        except Exception as exc:
            result.put(exc)
    thread = threading.Thread(target=trial)
    thread.start()
    clock.until(lambda: ui.prompts or not result.empty())
    assert ui.prompts and len(calls)==1
    packet, resolve = ui.prompts[0]
    assert packet['endpoint']==external and packet['model']=='judge'
    assert packet['parent']==parent and packet['operation']=='loomgen.argument'
    assert packet['maximum_usd']==(3*1024+4*128)/1_000_000
    assert marker in json.dumps(packet['messages'])
    if mode=='cancel':
        stop.set()
    else:
        if mode=='rebind':
            host.settings(pair)
        resolve(mode!='deny')
    clock.until(lambda: not ui.prompts and not result.empty())
    thread.join(timeout=1)
    outcome=result.get()
    if mode=='allow':
        assert outcome==marker and len(calls)==2
        assert packet['messages']==calls[1]['messages']
    else:
        assert isinstance(outcome,Exception) and len(calls)==1, outcome
c.close()
print('PASS headless pricing, routing, actual host approval, denial, cancellation, stale binding and exact packet')
