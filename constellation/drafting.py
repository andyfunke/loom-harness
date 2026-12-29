"""Connect a Loom conversation to the registered Workshop ticket channel."""
import json
import re
from pathlib import Path

from .factory import load_script, sha


OFFER = ('When the user commissions new software, reply exactly {"commission":"workshop"} '
         'to prepare a draft for review. For other requests, answer normally. '
         'Do not request construction or approval.')


def selected(response):
    try:
        return json.loads(response) == {'commission': 'workshop'}
    except ValueError:
        return False


def session(factory, execution):
    if not re.fullmatch(r'workshop-[0-9a-f]{32}', execution):
        raise ValueError('Invalid Workshop identity.')
    path = factory.root.resolve() / execution
    if path.resolve(strict=True) != path:
        raise ValueError('Workshop location changed.')
    return path


def inspect(factory, folder):
    # Re-read the actual accepted return, including owner questions.
    audit = load_script('audit_session', factory.skill / 'scripts/audit_session.py').audit(folder)
    step = audit['exchanges'][-1]
    raw = (folder / 'refs' / step['reply']).read_bytes()
    if sha(raw) != step['reply'] or audit['interrupted']:
        raise ValueError('Unresolved Workshop return.')
    answer = json.loads(raw)
    return audit, answer


def commission(c, premise, *, answer=False):
    if not premise.strip():
        raise ValueError('Supply a premise or an owner answer.')
    factory = c.app.factory()
    previous = None
    if answer:
        branch = c.branch()
        prior = branch[-1].get('workshop', {}) if branch else {}
        if prior.get('status') != 'ask':
            raise ValueError('Select a Workshop question first.')
        previous = session(factory, prior['execution'])
        audit, _ = inspect(factory, previous)
        if audit['last_line_sha256'] != prior['receipt']:
            raise ValueError('The Workshop question changed.')
    guide = (factory.skill / 'references/workshop.md').read_text(encoding='utf8')
    guide += ('\nReturn only JSON with the exact ticket, structured value, why and next. '
              'For ask include value.question. For rules use prose strings. '
              'Preserve the owner choice. Do not build or stage files.')
    native = load_script('workshop', factory.skill / 'scripts/workshop.py')
    rail, _ = native.load_rail(factory.package)
    c.add('user', premise)

    def respond(folder, request):
        data = dict(request)
        for key in ('procedure', 'rules'):
            if data.get(key):
                path = Path(data[key])
                raw = path.read_bytes()
                if path.resolve().parent != folder / 'refs' or sha(raw) != path.name:
                    raise ValueError('Workshop instruction identity changed.')
                data[key] = raw.decode('utf8')
        ticket, op = request['ticket'], request['operator']
        detail = dict(ticket=ticket, op=op, phase='execute', scope='ROOT', revision=folder.name)
        def valid(reply):
            if (set(reply) != {'ticket','value','why','next'} or reply['ticket'] != ticket
                    or not str(reply['why']).strip() or not reply['value']
                    or reply['next'] not in (*native.TASKS, *native.STOPS)):
                return False
            value, nxt = reply['value'], reply['next']
            if not isinstance(value, dict):
                return False
            if 'comparison' in value:
                if nxt == 'ask':
                    return False
                nxt = rail.ARCH
            previous = data['inputs']['previous']
            try:
                rail.validate(op, value, nxt, previous)
                native.validate_transfer(value, data['inputs'].get('ada_transfer'), op, rail, previous, nxt)
            except (ValueError, KeyError, TypeError, AttributeError):
                return False
            return True

        c.event(op, 'dispatch', detail)
        try:
            text = c.model([dict(role='system', content=guide),
                            dict(role='user', content=json.dumps(data, ensure_ascii=False))],
                           op, ticket, quiet=True, validate=valid)
            reply = json.loads(text)
            if not isinstance(reply, dict) or set(reply) != {'ticket', 'value', 'why', 'next'} or reply['ticket'] != ticket:
                raise ValueError('Expected the exact Workshop ticket, value, why and next.')
        except Exception:
            c.event(op, 'held', detail)
            raise
        c.event(op, 'returned', detail)
        return reply

    folder = factory.workshop(premise, 'daedalus.construct', respond, answer_to=previous)
    audit, result = inspect(factory, folder)
    status = result['continuation']
    if status == 'draft':
        body = result['value']['draft']
        if (folder / 'draft.md').read_bytes() != body.encode():
            raise ValueError('Workshop draft changed.')
    elif status == 'ask':
        body = result['value']['question']
    else:
        raise ValueError('Unresolved Workshop continuation.')
    if not isinstance(body, str) or not body.strip():
        raise ValueError('Missing Workshop output.')
    evidence = dict(status=status, execution=folder.name, receipt=audit['last_line_sha256'],
                    ticket=audit['exchanges'][-1]['ticket'], contracts=audit['contracts'])
    item = c.add('assistant', body, workshop=evidence)
    c.event('workshop', status, evidence)
    return c.reply(body, revision=item['id'], workshop=evidence)


def decide(c, item, command, argument):
    # Approval is scoped to this particular audited session and selection.
    factory = c.app.factory()
    evidence = item['workshop']
    folder = session(factory, evidence['execution'])
    identity = dict(execution=folder.name, sha256=item['sha256'], receipt=evidence['receipt'],
                    revision=item['id'], ticket=evidence['ticket'])
    permitted = c.state['approved'] == item['sha256'] and c.state['pending'] == identity
    c.state.update(approved=None, pending=None)
    c.persist()
    proof, final = inspect(factory, folder)
    if (proof['last_line_sha256'] != identity['receipt']
            or proof['exchanges'][-1]['ticket'] != identity['ticket']
            or final['continuation'] != 'draft' or final['value']['draft'] != item['content']
            or sha((folder / 'draft.md').read_bytes()) != identity['sha256']):
        raise ValueError('Workshop approval requires the unchanged audited draft.')
    if command == '/admit':
        c.state['pending'] = identity
        return c.reply('Workshop draft ready for review. SHA-256 '+item['sha256'], admission=identity)
    if command == '/approve':
        if argument != item['sha256']:
            raise ValueError('Approval digest does not match the Workshop draft.')
        c.state.update(approved=argument, pending=identity)
        return c.reply('Draft approved. /build requests native Genesis construction in Ubuntu.')
    if command != '/build' or argument or not permitted:
        raise ValueError('Approve the selected Workshop draft before building.')
    from .construction import build
    return build(c, folder, identity)
