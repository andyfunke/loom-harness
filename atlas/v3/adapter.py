"""Validate a JSONL batch of route observations and write one Atlas snapshot."""
import argparse, datetime, json, sys
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT/'io-manifest.json').read_bytes())
CHECK = Draft202012Validator(json.loads((ROOT/'adapter.schema.json').read_bytes()))
ROUTES = {r['id']: r for r in MANIFEST['routes'] if not r['draft']}
STATIONS = {n['id']: n for n in MANIFEST['stations']}


def check(event):
    if isinstance(event, dict) and event.get('route') in [d['id'] for d in MANIFEST['dynamic']]:
        raise ValueError('dynamic route requires host resolution')
    error = next(CHECK.iter_errors(event), None)
    if error:
        raise ValueError(f'{error.json_path} violates {error.validator}')
    route = ROUTES[event['route']]
    rec = event['record']
    for field, key in [('source_port','source'), ('target_port','target'),
                       ('adapter','adapter'), ('guard','guard')]:
        if event[field] != route[key]:
            raise ValueError('route mismatch at '+field)
    if rec['node_id'] != route['from'] or rec['recipient'] != route['to']:
        raise ValueError('producer or recipient mismatch')
    station = STATIONS[route['from']]
    for field, key in [('module','entry'), ('procedure','procedure'), ('actor','actor')]:
        if rec[field] != station[key]:
            raise ValueError('station mismatch at '+field)
    if event['source_revision'] not in rec['output_revision_refs']:
        raise ValueError('unbound source revision')
    if event.get('evidence_revision') and event['evidence_revision'] not in rec['evidence_refs']:
        raise ValueError('unbound evidence revision')
    if rec['status'] in ('qualified','consumed') and event['guard_result'] != 'pass':
        raise ValueError('positive disposition without passing guard')
    if rec['status']=='excluded' and event['guard_result']!='fail':
        raise ValueError('exclusion without failed guard')
    return route


def unique(items):
    obj = {}
    for k, v in items:
        if k in obj:
            raise ValueError('duplicate object key')
        obj[k] = v
    return obj


def crossing(event):
    rec = event['record']
    return rec['run'], event['route'], rec['occurrence']


def snapshot(lines):
    lines = list(lines)
    rows, issues, seen, returned = [], [], {}, {}
    for line in lines:
        # first pass: which attempts returned each crossing; lines that do not parse are reported by the second pass
        try:
            event = json.loads(line, object_pairs_hook=unique)
            check(event)
        except (ValueError, KeyError, TypeError):
            continue
        if event['record']['status'] == 'returned':
            returned.setdefault(crossing(event), set()).add(event['record']['attempt'])
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line, object_pairs_hook=unique)
            route = check(event)
            rec = event['record']
            if rec['status'] in ('consumed', 'qualified'):
                tried = returned.get(crossing(event))
                if tried and rec['attempt'] not in tried:
                    raise ValueError('attempt mismatch')
            key = rec['run'], event['event_id']
            if key in seen:
                if seen[key] != event:
                    raise ValueError('conflicting event ID')
                continue
            seen[key] = event
            rows.append(dict(source='adapter',location=str(number),kind='atlas.route',
                             node=route['from'],run=rec['run'],phase=rec['phase'],
                             status=rec['status'],record=event))
        except ValueError as exc:
            issues.append(dict(source='adapter',location=str(number),message=str(exc)))
    return dict(schema='chiron.atlas.snapshot/v1',
                captured_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                sources={'adapter':dict(state='attention' if issues else 'ok',records=len(rows))},
                records=rows,issues=issues)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=argparse.FileType('r',encoding='utf-8'))
    args = cli.parse_args()
    result = snapshot(args.input)
    json.dump(result,sys.stdout,indent=2,allow_nan=False)
    print()
    sys.exit(1 if result['issues'] else 0)
