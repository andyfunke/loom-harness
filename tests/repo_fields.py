"""LA05. Read the authorized repository. Refuse an answer for a different one."""
from pathlib import Path
import json
import queue
import sys
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

out = Path(sys.argv[1]).resolve()
c = Channel(out)
repo = 'team-' + uuid.uuid4().hex[:6] + '/example.tool'
wrong = repo[1:]


def send(text):
    q = queue.Queue()
    c.send(dict(id=uuid.uuid4().hex, op='input', text=text), q.put)
    return q.get(timeout=10)


assert send('/agent-tools on')['ok']
bad = json.dumps(dict(tool='gh', arguments=['--nameWithOwner', wrong]))
with patch.object(Conversation, 'model', return_value=bad), \
        patch('constellation.environment.invoke') as process:
    for prompt in [f'Look up the repository {repo} on GitHub and return its nameWithOwner field as JSON.',
                   f'Show the description field for GitHub repository {repo}.']:
        field = 'description' if 'description' in prompt else 'nameWithOwner'
        values = dict(nameWithOwner=repo, description='Small example')
        process.return_value = dict(stdout=json.dumps(values), stderr='', pid=1)
        result = send(prompt)
        assert result['ok'], result['text']
        request = process.call_args.args[1]
        assert request['tool'] == 'gh'
        assert request['arguments'][:4] == ['repo', 'view', repo, '--json'], request
        assert set(request['arguments'][4].split(',')) == {'nameWithOwner', field}
        assert json.loads(result['text']) == {field: values[field]}
        process.return_value = dict(stdout=json.dumps(dict(values, nameWithOwner=wrong)), stderr='', pid=2)
        assert not send(prompt)['ok']
    process.reset_mock()
    assert not send(f'Show nameWithOwner for GitHub repository {repo} or {wrong}.')['ok']
    assert not send(f'Do not use tools. Show nameWithOwner for GitHub repository {repo}.')['ok']
    process.assert_not_called()
c.close()
print('LA05 explicit identity, alternate field, stale return, ambiguity and denial passed')
