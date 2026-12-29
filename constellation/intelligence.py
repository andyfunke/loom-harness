"""Use the Polaris effect reader for observable format obligations only."""
import json
from . import polaris, governer


WORKSHOP = ('daedalus.construct', 'janus.compare', 'hecate.sentences',
            'megistus.rules', 'megistus.cases')


def observe(ticket, operation, messages, resource, value, reader=None, validate=None):
    revision=polaris.digest([operation,messages])
    request=dict(ticket=ticket,revision=revision,recipient=resource['id'],operator=operation,
                 subject=polaris.digest(value))
    valid=isinstance(value,str) and bool(value.strip())
    if valid and operation!='chat':
        try:
            parsed=json.loads(value)
            valid=isinstance(parsed,dict) and bool(parsed)
            if valid and validate is not None:
                valid=validate(parsed)
        except ValueError:
            valid=False
    finding=polaris.examine(request,dict(request,actual=valid),dict(expected=True,counterexample=False))
    result=dict(request=request,effect=finding['status'],cast=finding['cast'])
    if reader is not None and result['effect']=='corresponds':
        receipt=reader(dict(request),value)
        check=polaris.examine(request,receipt,dict(expected=True,counterexample=False))
        result.update(effect=check['status'],independent=check,receipt=receipt)
    return result


def paired_counsel(question):
    """The compare grant explicitly names a reviewer for unresolved differences."""
    options=question['options']
    preferred='0' if question['agreement'] else '1'
    move=preferred if preferred in options else options[0]
    reason='Equivalent answers' if question['agreement'] else 'Designated reviewer on disagreement'
    return dict(ticket=question['ticket'],value=dict(move=move,reason=reason,
                expected='Usable response',alternative='hold',next_trigger='Changed evidence',conflicts=[]))


def choose(ticket,messages,answers,observations,*,resources=None,counsel=None,operation=None,binding=None):
    # Keep the full admitted population distinct from the surviving response set.
    options=[]
    for i,obs in sorted(observations.items()):
        req=obs['request']
        op=operation or req['operator']
        if i not in answers or obs['effect']!='corresponds':continue
        if req['ticket']!=ticket or req['operator']!=op or req['revision']!=polaris.digest([op,messages]):continue
        if req['subject']!=polaris.digest(answers[i]):continue
        if resources is not None:
            resource=resources.get(i)
            if not resource or req['recipient']!=resource['id'] or op not in resource['operations']:continue
        options.append(str(i))
    revision=polaris.digest(messages)
    request=dict(caller=ticket,revision=revision,phase='select',operation=operation,grant=binding,
                 proposed=options[0] if options else 'hold',options=options,
                 resources={str(k):v for k,v in (resources or {}).items()},
                 observations={str(k):v for k,v in observations.items()},
                 agreement=len(options)>1 and len({answers[int(k)].strip() for k in options})==1)
    if len(options)==1:
        return governer.authorize(request,rule='Only one eligible observed answer')
    return governer.authorize(request,counsel=counsel or paired_counsel)


def expense(details,usage):
    if not isinstance(usage,dict):return None
    amounts=[]
    for direction,field in [('input','prompt_tokens'),('output','completion_tokens')]:
        price=details.get('usd_per_million_'+direction)
        tokens=usage.get(field)
        if price is None or type(tokens)!=int or tokens<0:return None
        amounts.append(price*tokens)
    return sum(amounts)/1000000
