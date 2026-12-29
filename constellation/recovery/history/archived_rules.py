"""Shared Ada bindings and pinned Horus integration."""
import hashlib
import json
import time
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(',', ':')).encode())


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
        if list(options) != [target] or request.get('requires_change'):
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
    if selected in request.get('requires_change', []):
        if not operand.strip() or not isinstance(answer.get('delta'), str) or not answer['delta'].strip():
            return suspend('missing changed question or observation', reply=reply)
        if operand.strip() in request.get('spent', []):
            return suspend('unchanged spent instruction', reply=reply)
    return dict(base, status='authorized', target=selected, operand=operand, reply=reply)


def route(facts, advice):
    """Only select from a host's frozen, read-only alternatives. Never resend an effect."""
    if facts.get('changed'):
        return 'REBIND', 'hold'
    if facts.get('regression'):
        return 'PROTECT', 'hold'
    if advice['causal'] != 'PASS' or advice['verdict'] == 'FAIL':
        return 'RECONCILE', 'hold'
    if facts.get('remaining') is not None and facts['cost'] > facts['remaining']:
        return 'CONSERVE', 'hold'
    if facts.get('rival'):
        return 'CHALLENGE', 'distinguish'
    if facts.get('saturated'):
        return 'SATURATED', 'inspect'
    flow = advice['trajectory']
    if flow == 'TRACE':
        return flow, 'trace'
    if flow == 'CAPTURE':
        return flow, 'capture'
    if flow == 'TROUGH':
        return flow, 'alternate'
    if flow == 'OBSERVE' and facts.get('required'):
        return flow, 'observe'
    return flow, 'continue'


def successor(request, counsel):
    """Return an evidence-bound decision for a settled, possibly nested operation."""
    proposal = request['proposed']
    history = request['previous']
    # A prior call to the same Patron in an unrelated role is not a retry.
    # Require a delta on a recurring directed edge, including A -> B -> A -> B.
    prior_targets = {b['operator'] for a,b in zip(history,history[1:])
                     if a['operator']==request['current']}
    request = dict(request)
    if request['parallax']['causal'] != 'PASS':
        return authorize(dict(request, options=[]))
    if request.get('terminal'):
        return authorize(request, rule='terminal return to caller')
    if request.get('determined') and request['parallax']['trajectory'] != 'TROUGH':
        return authorize(request, rule=request['determined'])
    if history:
        prior_targets.add(history[0]['operator'])  # re-entering the original intake
    request['requires_change'] = [target for target in request['options']
                                  if target in prior_targets or target == request['current']]
    if request['parallax']['trajectory'] == 'TROUGH' and proposal not in request['requires_change']:
        request['requires_change'].append(proposal)
    return authorize(request, counsel=counsel)

PIN = {'commit': 'b169ae83953cbe1bd46dc6ffbaf6141b1f12dc71'}
