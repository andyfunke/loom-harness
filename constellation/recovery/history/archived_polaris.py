"""Polaris. A trusted host observes the requested effect. Ada owns continuation."""
import json
import hashlib
from pathlib import Path
import importlib.util
import itertools


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _instrument():
    source = Path(__file__).resolve().parents[2] / 'skills/horus/scripts/parallax.py'
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != 'd8fe8abfec5ff7ff7781c3f64a15a80677dd2d308bcd9b294d44ffcc26115c4f':
        raise ValueError('changed Parallax source')
    spec = importlib.util.spec_from_file_location('polaris_observer', source)
    module = importlib.util.module_from_spec(spec)
    exec(compile(data, str(source), 'exec'), module.__dict__)
    return module


def distinguish(rail, arch, comparison, effects):
    """Collapse only identities the host explicitly permits to share a required effect."""
    models = comparison['models']
    if set(effects) != set(models):
        raise ValueError('incomplete effect domain')
    result, _, _ = rail.distinguish(arch, comparison)
    live = result['survivors']
    if not live:
        return result, rail.JANUS, 'No supported construction. Reopen premises.'
    probes = comparison['probes']
    def value(k, m):
        return canonical(probes[k]['predict'][m])
    def question(m):
        return canonical(effects[m])
    pairs = {(a,b) for a,b in itertools.combinations(live,2) if question(a) != question(b)}
    cover = {k:{(a,b) for a,b in pairs if value(k,a) != value(k,b)} for k in sorted(probes)}
    blind = pairs.difference(*cover.values())
    result.pop('collision',None)
    result.update(pair_count=len(pairs),blind_pairs=sorted(map(list,blind)),minimum=[],
                  effect_classes=len(set(map(question,live))),question=digest(effects))
    if blind:
        result['collision'] = result['blind_pairs'][0]
        return result,rail.DAEDALUS,'The recipient lacks a consequential distinction.'
    suite = arch.minimum_suite(pairs,cover) if pairs else ()
    arch.decoder(live,lambda m:tuple(value(k,m) for k in suite),question)
    result['minimum'] = list(suite)
    return result,rail.JANUS,'Check the surviving effects. Predictions grant no execution credit.'


def examine(request, returned, claim):
    """Unknown evidence holds. A contrary effect defeats the claim even at unknown utility."""
    if (not isinstance(returned,dict) or any(canonical(returned.get(k)) != canonical(v)
            for k,v in request.items()) or 'actual' not in returned):
        return dict(status='hold',reason='missing or changed independent observation')
    actual = canonical(returned['actual'])
    expected = canonical(claim['expected'])
    forbidden = canonical(claim['counterexample'])
    if expected == forbidden:
        return dict(status='hold',reason='indistinguishable control')
    # Only the claim is tested. No utility, reliability or model credit inferred.
    node = request['ticket']+'/effect'
    action = request['operator']
    revision = request['revision']
    plan = {node:dict(children=[],recipient=request['recipient'],selected=action,
                      alternatives=[action,'hold'],model=None,tolerance=0,
                      bounds={action:[0,1],'hold':[0,1]},probability=[0,1000],floor=1)}
    evidence = dict(verified=True,revision=revision,recipient=request['recipient'],node=node,
                    children=[],action=action,hit=actual==expected,join=actual!=forbidden,
                    locator=digest(returned))
    result = _instrument().cast(node,revision,plan,[evidence])
    trace = result['trace'].get(node,{})
    if trace.get('receipt')!='PASS':
        status='hold'
    elif result['verdict']=='FAIL':
        status='contradiction'
    else:
        status='corresponds' if trace.get('hit')==trace.get('join')=='PASS' else 'hold'
    return dict(status=status,cast=result)


class Polaris:
    def __init__(self, revision, recipient, observe, *, effects=None):
        if not revision or not recipient or not callable(observe):
            raise ValueError('bind the authority and a trusted reader')
        self.revision,self.recipient,self.observe=revision,recipient,observe
        self.effects=effects
        self.binding=digest([revision,recipient])

    def compare(self, rail, arch, comparison):
        if self.effects is None:
            return rail.distinguish(arch, comparison)
        return distinguish(rail,arch,comparison,self.effects(json.loads(canonical(comparison))))

    def check(self, frame, proposal, store):
        claim=proposal.get('joined')
        if not isinstance(claim,dict) or not all(k in claim for k in ('input','path','expected','counterexample')):
            return dict(status='hold',reason='missing joined observation')
        if self.revision != frame['revision']:
            raise ValueError('changed Polaris authority')
        request=dict(ticket=frame['ticket'],revision=self.revision,recipient=self.recipient,
                     operator=frame['operator'],scope=frame['scope'],address=frame['address'],
                     attempt=frame['attempt'],input=claim['input'],path=claim['path'],subject=digest(proposal))
        returned=self.observe(json.loads(canonical(request)))
        finding=examine(request, returned, claim)
        ref=store('polaris.observation',dict(request=request,returned=returned,finding=finding))
        return dict(status=finding['status'],reference=ref)


def verify(question, read, binding):
    item=question['polaris']
    if 'reference' not in item:
        return item['status']=='hold' and not question['options']
    data=read(item['reference']['sha256'])
    req=data['request']
    proposal=question['proposal']
    claim=proposal['joined']
    return (digest([req['revision'],req['recipient']])==binding and all(req[k]==question[k] for k in ('revision','scope','address','attempt'))
            and req['ticket']==question['caller'] and req['operator']==question['current']
            and req['subject']==digest(proposal) and req['path']==claim['path'] and req['input']==claim['input']
            and data['finding']==examine(req,data['returned'],claim)
            and item['status']==data['finding']['status']
            and (item['status']=='corresponds' or not question['options']
                 or item['status']=='contradiction' and question['options']==['daedalus.construct']))
