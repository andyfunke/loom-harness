"""Audit the static Atlas I/O contract. Run python audit_net.py > net-audit.json."""
import argparse
import json
from pathlib import Path


def feedback_groups(graph):
    """Tarjan components, including self-loops. Feedback is legal."""
    serial, low, stack, active, groups = {}, {}, [], set(), []

    def visit(v):
        serial[v] = low[v] = len(serial)
        stack.append(v)
        active.add(v)
        for w in sorted(graph[v]):
            if w not in serial:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in active:
                low[v] = min(low[v], serial[w])
        if serial[v] != low[v]:
            return
        group = []
        while True:
            w = stack.pop()
            active.remove(w)
            group.append(w)
            if w == v:
                break
        if len(group) > 1 or v in graph[v]:
            groups.append(sorted(group))

    for v in graph:
        if v not in serial:
            visit(v)
    return sorted(groups)


def audit(rail):
    errors, warnings, conversions, dynamic = [], [], [], []
    nodes, adapters, used, received = {}, set(), set(), set()
    types = {port: spec.get('type') for port, spec in rail['port_types'].items()}
    known = set(types.values())
    for n in rail['nodes']:
        key = n['id']
        if key in nodes:
            errors.append(f'Duplicate station {key}')
        nodes[key] = n
        for role in ('inputs', 'outputs'):
            if len(set(n[role])) != len(n[role]):
                errors.append(f'Duplicate {role} on {key}')
            for port in n[role]:
                if not types.get(port):
                    errors.append(f'Untyped {role} port {key}.{port}')
    if rail['entry'] not in nodes:
        errors.append('Entry station is missing')
    for a in rail['type_adapters']:
        pair = a['from'], a['to']
        if not all(pair) or not set(pair) <= known or not a.get('meaning') or pair in adapters:
            errors.append(f'Invalid or duplicate adapter {pair}')
        adapters.add(pair)

    graph = {k: set() for k in nodes}

    def check(label, source, output, target, inp):
        if output not in nodes.get(source, {}).get('outputs', []):
            errors.append(f'{label} has unknown output {source}.{output}')
        if inp not in nodes.get(target, {}).get('inputs', []):
            errors.append(f'{label} has unknown input {target}.{inp}')
        pair = types.get(output), types.get(inp)
        if pair[0] != pair[1]:
            if pair not in adapters:
                errors.append(f'{label} lacks adapter {pair}')
            else:
                conversions.append(dict(route=label, source_type=pair[0], target_type=pair[1]))

    for i, e in enumerate(rail['edges'], 1):
        source, output, target, inp = e['from'], e['emit'], e['to'], e['consume']
        check(i, source, output, target, inp)
        if not rail['guards'].get(e.get('guard')):
            errors.append(f'Route {i} has no defined guard')
        if not e.get('scope'):
            errors.append(f'Route {i} lacks scope')
        if source in nodes and target in nodes:
            graph[source].add(target)
            used.add((source, output))
            received.add((target, inp))

    targets = {f'{key}.{p}': (key, p) for key,n in nodes.items() for p in n['inputs']}
    for i, d in enumerate(rail['dynamic_routes'], 1):
        source, output, dest = d['source'], d['output'], d['target']
        label = f'Dynamic rule {i}'
        if not d.get('condition') or not dest:
            errors.append(f'{label} lacks condition or destination')
        if source == 'any applicable invocation':
            if output not in types:
                warnings.append(f'{label} emits virtual {output} without an explicit port type')
            if dest not in targets:
                errors.append(f'{label} lacks a concrete receipt input')
        elif dest in targets:
            check(label, source, output, *targets[dest])
        else:
            if output not in nodes.get(source, {}).get('outputs', []):
                errors.append(f'{label} has unknown output {source}.{output}')
            if ' ' not in dest:
                errors.append(f'{label} has unknown target {dest}')
        used.add((source, output))
        dynamic.append(dict(rule=i, source=source, output=output, target=dest,
                            needs_runtime_target=dest not in targets))

    contextual, endpoints = [], []
    for key,n in nodes.items():
        for p in n['inputs']:
            if (key,p) not in received:
                if p in rail['context_inputs']:
                    contextual.append([key,p])
                elif f'{key}.{p}' not in {d['target'] for d in dynamic}:
                    errors.append(f'Input {key}.{p} lacks a declared source')
        endpoints.extend([key,p] for p in n['outputs'] if (key,p) not in used)
    groups = feedback_groups(graph)
    return dict(schema='atlas.net-audit/v1', rail_schema=rail['schema'],
                scope='Static contracts only. Feedback groups use fixed routes. Runtime guard outcomes and deliveries are unverified.',
                ok=not errors, errors=errors, warnings=warnings,
                counts=dict(nodes=len(nodes), routes=len(rail['edges']), typed_ports=len(types),
                            inputs=sum(len(n['inputs']) for n in nodes.values()),
                            outputs=sum(len(n['outputs']) for n in nodes.values()),
                            adapted_routes=len(conversions), dynamic_rules=len(dynamic),
                            feedback_groups=len(groups)),
                adapted_routes=conversions, feedback_groups=groups, dynamic_rules=dynamic,
                inputs_without_fixed_route_from_context=contextual,
                outputs_without_declared_consumer=endpoints)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rail', nargs='?', type=Path, default=Path(__file__).with_name('rail.json'))
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.rail.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        result = dict(ok=False, errors=[str(exc)])
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['ok'] else 1)
