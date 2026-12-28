"""Opt-in read-only installed-channel trial. Supply installed root and fresh output folder."""
import os
import json
import sys
import queue
import subprocess
import time
import uuid
from pathlib import Path

if os.environ.get('LOOM_LIVE_GITHUB') != 'loom-lc':
    raise SystemExit('Set LOOM_LIVE_GITHUB=loom-lc with your test model running locally')
os.environ.pop('LOOM_ENDPOINT', None)
app, out = (Path(s).resolve() for s in sys.argv[1:3])
sys.path.insert(0, str(app))
from loom import Channel
from constellation import loomgen

assert Path(loomgen.__file__).resolve().is_relative_to(app)
out.mkdir(parents=True)
gh = Path(os.environ['ProgramFiles']) / 'GitHub CLI/gh.exe'
repo = 'andyfunke/loom-harness'
query = f'How many stars does {repo} have on GitHub right now?'
good = ['repo', 'view', repo, '--json', 'stargazerCount']
rest = ['api', 'repos/' + repo, '--jq', '.stargazers_count']
help_args = ['repo', 'view', '--help']
bad = ['repo', 'view', 'and?loom-harness', '--json', 'stargazers_count']


def trial(name, injected):
    c = Channel(out / name)
    row = dict(name=name, prompt=query, injected=injected, grants=[], inference=[])

    def approve(request):
        path, *args = request['argv']
        ok = Path(path) == gh and args in (good, rest, help_args)
        row['grants'].append(dict(args=args, approved=ok))
        return ok

    def call(op, **kw):
        if op != 'infer':
            return c.host.call(op, **kw)
        first = not row['inference']
        if first:
            assert kw['messages'][-1]['content'] == query
        if first and injected is not None:
            row['inference'].append(dict(source='fixture'))
            proposal = dict(tool='gh', arguments=injected)
            if injected[:2] == ['repo', 'view']:
                proposal['inspect'] = dict(arguments=help_args, index=4, section='JSON FIELDS')
            row['proposal'] = proposal
            return dict(text=json.dumps(proposal))
        value = c.host.call(op, **kw)
        row['inference'].append(dict(source='local', text=value['text'][:400],
                                     ms=value['elapsed_ms'], usage=value.get('usage')))
        return value

    def send(text='', op='input', **options):
        q = queue.Queue()
        c.send(dict(id=uuid.uuid4().hex, text=text, op=op, **options), q.put)
        return q.get(timeout=240)

    c.host.approve_process = approve
    c.app.call = call
    try:
        assert send(op='settings', endpoint='http://127.0.0.1:1234/v1', model='loom-lc')['ok']
        assert send('/agent-tools on')['ok']
        start = time.monotonic()
        result = send(query)
        value = int(subprocess.check_output([str(gh), 'api', 'repos/' + repo, '--jq', '.stargazers_count']))
        try:
            data = json.loads(result['text'])
        except ValueError:
            data = None
        observed = data.get('stargazerCount') if isinstance(data, dict) else data
        row.update(text=result['text'][:400], independent=value,
                   passed=result['ok'] and type(observed) is int and observed == value and
                   result.get('process', {}).get('exit') == 0 and
                   [g['args'] for g in row['grants']] in [[good], [rest], [help_args, good]],
                   wall_ms=round((time.monotonic() - start) * 1000))
    finally:
        c.close()
        (out / (name + '.json')).write_text(json.dumps(row, indent=2))
    print(name, row['passed'], row['text'][:100], flush=True)
    return row['passed']


cases = [('natural', None), ('search', ['search', 'repo', 'loom-harness']),
         ('clean', good), ('target', bad[:3] + good[3:]),
         ('field', good[:4] + bad[4:]), ('both', bad), ('bounded', good[:4] + ['total_stars'])]
assert all([trial(*case) for case in cases])
