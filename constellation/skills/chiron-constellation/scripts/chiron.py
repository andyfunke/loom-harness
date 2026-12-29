"""Chiron admission. Handlers are supplied by the host, never by the model."""
from governor import PIN, authorize, fingerprint


class Withheld(RuntimeError):
    def __init__(self, decision):
        self.decision = decision
        super().__init__(decision['reason'])


def admit(caller, revision, proposed, options, *, phase='admit', evidence=None,
          rule=None, counsel=None, parent=None):
    request = dict(caller=caller, revision=revision, phase=phase, proposed=proposed,
                   options=options, evidence=evidence, parent=parent, source=PIN['commit'])
    decision = authorize(request, rule=rule, counsel=counsel)
    return dict(request=request, decision=decision)


def realize(packet, handlers, record):
    request, decision = packet['request'], packet['decision']
    if decision['binding'] != fingerprint(request) or request['source'] != PIN['commit']:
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
