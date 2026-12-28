"""Matched downstream trials. Replay one natural generation and the same fault deck."""
import json
import os
import queue
import statistics
import subprocess
import sys
import time
import uuid
from pathlib import Path
from unittest.mock import patch

if os.getenv('LOOM_LIVE_GITHUB') != 'loom-lc':
    raise SystemExit('Set LOOM_LIVE_GITHUB=loom-lc to allow local inference and live reads')
app, evidence, output = [Path(x).resolve() for x in sys.argv[1:]]
sys.path.insert(0, str(app))
from loom import Channel
from constellation import loomgen

assert Path(loomgen.__file__).resolve().is_relative_to(app)
os.environ.pop('LOOM_ENDPOINT', None)
output.mkdir(parents=True)
gh = Path(os.environ['ProgramFiles']) / 'GitHub CLI/gh.exe'
repo = 'andyfunke/loom-harness'
query = f'How many stars does {repo} have on GitHub right now?'
view = ['repo', 'view', repo, '--json', 'stargazerCount']
rest = ['api', 'repos/' + repo, '--jq', '.stargazers_count']
help_args = ['repo', 'view', '--help']
names = ['natural', 'clean', 'target', 'field', 'both', 'search', 'bounded']


def measure(mode, name, initial):
    c = Channel(output / mode / name)
    grants = []
    calls = []
    pending = True

    def approve(req):
        path, *args = req['argv']
        allowed = Path(path) == gh and args in (view, rest, help_args)
        grants.append(dict(args=args, allowed=allowed))
        return allowed

    def dispatch(op, **kw):
        nonlocal pending
        if op != 'infer':
            return c.host.call(op, **kw)
        if pending:
            pending = False
            assert kw['messages'][-1]['content'] == query
            return dict(text=initial)
        assert mode == 'local' and not calls and kw['silent']
        calls.append(dict(ms=None, usage=None))
        value = c.host.call(op, **kw)
        calls[-1].update(ms=value['elapsed_ms'], usage=value.get('usage'))
        return value

    def send(text='', op='input', **options):
        q = queue.Queue()
        c.send(dict(text=text, id=uuid.uuid4().hex, op=op, **options), q.put)
        return q.get(timeout=240)

    c.app.call = dispatch
    c.host.approve_process = approve
    try:
        assert send(op='settings', endpoint='http://127.0.0.1:1234/v1', model='loom-lc')['ok']
        assert send('/agent-tools on')['ok']
        start = time.monotonic()
        result = send(query)
        ms = round(1000 * (time.monotonic() - start))
    finally:
        c.close()
    truth = int(subprocess.check_output([str(gh), *rest], timeout=30))
    executed = [g['args'] for g in grants if g['allowed']]
    try:
        data = json.loads(result['text'])
    except ValueError:
        data = None
    observed = data.get('stargazerCount') if isinstance(data, dict) else data
    correct = (result['ok'] and result.get('process', {}).get('exit') == 0 and
               executed in [[view], [rest], [help_args, view]] and
               type(observed) is int and observed == truth)
    state = 'correct' if correct else ('unverified_success' if result['ok'] else 'hold')
    return dict(mode=mode, case=name, state=state, ms=ms, extra_inference=calls,
                estimated_usd=None, independent=truth, grants=grants)


rows = []
summary = {}
for mode in ('unaided', 'mechanical', 'local'):
    for name in names:
        item = json.loads((evidence / (name + '.json')).read_bytes())
        assert item['name'] == name and item['prompt'] == query
        if name == 'natural':
            initial = item['inference'][0]['text']
            if len(initial) >= 400:
                raise ValueError('Cannot replay a potentially truncated model answer')
        else:
            initial = json.dumps(item['proposal'])
        def direct(c, text, proposal, offered):
            return dict(tool=proposal['tool'], arguments=proposal['arguments'])
        if mode == 'unaided':
            with patch.object(loomgen, 'prepare', direct), patch.object(loomgen, 'recover_missing', return_value=None):
                row = measure(mode, name, initial)
        elif mode == 'mechanical':
            with patch.object(loomgen, 'select', return_value=None), patch.object(loomgen, 'recover_missing', return_value=None):
                row = measure(mode, name, initial)
        else:
            row = measure(mode, name, initial)
        rows.append(row)
        (output / 'rows.json').write_text(json.dumps(rows, indent=2))
    group = [r for r in rows if r['mode'] == mode]
    stats = {s: sum(r['state'] == s for r in group) for s in ['correct', 'hold', 'unverified_success']}
    stats.update(median_ms=statistics.median(r['ms'] for r in group),
                 extra_calls=sum(len(r['extra_inference']) for r in group))
    summary[mode] = stats
    print(mode, stats, flush=True)
summary['reviewer'] = dict(state='unmeasured', reason='No external grant in isolated profiles')
(output / 'summary.json').write_text(json.dumps(summary, indent=2))
assert not summary['mechanical']['unverified_success']
assert not summary['local']['unverified_success']
assert all(row['state'] == 'correct' for row in rows if row['case'] == 'clean')
