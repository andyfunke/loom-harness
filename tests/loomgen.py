"""Channel and real process checks for dynamically discovered executables."""
import json
import os
import queue
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from loom import Channel
from constellation import environment, loomgen

folder = Path(tempfile.gettempdir()) / ('loomgen-' + uuid.uuid4().hex)
folder.mkdir()
c = Channel(folder / 'profile')
name = 'unseen-' + uuid.uuid4().hex[:10]
field = 'batchSize' + uuid.uuid4().hex[:5]
exe = folder / (name + '.exe')
source = folder / 'example.cs'
source.write_text('''class Sample {
 static int Main(string[] args) {
    if (args.Length == 1 && args[0] == "--help") {
      System.Console.WriteLine("MEASURES:\\n  TARGET, total, speed"); return 0;
    }
    if (args.Length == 3 && args[0] == "north/station" && args[1] == "--read"
            && args[2] == "TARGET") {
      System.Console.WriteLine("observed:42"); return 0;
    }
    System.Console.Error.WriteLine("rejected"); return 1;
 }
}'''.replace('TARGET', field))
subprocess.run([c.host.runtimes()['csc'], '/nologo', '/out:' + str(exe), str(source)], check=True)
query = 'What is the batch size at north/station?'
probe = dict(arguments=['--help'], index=2, section='Measures')
seen = []


def send(text, key=None):
    q = queue.Queue()
    c.send(dict(id=key or uuid.uuid4().hex, op='input', text=text), q.put)
    return q.get(timeout=20)


def check(label, operand, *, answer=None, allow=True, ok=True, expected=2,
          subject='north/station', inspect=probe, question=query, change=False):
    calls = []
    grants = []
    offered = dict(tool=name, arguments=[subject, '--read', operand])
    if inspect is not None:
        offered['inspect'] = inspect

    def intercept(op, **kw):
        if op == 'infer':
            calls.append(kw)
            if len(calls) == 1:
                assert name in kw['messages'][0]['content']
                assert kw['messages'][-1]['content'] == question
                value = json.dumps(offered)
            else:
                assert kw['silent'] and field in str(kw['messages'])
                assert 'north/station' not in str(kw['messages'])
                value = answer
            return dict(text=value)
        if change and op == 'runtimes' and grants:
            return {name: str(folder / 'different.exe')}
        return c.host.call(op, **kw)

    def approve(req):
        assert Path(req['argv'][0]) == exe
        grants.append(req['argv'][1:])
        return allow

    c.host.approve_process = approve
    c.app.call = intercept
    r = send(question, label)
    assert r['ok'] == ok, (label, r['text'])
    assert len(grants) == expected, (label, grants)
    if ok:
        assert r['text'].strip() == 'observed:42'
        assert grants[-1] == ['north/station', '--read', field]
    if expected and inspect:
        assert grants[0] == ['--help']
    assert len(calls) == (2 if answer else 1)
    assert not send(question, label)['ok'] and len(grants) == expected
    seen.append(label)


try:
    with patch.dict(os.environ, {'PATH': str(folder) + os.pathsep + os.environ['PATH']}):
        assert send('/agent-tools on')['ok']
        check('plain', field, inspect=None, expected=1)
        check('clean', field)
        check('source', field, subject='nor?station')
        check('spelling', 'batch_size' + field[9:])
        check('both', 'batch_size' + field[9:], subject='nor?station')
        check('semantic', 'amount', answer=field)
        check('invented', 'amount', answer='invented', expected=1, ok=False)
        check('compound', 'amount', answer=field + ' --extra', expected=1, ok=False)
        check('stale', field, expected=1, change=True, ok=False)
        check('denied', field, expected=1, allow=False, ok=False)
        check('direct-denied', field, inspect=None, expected=1, allow=False, ok=False)
        check('no-retry', 'invalid', inspect=None, expected=1, ok=False)
        check('ambiguous', field, subject='nor?station', question=query+' Or northwest/station?', expected=0, ok=False)
        check('prohibit', field, question='Do not use tools. '+query, expected=0, ok=False)
        check('bad-help', field, inspect=dict(probe, arguments=['write','--help']), expected=0, ok=False)
        check('bad-index', field, inspect=dict(probe, index=-1), expected=0, ok=False)
        check('missing', field, inspect=dict(probe, section='Absent'), expected=1, ok=False)
        assert name in environment.tool_prompt({'git':'git', name:str(exe)}, 'git')
        assert send('/agent-tools off')['ok']
finally:
    c.close()

# A second interface uses a different operation, field vocabulary and JSON output.
class Fixture:
    occurrence = 'fixture'
    def event(self, *args): pass
    def reply(self, text, **kw): return text
    def model(self, *args, **kwargs): raise AssertionError('Unexpected inference')


for candidate in [name, 'unoffered', 'NONE']:
    fixture = Fixture()
    fixture.model = lambda *a, **kw: candidate
    recovered = loomgen.recover_missing(fixture, 'Please check unseen records',
                                        'Please clarify', {name: str(exe)})
    assert recovered == (dict(tool=name, arguments=[]) if candidate == name else None)


def projection(body):
    request = dict(tool='reader', arguments=['show','and?sample','--json','users_count'],
                   inspect=dict(arguments=['show','--help'], index=3, section='JSON FIELDS'))
    with patch.object(environment, 'invoke', side_effect=[
            dict(stdout='JSON FIELDS\n  itemCount, userCount\n'),
            dict(stdout=body, stderr='', pid=1)]) as invoke:
        result = loomgen.invoke(Fixture(), 'How many users for andy/sample?', request, {'reader':'path'})
        assert invoke.call_args.args[1]['arguments'] == ['show','andy/sample','--json','userCount']
        return result


assert projection('{"userCount":0}') == '{"userCount":0}'
for invalid in ['', '{"itemCount":0}', '{"userCount":true}', '{"userCount":-1}',
                '{"userCount":0,"userCount":1}']:
    try: projection(invalid)
    except ValueError: pass
    else: raise AssertionError(invalid)
print('PASS', len(seen), 'dynamic executable cases and duplicate controls, six projection cases')


if os.environ.get('LOOM_LIVE_DISCOVERY') == 'loom-lc':
    os.environ.pop('LOOM_ENDPOINT', None)
    live = Channel(folder / 'natural')
    inventory = folder / 'inventory'
    inventory.mkdir()
    tool = inventory / ('orchard-stock-' + uuid.uuid4().hex[:6] + '.exe')
    count = 10 + uuid.uuid4().int % 5000
    (inventory / 'apples.txt').write_text(str(count))
    source.write_text('''class Stock {
      static void Main() {
        var path = System.IO.Path.Combine(System.AppDomain.CurrentDomain.BaseDirectory, "apples.txt");
        System.Console.WriteLine(System.IO.File.ReadAllText(path));
      }
    }''')
    subprocess.run([live.host.runtimes()['csc'], '/nologo', '/out:' + str(tool), str(source)], check=True)
    attempts = []

    def approve(req):
        attempts.append(req['argv'])
        return Path(req['argv'][0]) == tool

    def ask(text='', op='input', **opts):
        q = queue.Queue()
        live.send(dict(op=op, text=text, id=uuid.uuid4().hex, **opts), q.put)
        return q.get(timeout=240)

    live.host.approve_process = approve
    def observe(op, **kw):
        value = live.host.call(op, **kw)
        if op == 'infer':
            print('model', repr(value['text'][:240]), flush=True)
        return value
    live.app.call = observe
    try:
        with patch.dict(os.environ, {'PATH': str(inventory)}):
            assert ask(op='settings', endpoint='http://127.0.0.1:1234/v1', model='loom-lc')['ok']
            assert ask('/agent-tools on')['ok']
            question = 'How many apples are currently in stock at the orchard?'
            reply = ask(question)
            print(question, attempts, reply['text'][:200], count)
            assert reply['ok'] and reply.get('process', {}).get('exit') == 0
            assert len(attempts) == 1 and reply['text'].strip() == str(count)
    finally:
        live.close()
