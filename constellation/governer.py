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


class Observation:
    def __init__(self, frame, actor):
        self.ticket = frame['ticket']
        self.revision = frame['revision']
        self.actor = actor
        self.op = frame['operator']
        self.node = self.ticket + '/return'
        self.events = []
        self.packet = None
        self.facts = {}
        self.plan = {self.node: dict(children=[],recipient=actor,selected=self.op,
            alternatives=[self.op,'hold'],model=None,bounds={self.op:[0,1],'hold':[0,1]},
            tolerance=0,probability=[0,1000],floor=1)}

    def event(self, action, **kw):
        self.events.append(dict(epoch=self.ticket,revision=self.revision,ticket=self.node,
                                node=self.actor,action=action,**kw))

    def observe(self, ticket, revision):
        if (ticket,revision) != (self.ticket,self.revision):
            raise ValueError('wrong observation')
        self.event('send')
        return {'returned':'read'}, {'read':False}, {self.node:(None,self.actor)}, lambda:self.events

    def finish(self, run, reply, facts):
        self.facts = facts
        # A receiver-side equality check, never a claim of model quality.
        ref = run.put('ada.return', dict(ticket=self.ticket,revision=self.revision,
                      operator=self.op,output=reply['output'],value=reply['value'],measurement=facts))
        if run.read(ref)['value'] != json.loads(json.dumps(reply['value'])):
            raise ValueError('changed return')
        self.event('finish',passed=True,evidence=ref['sha256'])
        self.event('ack')
        self.events.append('seal')
        receipt = dict(node=self.node,revision=self.revision,recipient=self.actor,
                       action=self.op,children=[],verified=True,hit=True,join=True,locator=ref['sha256'])
        self.packet = dict(ticket=self.ticket,revision=self.revision,operator=self.op,root=self.node,
                           plan=self.plan,receipts=[receipt],history=facts['history'],
                           alternative=facts.get('alternative',False),
                           scope='host receipt of bound return; downstream effect only as measured')


class Governor:
    def __init__(self, source, measure, counsel=None):
        self.source = Path(source)
        self.measure = measure
        self.counsel = counsel
        self.recheck = None
        self.live = {}

    def reader(self, ticket, revision):
        obs = self.live.get(ticket)
        return obs.packet if obs and obs.revision == revision else None

    def sample(self, run, request, reply):
        """Only compare settled observations of the same objective and revision."""
        facts = self.measure(request,reply)
        point = facts.pop('point')
        series = facts.pop('series', [request['operator'],request['scope'],request['address']])
        key = json.dumps([request['revision'],series],sort_keys=True)
        with run.lock:
            last = run.state.get('ada_windows',{}).get(key)
        facts['series'] = series
        facts['history'] = (last.get('history',[last['point']]) if last else []) + [point]
        if last:
            facts['predecessor'] = last['ticket']
        if 'population' in facts:
            facts['saturated'] = bool(last and facts['population']
                                      and last.get('population')==facts['population'])
        if 'probes' in facts:
            facts['rival'] = bool(facts['probes']) and all(a==b for a,b in facts['probes'])
        return facts

    def decide(self, frame):
        t = frame['ticket']
        phase = frame['phase']
        op = frame.get('operator')
        if phase == 'select':
            valid = digest(self.source.read_bytes()) == frame['revision']
            return dict(decision='dispatch' if valid else 'hold',
                        evidence='approved revision current' if valid else 'changed premise',
                        imminent=frame['output'],epochal=frame.get('job') or 'qualification')
        if phase != 'review':
            raise ValueError('unknown governance phase')
        obs = self.live[t]
        facts = obs.facts.copy()
        if digest(self.source.read_bytes()) != frame['revision']:
            facts['changed'] = True
        advice = frame['parallax']
        mode, move = route(facts,advice)
        reason = dict(mode=mode,move=move,observed=facts,parallax=advice['reference'],
                      next_trigger='new evidence or next settled boundary')
        decision = 'accept' if move == 'continue' else 'hold'
        # A single semantic boundary before release. Never let counsel overrule a hard stop.
        rejection = (op == 'examiner.independent' and facts.get('witness',{}).get('unsatisfied')
                     and facts['history'][-1] == [True,False,True])
        if move != 'hold' and (rejection or op == 'horus.root_join' or move != 'continue') and self.counsel:
            answer = self.counsel(frame,reason)
            reason['counsel'] = answer
            if rejection:
                # Accept only the finding. Horus consumes unsatisfied before any advancement.
                decision = 'accept' if answer['decision']=='heal' else 'hold'
                if decision=='accept':
                    reason['move']='heal'
            elif answer['decision'] == 'hold':
                decision = 'hold'
            elif move == 'continue' and answer['decision'] == 'accept':
                decision = 'accept'
            elif move != 'continue':
                # A worker message alone cannot discharge an exceptional route.
                child=answer.get('consultation',{}).get('steps',[])
                if (answer['decision']=='accept' and self.recheck and child
                    and answer.get('consumed_ticket')==child[-1]['ticket']
                    and digest(self.source.read_bytes())==frame['revision']):
                    fresh=self.recheck(frame,reason)
                    reason['recheck']=fresh
                    if fresh.get('witness') and fresh.get('point')==[True,True,True]:
                        decision='accept'
            else:
                raise ValueError('unsupported continuation')
        if decision=='hold':
            word = 'terminal_hold' if mode in ('CONSERVE','PROTECT','REBIND') else 'blocked'
            return dict(decision=word,new_premise=reason,evidence=reason,reinforcement=False)
        return dict(decision=decision,evidence=reason,reinforcement=False)


def governed(base, governor, Hold):
    """Extend the installed runner at its live handoff edges, retaining its scheduler."""
    class Run(base):
        def save(self):
            # The first checkpoint is written inside the pinned constructor.
            for n in range(9):
                try:
                    return super().save()
                except PermissionError:
                    if n==8:
                        raise
                    time.sleep(min(.02*2**n,.5))

        def validate_source(self):
            manifest = self.manifest
            return bool(self.receipts and self.standing_rules and self.packets and
                        self.state['identity']['authority'] == manifest['authority'] ==
                        digest(governor.source.read_bytes()) and
                        Path(self.spec_file()).read_bytes() == governor.source.read_bytes() and
                        set(manifest['cards']) <= self.packets.keys() and
                        self.binding['ada.checkpoint']['parallax'] == governor.reader)

        def _receipt_start(self, ledger):
            # Extend the existing startup exchange before its single native close.
            class Startup:
                def __getattr__(self, key):
                    return getattr(ledger,key)

                def close(proxy, exchange):
                    if exchange.id == 'start/chiron':
                        ok = self.validate_source()
                        ledger.check(exchange,'chiron.guards',ok,'invalid authority, graph or observer',
                                     'genesis admission')
                    ledger.close(exchange)
            super()._receipt_start(Startup())

        def __init__(self,*args,**kw):
            kw.setdefault('binding',{}).setdefault('ada.checkpoint',{})['parallax'] = governor.reader
            super().__init__(*args,**kw)
            dispatch = self.act
            def recipient(actor, op, frame):
                # Horus can service unrelated lanes while this actor is running.
                self.local.parent = self.live_parent(frame)
                try:
                    return dispatch(actor,op,frame)
                finally:
                    self.local.parent = None
            self.act = recipient
            if not self.validate_source():
                raise Hold('commission guard failure')

        def live_parent(self, frame):
            return governor.live.get(frame['ticket']) if frame['phase']=='execute' else None

        def invoke(self, actor, op, frame, phase):
            parent = getattr(self.local,'parent',None)
            if parent and op == 'hecate.enumerate' and parent.op != op:
                parent.forbidden = True
                raise Hold('nested enumeration outside the authorized lane')
            return super().invoke(actor,op,frame,phase)

        def frozen_hashes(self):
            hashes = {}
            for scope,item in self.state['born'].items():
                for path, expected in self.read(item['value'])['files'].items():
                    if self.file_sha(path) != expected:
                        raise Hold('changed frozen test ' + path)
                    hashes[path] = expected
            return hashes

        def _handoff(self, actor, op, frame, phase, request, rules, doctrine, ada_review,
                     binding, x, judge):
            args = actor,op,frame,phase,request,rules,doctrine,ada_review
            if phase != 'execute':
                return super()._handoff(*args,binding,x,judge)
            if x is None:
                raise Hold('missing native exchange')
            t = frame['ticket']
            if digest(governor.source.read_bytes()) != frame['revision']:
                raise Hold('authority changed before dispatch')
            obs = governor.live[t] = Observation(frame,actor)
            binding = dict(binding,parallax_observer=obs.observe)
            before = json.dumps(self.state['case_lists'].get(frame['scope']),sort_keys=True)
            names = self.standing_rules['by_operator'].get(op,self.standing_rules['default'])
            expected = '\n'.join(self.standing_rules['texts'][n] for n in names)
            def guard_rules():
                if Path(rules['standing_rules']).read_text(encoding='utf8') != expected:
                    judge('R.rules','FAIL','changed standing instruction')
                    raise Hold('changed standing instruction')
            guard_rules()
            frozen = 'C.frozen' in x.names
            try:
                if frozen:
                    prior = self.frozen_hashes()
                    if not prior:
                        raise Hold('no frozen tests')
            except Hold as e:
                judge('C.frozen','FAIL',str(e))
                raise
            reply = super()._handoff(*args,binding,x,judge)
            guard_rules()
            judge('R.rules','HOLD','instruction identity verified; prose compliance unobserved')
            if frozen:
                try:
                    if self.frozen_hashes() != prior:
                        raise Hold('changed frozen population')
                except Hold as e:
                    judge('C.frozen','FAIL',str(e))
                    raise
                judge('C.frozen','PASS')
            if 'R.noenum' in x.names:
                ok = (op != 'hecate.enumerate' and frame.get('no_enumeration')
                      and before == json.dumps(self.state['case_lists'].get(frame['scope']),sort_keys=True) and not obs.forbidden)
                judge('R.noenum','PASS' if ok else 'FAIL','dispatch or accepted case set changed')
                if not ok:
                    raise Hold('unauthorized enumeration')
            return reply

        def send(self, actor, op, request, row):
            if request['phase'] != 'execute':
                return super().send(actor,op,request,row)
            t = request['ticket']
            obs = governor.live[t]
            obs.forbidden = False
            obs.event('start')
            reply = super().send(actor,op,request,row)
            if not (reply.get('ticket') == t and reply.get('revision') == request['revision']
                    and reply.get('output') == request['output'] and reply.get('current') is True
                    and reply.get('consumed') is True):
                raise Hold('unbound observed return')
            facts = governor.sample(self,request,reply)
            if digest(governor.source.read_bytes()) != request['revision']:
                facts['changed'] = True
            obs.finish(self,reply,facts)
            return reply

        def retire(self, frame, result, action):
            obs = governor.live.pop(frame['ticket'],None)
            if obs and obs.packet and not obs.facts.get('changed'):
                facts = obs.facts
                key = json.dumps([obs.revision,facts['series']],sort_keys=True)
                with self.lock:
                    self.state.setdefault('ada_windows',{})[key] = dict(
                        ticket=obs.ticket,point=facts['history'][-1],history=facts['history'],population=facts.get('population'))
            return super().retire(frame,result,action)

        def perform(self,*args,**kwargs):
            if getattr(self,'governor_stop',None):
                raise Hold(self.governor_stop)
            frame,result,review = super().perform(*args,**kwargs)
            if review.get('decision') in ('terminal_hold','blocked') and governor.counsel:
                reason=review.get('value',{})
                if reason.get('mode') in ('CONSERVE','REBIND','PROTECT'):
                    self.governor_stop = reason['mode']+' at '+frame['ticket']
                self.record_step(frame,result,status='rejected')
                self.retire(frame,result,review['decision'])
                raise Hold('governor withheld advancement: '+frame['ticket'])
            return frame,result,review

        def passes(self, frame, result):
            if not super().passes(frame,result):
                return False
            obs = governor.live[frame['ticket']]
            # Consult the same pinned Parallax code before allowing an automatic clean disposition.
            cast = self.parallax(obs.ticket,obs.revision,obs.op,obs.packet,
                                 self.read(next(row['execution'] for row in reversed(self.state['ledger'])
                                                if row['ticket']==obs.ticket and row['phase']=='execute')))
            return route(obs.facts,cast)[1] == 'continue'

    return Run
