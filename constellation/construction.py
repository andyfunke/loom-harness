"""Bridge approved Workshop drafts to the bundled Genesis host."""
import json
from pathlib import Path
import re
import shutil
import uuid

from . import drafting, genesis_runtime
from .factory import sha, write_json


def request(c, operation, ticket, guide, data):
    messages = [dict(role='system', content=guide),
                dict(role='user', content=json.dumps(data, ensure_ascii=False))]
    result = json.loads(c.model(messages, operation, ticket, quiet=True))
    if not isinstance(result, dict) or set(result) != {'ticket', 'value'} or result['ticket'] != ticket:
        raise ValueError('Genesis needs the matching ticket and value.')
    return result['value']


def reference(work, name):
    if not re.fullmatch('[0-9a-f]{64}', name):
        raise ValueError('Invalid Genesis reference.')
    path = work / 'refs' / name
    if path.resolve(strict=True) != path:
        raise ValueError('Redirected Genesis reference.')
    raw = path.read_bytes()
    if sha(raw) != name:
        raise ValueError('Changed Genesis reference.')
    return raw.decode('utf8')


def stage(work, frame, value):
    op = frame['operator']
    name = frame['scope'].partition(':')[2] or 'ROOT'
    area = 'tests' if 'testgen' in op else 'own'
    if (not re.fullmatch('[A-Za-z][A-Za-z0-9]*', name)
            or not isinstance(value, dict) or not value):
        raise ValueError('Expected scoped Genesis files.')
    files = {}
    for path, body in value.items():
        leaf = path.split('/')[-1]
        if (path != f'{area}/{name}/{leaf}' or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', leaf)
                or Path(leaf).is_reserved() or not isinstance(body, str) or not body
                or leaf.casefold() in files or leaf.endswith('.')):
            raise ValueError('Invalid or duplicate file in Genesis return.')
        destination = work / 'staging' / path
        if destination.resolve() != destination or destination.exists():
            raise ValueError('Redirected or occupied Genesis staging path.')
        files[leaf.casefold()] = (destination, body)
    for path, body in files.values():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as out:
            out.write(body.encode())
    return dict(files=list(value))


def respond(c, guide, work, frame):
    op = frame['operator']
    if op not in ('hecate.enumerate', 'megistus.testgen', 'megistus.root_integration_testgen',
                  'megistus.lower_plan', 'megistus.lower_code'):
        raise ValueError('No writing grant for '+op)
    # Resolve native content-addressed inputs only, never a path returned by a model.
    packet = dict(frame)
    for key in ('procedure', 'standing_rules'):
        if frame.get(key):
            packet[key] = reference(work, Path(frame[key]).name)
    packet['slice'] = reference(work, Path(frame['slice']['path']).name)
    packet['inputs'] = {k: json.loads(reference(work, v['sha256'])) for k,v in frame['inputs'].items()}
    if op == 'megistus.lower_code':
        card = frame['scope'].partition(':')[2]
        if not re.fullmatch('[A-Z][A-Za-z0-9]*', card):
            raise ValueError('Invalid card.')
        path = work / 'own' / card / 'plan.md'
        if path.resolve(strict=True) != path:
            raise ValueError('Changed plan path.')
        packet['plan'] = path.read_text(encoding='utf8')
    instruction = ('Return the requested tree inside value.' if op == 'hecate.enumerate' else
                   'For this transport put a JSON object mapping each required relative staging '
                   'path to its complete UTF-8 file contents inside value. The host writes files '
                   'and constructs the native files list. Use only the assigned scope.')
    value = request(c, op, frame['ticket'], guide+'\nReturn JSON with ticket and value. '+instruction, packet)
    return value if op == 'hecate.enumerate' else stage(work, frame, value)


def build(c, session, identity):
    factory = c.app.factory()
    source = factory.package.parent
    name = 'Loom' + uuid.uuid4().hex
    host = factory.root.resolve() / ('genesis-' + name[4:]) / 'host'
    host.mkdir(parents=True)
    runs = host / 'runs'
    for origin, target in [('skills','skills'), ('recovery','recovery'), ('package','runs/package')]:
        shutil.copytree(source / origin, host / target, ignore=shutil.ignore_patterns('__pycache__'))
    draft = runs / 'workshop'
    shutil.copytree(session, draft, symlinks=True)
    genesis_runtime.inventory(draft)
    audit, final = drafting.inspect(factory, draft)
    if (audit['last_line_sha256'] != identity['receipt'] or audit['exchanges'][-1]['ticket'] != identity['ticket']
            or sha((draft / 'draft.md').read_bytes()) != identity['sha256']):
        raise ValueError('Draft changed before construction.')
    step = next(row for row in reversed(audit['exchanges']) if row['operator'] == 'megistus.rules')
    rules = json.loads(reference(draft, step['reply']))['value']['rules']
    guide = (source / 'recovery/Genesis.md').read_text(encoding='utf8')
    instruction = ('\nReturn only JSON with ticket and value. The value is the ordered cards object '
                   'for this approved local Python project. Use only after, rules and export fields. '
                   'Include an entry point. If this project needs another runtime return null.')
    cards = request(c, 'genesis.plan', name, guide+instruction,
                    dict(ticket=name, draft=final['value']['draft'], rules=rules))
    if not isinstance(cards, dict) or not cards:
        raise ValueError('A supported local Python project with ordered feature cards is required.')
    for card, item in cards.items():
        if (not re.fullmatch('[A-Z][A-Za-z0-9]*', card) or Path(card).is_reserved()
                or not isinstance(item, dict) or set(item) != {'after','rules','export'}
                or not isinstance(item['after'],list) or not isinstance(item['rules'],list)
                or not isinstance(item['export'],str)):
            raise ValueError('Invalid Genesis card.')
    write_json(runs / 'plan.json', dict(approval='/approve '+identity['sha256']+' then /build',
                                        draft=identity['sha256'], cards=cards))
    c.event('genesis', 'submitted', dict(job=name, workshop=identity))
    c.persist()
    return genesis_runtime.run(c, host, name, lambda work, frame: respond(c, guide, work, frame))