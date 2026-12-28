"""Offline channel oracle. Pass E0 or E1 only to reproduce a historical gate."""
import base64
import json
import queue
import sys
import uuid
from pathlib import Path

root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from loom import Channel

stage = sys.argv[1] if len(sys.argv) > 1 else 'current'
before = stage == 'E0'
complete = stage not in ('E0', 'E1')
repo = 'example/project'
prompt = f'How many stars does {repo} have on GitHub right now?'
good = ['repo', 'view', repo, '--json', 'stargazerCount']
rest = ['api', 'repos/' + repo, '--jq', '.stargazers_count']
bad = ['repo', 'view', 'exa?project', '--json', 'stargazers_count']
zero = '{"stargazerCount":0}'
diagnostic = 'Unknown JSON field: "stargazers_count"\nAvailable fields:\n' + '  description\n' * 110
cases = []


def check(folder, name, args, output=zero, *, query=prompt, failure='', expected=None,
          success=True, answer='stargazerCount', calls=1):
    trace = []
    proposals = []
    c = Channel(folder / name)

    def call(op, **kw):
        if op == 'runtimes':
            return {'gh': 'fixture-gh'}
        if op == 'infer':
            proposals.append(kw['messages'])
            if len(proposals) == 1:
                assert kw['messages'][-1]['content'] == query
                text = args if isinstance(args, str) else json.dumps(dict(tool='gh', arguments=args))
            else:
                assert kw['silent'] and repo not in str(kw['messages'])
                assert 'forkCount' in str(kw['messages'])
                text = answer
            return dict(text=text, elapsed_ms=3, usage=None)
        if op == 'process':
            argv = kw['argv']
            assert argv[0] == 'fixture-gh'
            trace.append(argv[1:])
            if failure == 'denied':
                raise PermissionError('Process grant required')
            help_call = argv[1:] == ['repo', 'view', '--help']
            err = diagnostic if failure == 'field' else ''
            body = 'JSON FIELDS\n  forkCount, stargazerCount, watchers\n\nOTHER\n' if help_call else output
            return dict(pid=7, exit=int(bool(err)), elapsed_ms=1,
                        timed_out=failure == 'timeout', cancelled=False,
                        stdout=base64.b64encode(body.encode()).decode(),
                        stderr=base64.b64encode(err.encode()).decode())
        return c.host.call(op, **kw)

    def send(text, key):
        replies = queue.Queue()
        c.send(dict(op='input', text=text, id=key), replies.put)
        return replies.get(timeout=10)

    c.app.call = call
    try:
        assert send('/agent-tools on', 'enable')['ok']
        result = send(query, 'query')
        assert result['ok'] == success, (name, result['text'][:150])
        assert trace == ([args] if expected is None else expected), (name, trace)
        assert len(proposals) == calls, (name, len(proposals))
        if success and complete and trace:
            assert repo in result['text'] and '0' in result['text'] and 'star' in result['text'].lower()
        if failure == 'field':
            assert ('Unknown JSON field' in result['text']) == (not before)
        if failure == 'timeout' and not before:
            assert 'uncertain' in result['text'].lower()
        n = len(trace)
        assert not send(query, 'query')['ok']
        assert n == len(trace) and len(proposals) == calls
        cases.append(name)
    finally:
        c.close()


def battery(folder):
    for name, args in [('clean', good), ('target', bad[:3] + good[3:]),
                       ('field', good[:4] + bad[4:]), ('both', bad)]:
        check(folder, name, args, expected=[args if before else good])
    check(folder, 'rest', rest, '0')
    check(folder, 'denied', good, failure='denied', success=False)
    check(folder, 'timeout', good, '', failure='timeout', success=False)
    check(folder, 'diagnostic', good, '', failure='field', success=False)
    for name, args, query in [
            ('other', ['repo', 'view', 'example/other', '--json', 'stargazerCount'], prompt),
            ('ambiguous', good, prompt + ' Or example/other?'),
            ('write', ['api', 'repos/' + repo, '-X', 'DELETE'], prompt)]:
        check(folder, name, args, query=query, expected=[args] if before else [], success=before)
    for name, output in [('empty', ''), ('wrong', '{"forkCount":0}'), ('bool', '{"stargazerCount":false}'),
                         ('duplicate', '{"stargazerCount":3,"stargazerCount":0}')]:
        check(folder, name, good, output, success=not complete)
    if complete:
        check(folder, 'degenerate', '<unused49>' * 128, expected=[], success=False)
        check(folder, 'clarify', 'Please clarify the repository.', expected=[good])
        check(folder, 'decline', 'Please clarify the repository.',
              query='Do not use tools. ' + prompt, expected=[])
        check(folder, 'search', ['search', 'repo', 'project'], expected=[good])
        check(folder, 'othersearch', ['search', 'repos', 'other'], expected=[], success=False)
        check(folder, 'searchflags', ['search', 'repos', 'project', '--web'], expected=[], success=False)
        for name, answer, ok in [('heal', 'stargazerCount', True), ('wrongheal', 'forkCount', False),
                                 ('invented', 'notAField', False)]:
            check(folder, name, good[:4] + ['unknown_metric'], answer=answer,
                  calls=2, expected=[['repo', 'view', '--help']] + ([good] if ok else []), success=ok)
        check(folder, 'negative', good, '{"stargazerCount":-1}', success=False)
        check(folder, 'wrongrest', rest, '{"stargazers_count":0}', success=False)
        check(folder, 'denyhelp', good[:4] + ['unknown_metric'], failure='denied',
              expected=[['repo', 'view', '--help']], success=False)
    print('PASS', len(cases), 'channel cases and duplicate controls', stage)


if __name__ == '__main__':
    import tempfile
    battery(Path(tempfile.gettempdir()) / ('loomgen-' + uuid.uuid4().hex))
