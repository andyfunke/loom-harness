"""Headless worker capacity and changed-grant checks. No generated process is run."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constellation import genesis_runtime as runtime


def refused(call):
    try:
        call()
    except (ValueError, PermissionError):
        return
    raise AssertionError('Invalid capacity or approval unexpectedly reached launch')


packets = []
host = SimpleNamespace(ctx=SimpleNamespace(id='test'), check=lambda: None,
                       approve_genesis=lambda packet: packets.append(packet))
def invoke():
    runtime.execute(host, 'probe', directory=Path(sys.argv[1]), name='LoomProbe',
                    respond=None, observe=None)


with patch.dict(os.environ, {'LOOM_GENESIS_HOME': '/test', 'LOOM_GENESIS_WORKERS': '2'}), \
        patch.object(runtime, 'bind', return_value={'cards': ['One','Two']}), \
        patch.object(runtime.subprocess, 'Popen', side_effect=AssertionError('launch denied')):
    refused(invoke)
    assert packets[-1].get('workers') == 2, 'approval did not bind elected slots'
    del os.environ['LOOM_GENESIS_WORKERS']
    refused(invoke)
    assert packets[-1]['workers'] == 1
    for invalid in ('0', '-1', '2.5', 'AI'):
        os.environ['LOOM_GENESIS_WORKERS'] = invalid
        refused(invoke)
    assert len(packets) == 2
    os.environ['LOOM_GENESIS_WORKERS'] = '2'
    def changed(packet):
        os.environ['LOOM_GENESIS_WORKERS'] = '1'
        return True
    host.approve_genesis = changed
    refused(invoke)
print('PASS bound width, single-worker default, invalid width and changed grant')