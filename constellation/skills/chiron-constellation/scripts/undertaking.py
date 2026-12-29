"""Read an explicit selection of native sessions and external evidence, keeping meters separate."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from run_report import magnitude, report, totals
from telemetry import usage, metadata


def digest(data):
    return hashlib.sha256(data).hexdigest()


def combine(sessions=(), responses=(), calls=(), mechanical=()):
    seen, gaps, runs, traffic, operations, files = {}, [], [], [], [], []
    patrons = Counter()
    def first(source, key, raw):
        pair = source, key
        if pair in seen:
            if seen[pair] != digest(raw):
                raise ValueError(f'conflicting {source} evidence for {key}')
            return False
        seen[pair] = digest(raw)
        return True

    def inputs(paths):
        for path in dict.fromkeys(Path(p).resolve() for p in paths):
            if not path.is_dir():
                raise ValueError('missing evidence directory '+str(path))
            yield path

    for root in inputs(sessions):
        for f in ([root/'run.json'] if (root/'run.json').exists() else sorted(root.glob('*/run.json'))):
            raw = f.read_bytes()
            try:
                item = report(f.parent)
            except (ValueError, TypeError, KeyError, AttributeError, OSError) as e:
                gaps.append(dict(session=f.parent.name, issue=type(e).__name__))
                continue
            if not first('session', digest(raw), json.dumps(item, sort_keys=True).encode()):
                continue
            patrons.update(item['patrons'])
            runs.append(dict(name=f.parent.name, state_sha256=digest(raw), **item))

    for root in inputs(responses):
        for f in sorted(root.glob('[0-9][0-9][0-9]*.json')):
            if not f.stem.isdecimal():
                continue
            raw = f.read_bytes()
            a = json.loads(raw)
            if not a.get('id') or not first('response', a['id'], raw):
                continue
            m = a.get('message') or {}
            args = [i['function']['arguments'] for i in (m.get('tool_calls') or [])]
            traffic.append(dict(source='response', file=f.name, sha256=digest(raw),
                                **metadata(dict(model=a.get('model'), response_id=a['id'])),
                                timestamp=a.get('time'), outcome='returned', usage=usage(a.get('usage')),
                                prose=magnitude((m.get('content') or '').encode()),
                                tools=len(args), arguments=totals(magnitude(s.encode()) for s in args)))

    for root in inputs(calls):
        for f in sorted(root.rglob('metrics.json')):
            if f.parent.parent.name != 'calls':
                continue
            raw = f.read_bytes()
            a = json.loads(raw)
            key = (a['ticket'], f.parent.name)
            if first('metrics', key, raw):
                traffic.append(dict(source='metrics', ticket=a['ticket'], attempt=f.parent.name,
                                    sha256=digest(raw), **metadata(a), role=a.get('role'),
                                    outcome=str(a['status']), elapsed_ms=a.get('elapsed_ms'),
                                    usage=usage(a.get('usage'))))

    for root in inputs(mechanical):
        # The qualification harness creates one fresh folder per specification.
        results = json.loads((root/'results.json').read_bytes())
        for result in results:
            name = result['name']
            folder = (root/name).resolve()
            if folder.parent != root:
                raise ValueError('invalid trial directory')
            ledger = (folder/'ledger/events.jsonl').read_bytes()
            if not first('rebuild', digest(ledger), json.dumps(result, sort_keys=True).encode()):
                continue
            actors = Counter()
            for line in ledger.splitlines():
                row = json.loads(line)
                if row.get('kind') != 'mechanical':
                    raise ValueError('unexpected ledger kind')
                if first('event', row['event_id'], line):
                    operations.append(dict(spec=name, **{k: row[k] for k in
                        ('event_id','actor','operator','target','duration_ms','outcome')}))
                    if row['outcome'] == 'pass':
                        actors[row['actor']] += 1
            if result.get('at') != 'finished':
                gaps.append(dict(trial=name, issue='unfinished'))
                continue
            for f in sorted(folder.rglob('*.py')):
                if not f.resolve().is_relative_to(folder):
                    raise ValueError('outside trial')
                actor = 'testgen' if f.parent == folder/'tests' else 'codegen' if f.parent == folder else None
                if not actor or not actors[actor]:
                    continue
                raw = f.read_bytes()
                files.append(dict(spec=name, path=f.relative_to(folder).as_posix(),
                                  actor=actor, sha256=digest(raw), **magnitude(raw)))

    def summary(rows):
        valid = [r['usage'] for r in rows if r['usage']]
        fields = ('input', 'output', 'total', 'cached', 'uncached', 'reasoning')
        return dict(records=len(rows), outcomes=Counter(r['outcome'] for r in rows),
                    missing_usage=len(rows)-len(valid),
                    tokens={k: sum(values) if values else None for k in fields
                            for values in [[r[k] for r in valid if k in r]]},
                    coverage={k: sum(k in r for r in valid) for k in fields})

    by_source = {s: summary([r for r in traffic if r['source'] == s])
                 for s in sorted(set(r['source'] for r in traffic))}
    return dict(schema='constellation.undertaking/v1', sessions=len(runs), patrons=patrons,
                primary=sum(patrons.values()), ledger_rows=sum(len(r['ledger']) for r in runs),
                missing_usage=sum(r['accounting']['missing_usage'] for r in runs),
                external=by_source, provider_records=traffic, physical_total=None,
                mechanical=dict(operations=operations, counts=Counter(i['actor'] for i in operations),
                                summed_ms=round(sum(i['duration_ms'] for i in operations), 3),
                                files=files, retained=totals(files),
                                by_actor={a: totals(f for f in files if f['actor']==a)
                                          for a in ('testgen','codegen')}),
                gaps=gaps, runs=runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sessions','responses','calls','mechanical'):
        parser.add_argument('--'+name, action='append', default=[], type=Path)
    print(json.dumps(combine(**vars(parser.parse_args())), indent=2, sort_keys=True))
