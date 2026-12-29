"""Observe the actual construction channel while a controlled provider waits."""
import json
import os
from pathlib import Path
import sys
import threading
import time
import uuid

source = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(source))
from loom import Channel
from desktop import Desktop, tk
from extensions import metadata

os.environ.pop('LOOM_ENDPOINT', None)
channel = Channel(Path(sys.argv[1]).resolve())
root = tk.Tk()
root.withdraw()
ui = Desktop(root, channel.send, channel.host.root)
started = threading.Event()
release = threading.Event()
marker = uuid.uuid4().hex


def pump(done):
    deadline = time.monotonic() + 45
    while not done():
        assert time.monotonic() < deadline, 'Tk channel did not settle'
        root.update()
        time.sleep(.01)


def ask(op='input', **data):
    out = []
    ui.request(op, out.append, **data)
    pump(lambda: out)
    return out[0]


def paused(data, key):
    started.set()
    release.wait(20)
    raise ConnectionError(marker)


try:
    pump(lambda: not channel.threads and ui.inbox.empty())
    channel.host.provider = paused
    spec = Path(__file__).with_name('double.jacquard.md')
    admission = ask(text='/admit', attachments=[str(spec)])['admission']
    assert ask(text='/approve ' + admission['sha256'])['ok']
    out = []
    key = ui.request('input', out.append, text='/build')
    pump(lambda: started.is_set() or out)
    assert started.is_set() and not out
    deadline = time.monotonic() + 1
    pump(lambda: time.monotonic() >= deadline or len(ui.live_events) >= 4)
    assert ui.live_events and 'Horus' in ui.signal.get(), ui.signal.get()
    assert key in ui.pending
    release.set()
    pump(lambda: out)
    result = out[0]
    assert result['status'] == 'held'
    ui.output(result)
    assert 'held' in ui.signal.get().lower()
    assert any(a['text'] == '/jobs' for a in result['actions'][:3])
    rows = [e for e in result['events'] if e['action'] == 'horus.admit']
    dispatch, returned = rows[:2]
    assert returned['parent'] == dispatch['id']
    assert metadata(dispatch)['recipient'] == 'horus'
    assert metadata(returned)['record'] == returned['detail']['record']
    assert metadata(dispatch)['ticket'] == metadata(returned)['ticket']
    assert marker not in json.dumps([metadata(e) for e in result['events']])
    assert all(e['status'] != 'consumed' for e in rows)
    for row in rows[:2]:
        selected = ask('observe', target=row['id'])
        assert [e['id'] for e in selected['events']] == [e['id'] for e in rows[:2]]
    ui.thread.set(uuid.uuid4().hex)
    ui.switch()
    assert not ask('observe', target=dispatch['id'])['ok']
    print('Live native progress, held job action, paired observations, redaction and isolation passed')
finally:
    release.set()
    root.destroy()
