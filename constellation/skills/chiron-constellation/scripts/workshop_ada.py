"""Lovelace boundary adapter. Horus owns the journal, Parallax cast and decision receipts."""
import json
from governor import successor, fingerprint


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def repeated_comparison(value, previous, arch):
    """Same finite question and observations after a blind pair cannot change the answer."""
    if not isinstance(value, dict) or 'comparison' not in value:
        return None
    for previous_input, result in zip(previous, previous[1:]):
        if (result['operator'] == arch and result['value']['blind_pairs']
                and canonical(previous_input['value']['comparison']) == canonical(value['comparison'])):
            return result['ticket']
    return None


def joined(value, coverage):
    """A checkable cross-feature scenario carries a common input through actual rule IDs."""
    witness = value.get('joined')
    if not isinstance(witness, dict):
        return False
    if not all(str(witness.get(k) or '').strip() for k in ('input','expected','counterexample')):
        return False
    path = witness.get('path')
    return (isinstance(path,list) and all(isinstance(x,str) for x in path)
            and set(path) <= {i for ids in coverage.values() for i in ids}
            and all(set(ids).intersection(path) for name,ids in coverage.items() if name!='ROOT')
            and witness['expected'] != witness['counterexample'])


def unmet(code, value, proposed, rail):
    if not isinstance(value,dict) or proposed in ('ask','return'):
        return None
    if proposed == 'draft':
        coverage = value['coverage']
        if len(set(coverage)-{'ROOT'}) >= 2 and not joined(value,coverage):
            return dict(mode='TRACE', target=rail.DAEDALUS, proposed=proposed,
                        reason='Feature coverage does not bind a shared input, rule path, expected recipient effect and a competing outcome.',
                        coverage=coverage)
    if code == rail.HECATE and proposed == rail.RULES and value.get('unresolved_cases'):
        return dict(mode='CHALLENGE',target=rail.JANUS,proposed=proposed,
                    reason='Resolve the explicit outstanding cases before lowering.')
    if code == rail.JANUS and value.get('missing_cases') and proposed not in (rail.HECATE,rail.ARCH):
        return dict(mode='EXPAND',target=rail.HECATE,proposed=proposed,
                    reason='Enumerate the named missing behaviors before continuing.')
    return None


def validate_transfer(value, transfer, code, rail, previous, nxt):
    if nxt == 'ask':
        return
    if transfer and transfer['target']==rail.DAEDALUS and 'coverage' in transfer:
        if not joined(value, transfer['coverage']):
            raise ValueError('return joined with input, path (rule IDs touching each feature), expected and a distinct counterexample')
    if code==rail.JANUS and nxt=='draft':
        traces=[x for x in previous if x['operator']==rail.DAEDALUS and 'joined' in x['value']]
        if traces and any('draft' in x['value'] for x in previous):
            last=traces[-1]
            if (value.get('trace_ticket')!=last['ticket'] or not joined(value,value['coverage'])
                    or not str(value.get('resolution') or '').strip()):
                raise ValueError('bind trace_ticket, resolution and a current joined witness before closing')


class Boundary:
    """One synchronous Workshop step. Observe delivery to the adapter, never infer model reasoning."""

    def __init__(self, code, recipient, previous, rail):
        self.code, self.recipient, self.previous, self.rail = code, recipient, previous, rail
        self.prior = canonical(previous)
        self.events = []
        self.counsel = None
        self.receipt = None
        self.trigger = 'resolve the proposed successor before dispatch' if previous else None
        if code == rail.HECATE:
            self.trigger = 'check explicit unresolved cases before lowering'
        elif code == rail.ARCH:
            self.trigger = 'separate finite rivals or return a blind pair'
        elif previous and previous[-1]['operator'] == rail.ARCH:
            self.trigger = 'reconcile the returned comparison before continuing'
        elif code == rail.JANUS and previous:
            self.trigger = 'check named missing cases before advancing'

    def context(self):
        if not self.trigger:
            return {}
        return {'branch': dict(caller=self.previous[-1]['ticket'] if self.previous else None, question=self.trigger)}

    def observe(self, ticket, revision):
        self.ticket, self.revision = ticket, revision
        self.node = ticket + '/input'
        # Freeze the sole observable duty before delivery. Unknown reliability and
        # utility remain full intervals, so a successful read cannot earn reinforcement.
        self.plan = {self.node: dict(children=[], recipient=self.recipient, selected=self.code,
                                     alternatives=[self.code, 'hold'], model=None,
                                     bounds={self.code: [0, 1], 'hold': [0, 1]}, tolerance=0,
                                     probability=[0, 1000], floor=1)}
        plan = {self.node: (None, self.recipient)}
        self.event('send')
        return {'delivered': 'read'}, {'read': False}, plan, lambda: self.events

    def event(self, action, **kw):
        self.events.append(dict(epoch=self.ticket, revision=self.revision, ticket=self.node,
                                node=self.recipient, action=action, **kw))

    def receive(self, frame):
        if (frame['ticket'], frame['revision'], frame['operator'], frame['recipient']) != (
                self.ticket, self.revision, self.code, self.recipient):
            raise ValueError('stale Workshop handoff')
        self.event('start')
        inputs = {k: frame['read_reference'](v) for k, v in frame['inputs'].items()}
        if canonical(inputs['previous']) != self.prior:
            raise ValueError('changed Workshop predecessor')
        locator = frame['inputs']['previous']['sha256']
        self.event('finish', passed=True, evidence=locator)
        self.receipt = dict(node=self.node, revision=self.revision, recipient=self.recipient,
                            action=self.code, children=[], verified=True, hit=True, join=True,
                            locator=locator)
        self.event('ack')
        self.events.append('seal')
        return inputs

    def evidence(self, ticket, revision):
        if not self.receipt or (ticket, revision) != (self.ticket, self.revision):
            return None
        return dict(ticket=self.ticket, revision=self.revision, operator=self.code,
                    root=self.node, plan=self.plan, receipts=[self.receipt],
                    scope='verified reference read at the Workshop adapter only')

    def checkpoint(self, code, frame):
        """Deterministic Ada policy at an actual branch, separate from worker testimony."""
        if code != 'ada.checkpoint' or frame['operator'] != self.code:
            raise ValueError('wrong checkpoint')
        reply = dict(ticket=frame['ticket'], consumed=True, current=True,
                     policy='Governer/v1', epochal='settled specification',
                     imminent=frame['output'])
        if frame['phase'] == 'select':
            branch = frame['read_reference'](frame['branch'])
            if branch != self.context()['branch']:
                raise ValueError('wrong caller')
            return dict(reply, decision='dispatch', evidence=branch)
        if frame['phase'] != 'review':
            raise ValueError('unexpected Ada phase')
        advice = frame['parallax']
        result = frame['result']
        prior = repeated_comparison(result['value'], self.previous, self.rail.ARCH)
        reason = None
        if advice['causal'] != 'PASS':
            reason = 'Reconcile the missing or conflicting input handoff before retry.'
        elif prior:
            reason = 'Prior blind comparison ' + prior + ' is unchanged. Change the observation or ask the owner.'
        if reason:
            return dict(reply, decision='repeat', counterexample=reason, evidence=reason,
                        next_trigger='changed evidence', reinforcement=False)
        proposal = result['continuation']
        constraint = unmet(self.code, result['value'], proposal, self.rail)
        observation = None
        if proposal=='draft' and not constraint and getattr(self,'polaris',None):
            observation = self.polaris.check(frame,result['value'],self.store)
            if observation['status']=='contradiction':
                constraint = dict(mode='TRACE', target=self.rail.DAEDALUS, proposed=proposal,
                                  reason='The independent recipient contradicted the predicted effect. Reopen the join.',
                                  coverage=result['value']['coverage'])
        terminal = proposal in ('return', 'ask')
        determined = None
        options = [proposal]
        if constraint:
            options = [constraint['target']]
        elif not terminal:
            fresh_join = (self.code == self.rail.DAEDALUS and proposal == self.rail.JANUS
                          and self.previous and isinstance(result['value'],dict)
                          and self.previous[-1]['operator']==self.rail.JANUS
                          and isinstance(self.previous[-1]['value'],dict)
                          and self.previous[-1]['value'].get('coverage')
                          and joined(result['value'],self.previous[-1]['value']['coverage'])
                          and not any(x['value'].get('joined') == result['value']['joined']
                                      for x in self.previous if isinstance(x['value'],dict)))
            if fresh_join or self.code in (self.rail.RULES, self.rail.ARCH) or proposal == self.rail.ARCH:
                determined = ('validated new joined witness requires Janus' if fresh_join
                               else 'registered SpecGen finite step')
            elif self.code == self.rail.JANUS:
                options += [self.rail.HECATE, self.rail.DAEDALUS]
            elif self.code == self.rail.HECATE:
                options.append(self.rail.JANUS)
        if advice['trajectory'] == 'TROUGH':
            determined = None
        if not self.remaining:
            options = [x for x in options if x == proposal]
        if observation and observation['status']=='hold':
            options=[]
        question = dict(caller=self.ticket, phase='review', revision=self.revision,
                        scope=frame['scope'], attempt=frame['attempt'], address=frame['address'],
                        current=self.code, previous=self.previous, proposed=proposal,
                        proposal=result['value'], selection=frame.get('selection'),
                        options=list(dict.fromkeys(options)), parallax=advice,
                        constraint=constraint, remaining=self.remaining, spent=self.spent,
                        terminal=terminal, determined=determined, **self.profile)
        if observation:
            question['polaris']=observation
        decision = successor(question, self.counsel)
        refs = dict(question=self.store('ada.question',question),
                    disposition=self.store('ada.continuation',decision))
        if decision['status'] != 'authorized':
            return dict(reply, decision='blocked', evidence=dict(reason=decision['reason'], **refs),
                        new_premise=decision['binding'], reinforcement=False)
        target = decision['target']
        if 'reply' in decision:
            judgment = dict(decision['reply']['value'],caller=self.ticket,
                            revision=self.revision,proposed=proposal)
            reply['judgment'] = judgment
            if target != proposal or decision.get('operand'):
                if not self.remaining:
                    return dict(reply,decision='blocked',new_premise=decision['binding'],
                                evidence=dict(reason='intervention limit',**refs),reinforcement=False)
                instruction = decision.get('operand') or judgment['reason']
                redirect = dict(mode=(constraint or {}).get('mode','REVIEW'),
                                target=target, proposed=proposal, caller=self.ticket,
                                reason=instruction, operand_sha256=fingerprint(instruction),
                                source=refs['disposition'])
                if constraint and 'coverage' in constraint:
                    redirect['coverage'] = constraint['coverage']
                reply['redirect'] = redirect
        return dict(reply, decision='accept', evidence=dict(next_trigger=target, **refs),
                    reinforcement=False)
