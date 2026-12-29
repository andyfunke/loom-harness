"""Optional host bindings for Luna, Lightboard and explicit clients. Handlers are supplied by the host, never by the model."""
from pathlib import Path
import hashlib
import json

SOURCE = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def authorize(request, *, rule=None, counsel=None):
    """One decision per occurrence. The host supplies capability-filtered operands.

    A rule is a reference to a determinate duty, never a worker's suggestion.
    The host must persist this return and consume its effective target BEFORE acting.
    """
    key = fingerprint(request)
    options = request['options']
    target = request['proposed']
    base = dict(binding=key, caller=request['caller'], phase=request['phase'],
                revision=request['revision'], proposed=target)

    def suspend(reason, **extra):
        return dict(base, status='held', reason=reason, **extra)

    if not options:
        return suspend('no eligible action')
    if rule:
        if list(options) != [target]:
            raise ValueError('rule does not determine this transition')
        return dict(base, status='authorized', target=target, rule=rule)
    if not counsel:
        return suspend('missing Lovelace binding')
    child = dict(request, binding=key, ticket=key, operator='ada.checkpoint')
    reply = counsel(child)
    if fingerprint(request) != key:
        raise ValueError('changed occurrence during counsel')
    if not isinstance(reply, dict) or reply.get('ticket') != key:
        return suspend('unbound Ada reply')
    answer = reply.get('value')
    if not isinstance(answer, dict) or not all(
            isinstance(answer.get(k), str) and answer[k].strip()
            for k in ('move','reason','expected','alternative','next_trigger')
    ) or not isinstance(answer.get('conflicts'), list):
        return suspend('incomplete Ada disposition', reply=reply)
    move = answer['move']
    selected = target if move == 'continue' else move
    if move == 'hold':
        return suspend(answer['reason'], reply=reply)
    if selected not in options or (selected == target and answer['conflicts']):
        return suspend('unavailable or conflicting continuation', reply=reply)
    operand = answer.get('operand', '')
    if not isinstance(operand, str):
        return suspend('invalid instruction', reply=reply)
    return dict(base, status='authorized', target=selected, operand=operand, reply=reply)


class Withheld(RuntimeError):
    def __init__(self, decision):
        self.decision = decision
        super().__init__(decision['reason'])


def admit(caller, revision, proposed, options, *, phase='admit', evidence=None,
          rule=None, counsel=None, parent=None):
    request = dict(caller=caller, revision=revision, phase=phase, proposed=proposed,
                   options=options, evidence=evidence, parent=parent, source=SOURCE)
    decision = authorize(request, rule=rule, counsel=counsel)
    return dict(request=request, decision=decision)


def realize(packet, handlers, record):
    request, decision = packet['request'], packet['decision']
    if decision['binding'] != fingerprint(request) or request['source'] != SOURCE:
        raise ValueError('stale Chiron binding')
    expected = authorize(request, rule=decision.get('rule'),
                         counsel=(lambda _: decision['reply']) if 'reply' in decision else None)
    if decision['status'] == 'authorized' and decision != expected:
        raise ValueError('altered Chiron disposition')
    record(packet)
    if decision['status'] != 'authorized':
        raise Withheld(decision)
    target = decision['target']
    if target not in request['options'] or target not in handlers:
        raise ValueError('unavailable Chiron target')
    return handlers[target](request['options'][target], decision.get('operand'))
