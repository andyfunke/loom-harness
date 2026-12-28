"""Use the Polaris effect reader for observable format obligations only."""
import json
from . import polaris, governer


def observe(ticket, operation, messages, resource, value):
    revision=polaris.digest([operation,messages])
    request=dict(ticket=ticket,revision=revision,recipient=resource['id'],operator=operation,
                 subject=polaris.digest(value))
    valid=isinstance(value,str) and bool(value.strip())
    if valid and operation!='chat':
        try:
            parsed=json.loads(value)
            valid=isinstance(parsed,dict) and bool(parsed)
        except ValueError:
            valid=False
    finding=polaris.examine(request,dict(request,actual=valid),dict(expected=True,counterexample=False))
    return dict(request=request,effect=finding['status'],cast=finding['cast'])


def choose(ticket,messages,answers,observations):
    eligible=[i for i,f in observations.items() if f['effect']=='corresponds']
    # On agreement prefer local. Otherwise the explicitly granted reviewer breaks the tie.
    target=eligible[-1] if eligible else None
    if len(eligible)==2 and answers[0]==answers[1]:target=0
    request=dict(caller=ticket,revision=polaris.digest(messages),phase='select',
                 proposed=str(target),options=[] if target is None else [str(target)],
                 witnesses=polaris.digest(observations))
    return governer.authorize(request,rule='require usable format, prefer agreement then authorized review')
