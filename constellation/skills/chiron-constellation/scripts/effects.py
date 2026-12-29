"""Observe only settled Horus products and replay their Supergit revision joins."""
from collections import Counter
import re

from correspondence import delta


def kind(op, mend, tool):
    if op == 'horus.flash' or mend:
        return 'repair'
    if tool in ('engine', 'mechanical'):
        return 'mechanical_testgen' if tool == 'mechanical' else 'engine'
    if op in ('megistus.testgen', 'megistus.root_integration_testgen',
              'megistus.lower_code', 'megistus.lower_plan'):
        return op.split('.')[1]


def rule_changes(before, after):
    """Literal membership within two returned maps, not approval of a spec change."""
    if not all(isinstance(rules, dict) and rules and
               all(isinstance(v, str) and v.strip() for v in rules.values())
               for rules in (before, after)):
        raise ValueError('missing rule text')
    shared = before.keys() & after.keys()
    revised = sum(before[key] != after[key] for key in shared)
    return dict(added=len(after.keys()-before.keys()), removed=len(before.keys()-after.keys()),
                revised=revised, retained=len(shared)-revised)


def branches(tree):
    return sum(1 + branches(child) for child in tree.get('children', []) if child.get('children'))


def leaves(tree):
    if not isinstance(tree, dict):
        raise ValueError
    if 'children' not in tree and tree.get('then'):
        return 1
    if not tree.get('children'):
        raise ValueError
    return sum(leaves(child) for child in tree['children'])


def record(run, frame, result, status):
    """Called under the run lock after the host has frozen this node."""
    op = frame['operator']
    tool = frame.get('tool')
    mend = bool(frame.get('mend'))
    if status != 'settled' or not (op == 'hecate.enumerate' or kind(op, mend, tool)):
        return
    step = f"{frame['run']}/{frame['address']}#{frame.get('attempt', 0)}"
    event = dict(step=step, ticket=frame['ticket'], revision=frame['revision'],
                 scope=frame.get('scope'), operator=op, actor=result.get('actor'),
                 reference=run.state['ast'][step], tool=tool, mend=mend, files=[])
    if op == 'hecate.enumerate':
        event['cases'] = result['value']
    else:
        for path, owner in run.state['owned'].items():
            if owner['step'] == step:
                event['files'].append(dict(key=run.state['files'][path], after=owner['sha']))
    run.state.setdefault('producer_effects', {})[step] = run.put('producer.effect', event)


def baselines(state, read, gaps):
    """Recover pre-land bytes from the hash-bound repair request, never a writer path."""
    from telemetry import magnitude
    import json
    found = {}
    for row in state.get('ledger', []):
        if row.get('phase') != 'execute' or row.get('operator') not in (
                'horus.flash', 'megistus.testgen', 'megistus.root_integration_testgen'):
            continue
        ticket = row.get('ticket', '')
        if not re.fullmatch('[0-9a-f]{32}', ticket):
            continue
        raw = read('inbox/'+ticket+'.json')
        if not raw:
            continue
        try:
            request = json.loads(raw)
            if not isinstance(request,dict) or 'baseline' not in request:
                continue
            digest = magnitude(request)
            if (not digest or request.get('ticket') != ticket or request.get('operator') != row['operator']
                    or not any(q.get('request') == digest for s in row.get('observations', [])
                               for q in s.get('inbox', []))):
                raise ValueError
            for folder in ('own', 'tests'):
                for relative, sha in request['baseline'][folder].items():
                    matches = [key for path,key in state['files'].items()
                               if path.endswith('/'+folder+'/'+relative)]
                    if len(matches)==1 and re.fullmatch('[0-9a-f]{64}', sha):
                        found[ticket, matches[0]] = sha
        except (KeyError, ValueError, TypeError, AttributeError):
            gaps.append('unmatched repair baseline')
    return found


def project(events, nodes, fetch, resolve, magnitude, gaps, baselines=None):
    index = {n['step']:n for n in nodes}
    counts, files, suites, seen = Counter(), [], [], set()
    for event in events:
        step = event.get('step')
        if not step or step in seen:
            continue
        node = index.get(step)
        op = event.get('operator')
        if (not node or event.get('reference') != node['reference']
                or op != node['operator'] or node['status'] != 'settled'):
            gaps.append('unmatched producer effect')
            continue
        seen.add(step)
        link = {k:event.get(k) for k in ('step','scope','actor','ticket','revision','operator')}
        if op == 'hecate.enumerate':
            try:
                ref = event['cases']
                tree = resolve(ref)['tree']
                count = leaves(tree)
                suites.append(dict(link, leaves=count, branches=branches(tree), sha256=ref['sha256']))
                counts['enumerations'] += 1
            except (TypeError, ValueError, KeyError):
                gaps.append('unresolved enumeration')
            continue
        label = kind(op, event.get('mend'), event.get('tool'))
        if not label:
            continue
        changed = []
        for item in event['files']:
            key, sha = item['key'], item['after']
            if not re.fullmatch('[a-f0-9]{64}', sha) or key+'@'+sha not in node['outputs']:
                gaps.append('unmatched producer file')
                break
            parents = {x.split('@')[1] for x in node.get('inputs',[]) if x.startswith(key+'@')}
            old = next(iter(parents), None)
            if len(parents)>1 or (old and not re.fullmatch('[a-f0-9]{64}', old)):
                gaps.append('ambiguous producer parent')
                break
            if label == 'repair':
                # land() may already have transferred ownership to the repaired revision.
                baseline = (baselines or {}).get((event['ticket'],key))
                if baseline and old in (None,sha,baseline):
                    old = baseline
                elif baseline or old == sha:
                    gaps.append('conflicting or missing repair parent')
                    break
            raw = fetch(sha)
            before = fetch(old) if old else None
            if raw is None or (old and before is None) or (label=='repair' and old is None):
                gaps.append('unresolved producer bytes')
                break
            if sha != old:
                changed.append(dict(link, kind=label, key=key, before=old, after=sha,
                                    comparison=delta(before,raw), **magnitude(raw)))
        else:
            if changed:
                counts[label] += 1
                files.extend(changed)
    by_kind = {}
    for f in files:
        totals = by_kind.setdefault(f['kind'], Counter())
        totals['files'] += 1
        for key in ('bytes', 'characters', 'lines'):
            if key in f:
                totals[key] += f[key]
        change = f.get('comparison')
        if change:
            for key in ('added_lines', 'removed_lines', 'unchanged_lines'):
                totals[key] += change[key]
    return dict(counts=counts, files=files, suites=suites, output_by_kind=by_kind,
                coverage='Distinct settled steps. File edits are physical changes, not inferred obligations.')
