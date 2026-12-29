"""SpecGen Workshop. Host transport for registered, pre-build Horus steps."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from types import SimpleNamespace

import dispatch
from workshop_ada import Boundary, repeated_comparison, validate_transfer
from audit_session import audit


def load_rail(package):
    modules = dispatch.verify(package)
    source = Path(package)/modules['specgen']['files']['specgen.py']['path']
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != modules['specgen']['files']['specgen.py']['sha256']:
        raise ValueError('changed SpecGen source')
    ns = dict(__file__=str(source), __name__='registered_specgen')
    exec(compile(data, str(source), 'exec'), ns)
    return SimpleNamespace(**ns), modules

ROOT = Path(__file__).resolve().parents[3]
TASKS = {
    'janus.compare': 'Keep shared duties. Return rivals and a concrete observation that separates them.',
    'hecate.sentences': 'Return sentences with given, action and expected effect, exclusions and remaining gaps. Supply nonempty preserve and residual explanations even when no gaps remain.',
    'megistus.rules': 'Return draft rules keyed to those sentences. Identify what cannot become a rule.',
    'daedalus.construct': 'Attempt direct A to Z. Return available, required, recipient, path and challenge. Preserve owner authority. Supply worlds for an exact collision check when available.',
    'megistus.cases': 'Return positive, adverse and invariant examples for each draft rule.',
    'archimedes.distinguish': 'Compute finite distinctions from the prior comparison.'
}
STOPS = ('ask', 'draft')


def package_at(path):
    if path:
        return Path(path).resolve()
    pkg = ROOT / 'runs/package'
    if not (pkg/'references/patrons/specgen/specgen.py').exists():
        sys.path.insert(0, str(ROOT / 'recovery'))
        from materialize import materialize
        materialize()
    return pkg


def exchange(folder, request):
    """One ticket per question. The host writes one JSON answer and echoes its ticket."""
    name = request['ticket']
    target = folder / (name + '.request.json')
    answer = folder / (name + '.reply.json')
    tmp = target.with_suffix('.tmp')
    tmp.write_text(json.dumps(request, indent=2, ensure_ascii=False), encoding='utf8')
    tmp.replace(target)
    print('READ', target, 'ANSWER', answer, flush=True)
    while True:
        if answer.exists():
            try:
                return json.loads(answer.read_text(encoding='utf-8-sig'))
            except json.JSONDecodeError:
                pass  # the host may still be writing
        time.sleep(.25)


def luna_exchange(folder, request):
    import swarm
    import telemetry
    ticket = request['ticket']
    path = folder/(ticket+'.reply.json')
    if path.exists():
        raise ValueError('prewritten Luna answer')
    prior = sorted(folder.glob(ticket+'.rejected-*.json'))
    context = dict(request)
    if prior:
        context.update(rejected=json.loads(prior[-1].read_bytes()),
                       reason=prior[-1].with_suffix('.txt').read_text(encoding='utf8'))
    guide = (Path(__file__).resolve().parents[1]/'references/workshop.md').read_text(encoding='utf8')
    for key in ('procedure','rules'):
        if request.get(key) and Path(request[key]).is_file():
            context[key] = Path(request[key]).read_text(encoding='utf8')
    if request['operator'] in TASKS:
        guide += ('\nSupply structured value, top-level why and next. Valid next values '
                  + ', '.join((*TASKS,*STOPS)) + '. Use ask for unresolved owner decisions.')
    else:
        guide += '\nReturn only ticket, binding and value with the requested decision.'
    base = folder/(ticket+'.turn-'+str(len(prior)))
    (folder/(ticket+'.request.json')).write_text(json.dumps(request),encoding='utf8')
    observation = telemetry.inbox_start(context)
    result = swarm.invoke(base, context, guide)
    telemetry.inbox_return(observation,result)
    if 'files' in result:
        raise ValueError('Workshop cannot stage files')
    answer = {k:result[k] for k in ('ticket','value','why','next') if k in result}
    with path.open('x',encoding='utf8') as out:
        json.dump(answer,out)
    return answer


def reject_file(folder, ticket, attempt, reason):
    rejected = folder / f'{ticket}.rejected-{attempt+1}.json'
    (folder / f'{ticket}.reply.json').rename(rejected)
    rejected.with_suffix('.txt').write_text(reason, encoding='utf8')
    print('CORRECT', ticket, reason, 'preserved', rejected, flush=True)


def resume_premise(folder, answer):
    """Join an audited question to the new owner answer in a fresh commission."""
    folder = Path(folder)
    last = audit(folder)['exchanges'][-1]
    def read(key):
        return json.loads((folder/'refs'/key).read_bytes())
    request, result = read(last['request']), read(last['reply'])
    if result['continuation'] != 'ask' or not answer.strip():
        raise ValueError('expected an audited owner question and a nonempty answer')
    return json.dumps(dict(premise=read(request['inputs']['premise']['sha256']),
                           prior=read(request['inputs']['previous']['sha256']),
                           ticket=last['ticket'], reply=last['reply'], question=result['value'],
                           owner_answer=answer), ensure_ascii=False)


def start(package, folder, premise, first, respond=exchange, *, consultation=None, review=exchange, resume=None, polaris=None, lightboard=None):
    rail, modules = load_rail(package)
    if not premise.strip() or first not in (rail.JANUS, rail.HECATE, rail.DAEDALUS):
        raise ValueError('Supply a premise and an intake operation')
    strict = True
    authority = hashlib.sha256(premise.encode()).hexdigest()
    if polaris and polaris.revision != authority:
        raise ValueError('Polaris authority mismatch')
    manifest = dict(commission='workshop', execution='workshop', authority=authority,
                    cards=['draft'], crossings=[])
    folder = Path(folder).resolve()
    if resume is None:
        folder.mkdir(parents=True, exist_ok=False)
    else:
        if consultation or not isinstance(resume,str) or not resume.strip():
            raise ValueError('supply a new observation for the suspended Workshop')
        audit(folder, suspended=True)
    binding = folder/'polaris.binding'
    if resume is None and polaris:
        binding.write_text(polaris.binding, encoding='ascii')
    if (binding.read_text(encoding='ascii') if binding.exists() else None) != getattr(polaris,'binding',None):
        raise ValueError('changed Polaris reader')

    def counsel(q, review=review):
        if (folder/(q['ticket']+'.reply.json')).exists():
            raise ValueError('prewritten review')
        return dispatch.lightboard_link.exchange('workshop.review', q, lambda data: review(folder, data))

    def actor(code, frame):
        if frame['phase'] != 'execute' or code not in TASKS:
            raise RuntimeError('unbound Workshop request ' + code)
        selection = frame['read_instruction']()
        inputs = boundary.receive(frame) if strict else {
            k: frame['read_reference'](v) for k, v in frame['inputs'].items()}
        request = dict(ticket=frame['ticket'], operator=code, selection=selection,
                       inputs=inputs, task=TASKS[code], procedure=frame['procedure'],
                       rules=frame.get('standing_rules'), contract=frame.get('reply_contract'))
        if consultation:
            request['task'] += (' Read-only Genesis consultation. Answer the bound question in value.finding. '
                                'Include required Patron fields and recommend a normal next operation. No authority to edit or release.')
        if transfer:
            request['task'] += ' Ada intervention. ' + transfer['reason']
            if transfer['target']==rail.DAEDALUS and 'coverage' in transfer:
                request['task'] += (' Trace one cross-feature failure in the proposed draft. Include value.joined '
                                    '{input, path:[rule IDs touching each feature], expected, counterexample}. '
                                    'Use an actual competing outcome. Return to Janus or supply a comparison.')
        if code==rail.JANUS and any(x['operator']==rail.DAEDALUS and 'joined' in x['value'] for x in previous):
            request['task'] += (' Challenge the latest Daedalus trace. If obligations change, revisit Hecate and lower '
                                'the complete rule set and cases. To close include value.trace_ticket (Daedalus ticket), '
                                'resolution, joined with current rule IDs, and incorporate the example into draft.')
        if code == 'archimedes.distinguish':
            comparison = inputs['previous'][-1]['value']['comparison']
            arch = rail.utility(package, modules, 'archimedes', 'archimedes.py')
            value, nxt, why = (polaris.compare(rail,arch,comparison) if polaris
                               else rail.distinguish(arch, comparison))
            answer = dict(ticket=frame['ticket'], value=value, why=why, next=nxt)
        else:
            answer = dispatch.lightboard_link.exchange('workshop.reply', request, lambda data: respond(folder, data))
        for attempt in range(3):
            try:
                if (not isinstance(answer, dict) or answer.get('ticket') != frame['ticket']
                        or not answer.get('value') or not str(answer.get('why', '')).strip()
                        or answer.get('next') not in (*TASKS, *STOPS)):
                    raise ValueError('missing result, reason, valid next operation or matching ticket')
                if code != rail.ARCH and isinstance(answer['value'], dict) and 'comparison' in answer['value']:
                    if answer['next'] == 'ask':
                        raise ValueError('resolve the owner question before supplying a comparison')
                    answer['next'] = rail.ARCH
                if code != rail.ARCH and isinstance(answer['value'],dict):
                    rail.validate(code, answer['value'], answer['next'], inputs['previous'])
                    if consultation and not str(answer['value'].get('finding') or '').strip():
                        raise ValueError('missing consultation finding')
                    validate_transfer(answer['value'],transfer,code,rail,previous,answer['next'])
                elif code != rail.ARCH and (first == rail.DAEDALUS or consultation or answer['next']=='draft'):
                    raise ValueError('structured result required')
                if code == rail.DAEDALUS and isinstance(answer['value'],dict) and 'worlds' in answer['value']:
                    tool = rail.utility(package, modules, 'daedalus', 'scripts/handshake.py')
                    answer['value']['collision'] = tool.collision(answer['value']['worlds'])
                break
            except ValueError as error:
                if respond not in (exchange, luna_exchange) or code == rail.ARCH or attempt == 2:
                    raise
                # The actor has not returned yet. Preserve rejected input under the live ticket.
                reject_file(folder, frame['ticket'], attempt, str(error))
                answer = dispatch.lightboard_link.exchange('workshop.reply', request, lambda data: respond(folder, data))
        if isinstance(answer.get('skills'), list):
            for event in answer['skills']:
                dispatch.telemetry.skill(event)
        extra = {}
        if consultation and answer['next']!=rail.ARCH:
            extra.update(recommendation=answer['next'],caller=consultation['ticket'])
            answer['next']='return'
        if transfer:
            from governor import fingerprint
            received = inputs['ada_transfer']
            if received != transfer or fingerprint(received['reason'])!=received['operand_sha256']:
                raise ValueError('changed instruction at recipient')
            extra['instruction_read'] = fingerprint(received['reason'])
        if strict and repeated_comparison(answer['value'], previous, rail.ARCH):
            extra['stall'] = 'unchanged blind comparison'
        return dict(**extra, ticket=answer['ticket'], actor=frame['recipient'], current=True, revision=frame['revision'],
                    consumed=True, output=frame['output'], value=answer['value'],
                    evidence=answer['why'], continuation=answer['next'])

    routes = json.loads((dispatch.REF/'pantheon-rail.json').read_bytes())['workshop']
    actors = {k: actor for k in ('janus', 'triple-hecate', 'trismegistus', 'daedalus', 'archimedes')}
    if strict:
        def checkpoint(op, frame):
            return boundary.checkpoint(op, frame)
        actors['lovelace'] = checkpoint
    run = dispatch.bind(package, manifest, folder, actors,
                        tools=lambda *_: ['filesystem'],resume=resume is not None,lightboard=lightboard)
    try:
        # Build pins remain immutable. Workshop uses the registered reciprocal revisions.
        for name in ('daedalus', 'janus', 'triple-hecate', 'archimedes'):
            run.entries[name] = str(Path(package)/modules[name]['entry'])
        run.book['operators'].update(routes)
        previous, needs, code = [], [], first
        coaching = None
        transfer = None
        interventions = 0
        spent = []
        if resume is not None:
            from governor import successor, fingerprint
            saved = run.state['suspended']
            pending = run.read(saved)
            links = pending['review']['evidence']
            original = run.read(links['question'])
            if original['revision']!=authority or original.get('parent') or not original['remaining']:
                raise ValueError('stale or ineligible resumption')
            caller = pending['ticket']
            key = fingerprint([caller, resume.strip()])
            claim = folder/('resolve-'+caller)
            if key in run.state.get('resolutions',{}):
                raise ValueError('unchanged resumption evidence')
            with claim.open('x') as lock:
                lock.write(key)
            renewed = dict(original,phase='resume',suspended=saved,observation=resume.strip())
            if original.get('polaris',{}).get('status')=='hold':
                # Text authorizes reconsideration only. Require a new independent read at draft.
                renewed['options']=[rail.DAEDALUS]
            decision = successor(renewed,counsel)
            resolution = run.put('workshop.resolution',dict(request=renewed,decision=decision))
            run.state.setdefault('resolutions',{})[key]=resolution
            if decision['status']!='authorized' or decision['target'] in STOPS:
                run.save()
                claim.rename(folder/('held-'+key))
                raise RuntimeError('still suspended')
            result = pending['result']
            code = decision['target']
            operand = decision.get('operand') or decision['reply']['value']['reason']
            transfer = dict(mode='RESUME',target=code,proposed=original['proposed'],caller=caller,
                            reason=operand,operand_sha256=fingerprint(operand),source=resolution)
            if original.get('constraint') and 'coverage' in original['constraint']:
                transfer['coverage']=original['constraint']['coverage']
            previous = pending['prior']+[dict(operator=original['current'],ticket=caller,
                                             value=result['value'],why=result['evidence'])]
            needs = [pending['address']]
            spent = pending['spent']+[operand]
            interventions = len(spent)
            run.state.setdefault('resumed',{})[caller]=resolution
            del run.state['suspended']
            run.save()
        while code not in STOPS and code!='return':
            i = len(previous) + 1
            address = f'Workshop/ROOT/{i:02}'
            node = dict(run.book['operators'][code], operator=code, address=address,
                        requires=needs, job='Workshop', scope='ROOT', position=i)
            run.local.ticket, run.local.address = None, address
            inputs = dict(premise=premise, previous=previous)
            patron = node['recipient']
            inputs['profile'] = modules[patron]['commit']
            inputs['rail'] = modules['specgen']['commit']
            if strict:
                inputs['required_fields'] = list(rail.FIELDS.get(code, ()))
            if code == rail.HECATE:
                # Legis cuts Hecate to charter and hard rules, so carry the reciprocal section too.
                text = Path(run.entries[patron]).read_text(encoding='utf8')
                inputs['handoff'] = text.split('## Interoperation', 1)[1].split('\n## ', 1)[0].strip()
            if code == 'daedalus.construct':
                inputs['doctrine'] = (Path(run.entries[patron]).parent/'references/doctrine.md').read_text(encoding='utf8')
            context = {}
            if strict:
                boundary = Boundary(code, patron, previous, rail)
                boundary.polaris = polaris
                boundary.store = run.put
                boundary.remaining = 4 - interventions
                boundary.spent = list(spent)
                boundary.profile = dict(
                    premise=premise, parent=consultation and consultation['ticket'],
                    procedure=str(Path(package)/modules['lovelace']['entry']),
                    profile=modules['lovelace']['commit'],
                    task='Apply Lovelace to the requested continuation. The input receipt covers transport only. '
                         'Check authority, actual change, downstream use and branch history. '
                         'Return ticket and value with move (continue, hold or an exact available option), '
                         'conflicts (list), reason, expected, alternative and next_trigger. '
                         'For a recurring target give a new concrete operand and delta identifying the '
                         'changed evidence or deciding question. Hold when exhausted. Never authorize a build.')
                if not consultation:
                    boundary.counsel=counsel
                run.binding[code] = {'parallax_observer': boundary.observe}
                run.binding['ada.checkpoint'] = {'parallax': boundary.evidence}
                # Keep the first finite comparison on the existing rule path.
                # Semantic first returns must receive Ada review even when clean.
                context = boundary.context()
            if transfer:
                inputs['ada_transfer']=transfer
            if coaching:
                inputs['coaching'] = coaching
                context['counterexample'] = coaching
            frame, result, review = run.perform(node, 'workshop', authority, context, inputs)
            if review.get('decision') != 'accept':
                run.record_step(frame, result, status='rejected')
                run.retire(frame, result, review['decision'])
                if (review['decision'] == 'repeat' and review.get('counterexample')
                        and result.get('stall') and not coaching):
                    run.retry(node, 'workshop')
                    coaching = review
                    continue
                run.state['suspended'] = run.put('workshop.suspended', dict(
                    ticket=frame['ticket'], address=address, revision=authority, review=review,
                    result=result, prior=previous, spent=spent))
                run.save()
                raise RuntimeError('unsettled Workshop step ' + address + ': ' + str(review.get('evidence')))
            coaching = None
            run.accept(frame, result)
            run.record_step(frame, result)
            run.retire(frame, result, 'workshop')
            previous.append(dict(operator=code, ticket=frame['ticket'], value=result['value'],
                                 why=result['evidence']))
            needs, code = [address], result['continuation']
            transfer = review.get('redirect')
            if transfer:
                spent.append(transfer['reason'])
                interventions += 1
                if interventions > 4:
                    raise RuntimeError('Workshop intervention allowance exhausted; hold for owner review')
                row=next(x for x in reversed(run.state['ledger']) if x['ticket']==frame['ticket'] and x['phase']=='review')
                transfer=dict(transfer,receipt=row['ada_receipt'])
                code=transfer['target']
        report = audit(folder)
        from run_report import snapshot
        if consultation:
            snapshot(folder)
            if code!='return':
                raise RuntimeError('unsettled consultation')
            return dict(caller=consultation['ticket'],steps=previous,recommendation=result['recommendation'],
                        audit=report['last_line_sha256'])
        if strict and code == 'draft':
            (folder/'draft.md').write_bytes(previous[-1]['value']['draft'].encode('utf8'))
        snapshot(folder)
        print(json.dumps(dict(workshop=code, last=previous[-1], build=False,
                              audit=report), ensure_ascii=True))
    finally:
        if run.lightboard and lightboard is None:
            run.lightboard.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('premise', type=Path)
    parser.add_argument('session', type=Path)
    parser.add_argument('--answer-to', type=Path, help='prior audited ask session, premise file now contains the owner answer')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--polaris-reader',type=Path,help='Dedicated trusted observer exchange directory')
    parser.add_argument('--resume-observation',type=Path,help='new evidence for a suspended Workshop')
    parser.add_argument('--first', choices=['daedalus.construct', 'janus.compare', 'hecate.sentences'], default='daedalus.construct')
    parser.add_argument('--luna',action='store_true',help='Use a fresh Codex Luna worker per Patron request')
    args = parser.parse_args()
    transport = luna_exchange if args.luna else exchange
    text = args.premise.read_text(encoding='utf-8-sig')
    if args.answer_to:
        text = resume_premise(args.answer_to, text)
    policy=None
    if args.polaris_reader:
        from polaris import Polaris
        reader=args.polaris_reader.resolve(strict=True)
        if not reader.is_dir() or reader.is_relative_to(args.session.resolve()):
            parser.error('Use a separate trusted observer directory')
        def observe(request):
            if (reader/(request['ticket']+'.reply.json')).exists():
                raise ValueError('prewritten observation')
            return exchange(reader,request)
        policy=Polaris(hashlib.sha256(text.encode()).hexdigest(),str(reader),observe)
    start(package_at(args.package), args.session, text, args.first, transport, review=transport, polaris=policy,
          resume=args.resume_observation.read_text(encoding='utf8') if args.resume_observation else None)
