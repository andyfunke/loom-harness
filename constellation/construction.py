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


def native_root(work):
    # Genesis runs under Ubuntu on the mounted Windows workspace.
    if work.drive:
        if not re.fullmatch('[A-Za-z]:', work.drive):
            raise ValueError('Unsupported Genesis drive')
        return '/mnt/' + work.drive[0].lower() + work.as_posix()[2:]
    return work.as_posix()


def repair(c, guide, work, frame, packet):
    op, ticket = frame['operator'], frame['ticket']
    if frame.get('job') != 'Healing' or not re.fullmatch('[a-f0-9]{32}', ticket):
        raise ValueError('Expected native healing request')
    audit = op == 'ariadne.audit'
    for key in (('survivor',) if audit else ('offenders', 'attempts', 'ruling')):
        if key in frame:
            packet[key] = json.loads(reference(work, frame[key]['sha256']))
    rows = packet['survivor']['rows'] if audit else packet['offenders']
    if not rows:
        raise ValueError('Missing failure evidence')
    def current():
        state = genesis_runtime.read(work/'run.json')
        active = state['active'].get(ticket, {})
        if (active.get('phase') != 'execute' or any(active.get(k) != frame[k]
                for k in ('revision', 'address', 'operator')) or (work/'delivery').exists()):
            raise ValueError('Inactive repair ticket')
        return state
    state = current()
    guide += '\nReturn JSON with the matching ticket and value. '
    if audit:
        guide += 'Return the survivor ruling as value, including cause, owner, why and any relevant node, gap or test.'
        value = request(c, op, ticket, guide, packet)
        if (not isinstance(value, dict) or not all(isinstance(value.get(k), str) and value[k].strip()
                for k in ('cause','owner','why')) or set(value)-{'cause','owner','why','node','gap','test'}):
            raise ValueError('Invalid survivor ruling')
        current()
        return dict(value=value, **value)
    scope = frame['scope']
    card = scope.partition(':')[2]
    if not re.fullmatch('card:[A-Z][A-Za-z0-9]*', scope):
        raise ValueError('Expected a feature repair')
    leaf = frame['modules'][card]
    if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*[.]py', leaf) or Path(leaf).is_reserved():
        raise ValueError('Invalid module')
    root = native_root(work)
    target = root + '/own/' + card + '/' + leaf
    path = work/'own'/card/leaf
    def source(state):
        owner = state['owned'].get(target, {})
        if owner.get('scope') != scope or owner.get('engine') or path.resolve(strict=True) != path:
            raise ValueError('No ownership for repair')
        raw = path.read_bytes()
        if owner.get('sha') != sha(raw):
            raise ValueError('Changed repair target')
        return raw.decode('utf8')
    packet['source'] = {leaf:source(state)}
    guide += 'Return only the repaired module as value, mapping its original filename to the entire Python source. Never edit tests.'
    value = request(c, op, ticket, guide, packet)
    if (not isinstance(value, dict) or set(value) != {leaf} or not isinstance(value[leaf],str)
            or not value[leaf].strip() or value == packet['source']):
        raise ValueError('Invalid repair candidate')
    if source(current()) != packet['source'][leaf]:
        raise ValueError('Changed repair authority')
    # Only Horus may land the candidate, retest and keep or roll it back.
    temp = work/(ticket+'.py')
    with temp.open('xb') as f:
        f.write(value[leaf].encode())
    return dict(value={'candidate':sha(temp.read_bytes())}, files={target:root+'/'+temp.name})



def respond(c, guide, work, frame):
    op = frame['operator']
    if op not in ('hecate.enumerate', 'megistus.testgen', 'megistus.root_integration_testgen',
                  'megistus.lower_plan', 'megistus.lower_code', 'ariadne.audit', 'horus.flash'):
        raise ValueError('No writing grant for '+op)
    # Resolve native content-addressed inputs only, never a path returned by a model.
    packet = dict(frame)
    for key in ('procedure', 'standing_rules'):
        if frame.get(key):
            packet[key] = reference(work, Path(frame[key]).name)
    packet['slice'] = reference(work, Path(frame['slice']['path']).name)
    packet['inputs'] = {k: json.loads(reference(work, v['sha256'])) for k,v in frame['inputs'].items()}
    if op in ('ariadne.audit', 'horus.flash'):
        return repair(c, guide, work, frame, packet)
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
    c.state.setdefault('genesis_jobs',{})[name] = dict(
        workshop=identity,plan=sha((runs/'plan.json').read_bytes()))
    c.event('genesis', 'submitted', dict(job=name, workshop=identity))
    c.persist()
    return genesis_runtime.run(c, host, name, lambda work, frame: respond(c, guide, work, frame))


def workspace(factory, name):
    if not re.fullmatch('Loom[a-f0-9]{32}',name):
        raise ValueError('Unknown Genesis job')
    return factory.root.resolve()/('genesis-'+name[4:])/'host'


def jobs(c):
    for name, entry in c.state.get('genesis_jobs',{}).items():
        work = workspace(c.app.factory(),name)/'runs'/name
        row = dict(execution=name,revision=entry['workshop']['revision'])
        try:
            if genesis_runtime.read(work/'run.json')['complete']:
                row.update(status='complete')
            else:
                row.update(status='held',**genesis_runtime.checkpoint(work))
        except (OSError,KeyError,TypeError,ValueError):
            row.update(status='unavailable')
        yield row


def resume(c,name):
    factory = c.app.factory()
    host = workspace(factory,name)
    entry = c.state['genesis_jobs'][name]
    identity = entry['workshop']
    branch = c.branch()
    if not branch or branch[-1]['id']!=identity['revision']:
        raise ValueError('Select the approved Workshop draft before resuming.')
    item = branch[-1]
    audit, _ = drafting.inspect(factory,host/'runs/workshop')
    if (audit['last_line_sha256']!=identity['receipt']
            or audit['exchanges'][-1]['ticket']!=identity['ticket']
            or item['workshop']['execution']!=identity['execution']
            or sha(item['content'].encode())!=identity['sha256']):
        raise ValueError('Changed Workshop session')
    guide = (factory.package.parent/'recovery/Genesis.md').read_text(encoding='utf8')
    return genesis_runtime.run(c,host,name,lambda work,frame:respond(c,guide,work,frame),
                               resume=entry)
