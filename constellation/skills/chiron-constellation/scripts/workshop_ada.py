"""Lovelace boundary adapter. Horus owns the journal, Parallax cast and decision receipts."""
import json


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


def intervention(code, value, proposed, rail):
    if proposed in ('ask','return'):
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


def informed(value, proposed, rail):
    if not isinstance(value,dict) or not all(isinstance(value.get(k),str) and value[k].strip()
            for k in ('move','reason','expected','alternative','next_trigger')) or not isinstance(value.get('conflicts'),list):
        raise ValueError('incomplete semantic judgment')
    move=value['move']
    if move=='continue' and not value['conflicts']:
        return None
    if move not in (rail.JANUS,rail.HECATE,rail.DAEDALUS):
        raise ValueError('unresolved conflict or unbound movement')
    return dict(mode='REVIEW',target=move,proposed=proposed,reason=value['reason'],expected=value['expected'])


class Boundary:
    """One synchronous Workshop step. Observe delivery to the adapter, never infer model reasoning."""

    def __init__(self, code, recipient, previous, rail):
        self.code, self.recipient, self.previous, self.rail = code, recipient, previous, rail
        self.prior = canonical(previous)
        self.events = []
        self.counsel = None
        self.receipt = None
        self.trigger = None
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
                     policy='Workshop boundary rule', epochal='settled specification',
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
        if advice['causal'] != 'PASS' or advice['verdict'] == 'FAIL':
            reason = 'Reconcile the missing or conflicting input handoff before retry.'
        elif prior:
            reason = 'Prior blind comparison ' + prior + ' is unchanged. Change the observation or ask the owner.'
        if reason:
            return dict(reply, decision='repeat', counterexample=reason, evidence=reason,
                        next_trigger='changed evidence', reinforcement=False)
        redirect = intervention(self.code, result['value'], result['continuation'], self.rail)
        proposed=result['continuation']
        if not redirect and proposed in ('draft',self.rail.RULES) and self.counsel:
            judgment=self.counsel(self.ticket,result)
            reply['judgment']=judgment
            if judgment.get('move')=='hold':
                return dict(reply,decision='blocked',evidence=judgment,new_premise=judgment,reinforcement=False)
            redirect=informed(judgment,proposed,self.rail)
            if redirect and redirect['target']==self.rail.DAEDALUS and proposed=='draft':
                redirect['coverage']=result['value']['coverage']
        if redirect:
            return dict(reply, decision='accept', redirect=dict(redirect,caller=self.ticket),
                        evidence=dict(reason=redirect['reason'],reference=advice['reference'],
                                      next_trigger=redirect['target']), reinforcement=False)
        return dict(reply, decision='accept', evidence=dict(
            reference=advice['reference'], causal=advice['causal'], verdict=advice['verdict'],
            next_trigger=result['continuation'], reason='Input joined. Continue to the named recipient.'),
            reinforcement=False)
