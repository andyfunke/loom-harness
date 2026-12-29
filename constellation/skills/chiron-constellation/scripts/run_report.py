"""Rebuild one telemetry projection from the native session, without invoking any actor."""
import argparse
import os
import sys
import tempfile
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from telemetry import usage
from correspondence import timing, material


def magnitude(data):
    result = dict(bytes=len(data))
    try:
        text = data.decode('utf8')
    except UnicodeDecodeError:
        return result
    lines = text.splitlines()
    return dict(result, characters=len(text), lines=len(lines),
                nonempty=sum(bool(line.strip()) for line in lines), words=len(text.split()))


def totals(items):
    items = list(items)
    return dict(objects=len(items), text_objects=sum('characters' in r for r in items),
                **{k: sum(r[k] for r in items if k in r) for k in
                   ('bytes', 'characters', 'lines', 'nonempty', 'words')})


def meter(ledger):
    fields = ('input', 'output', 'total', 'cached', 'uncached', 'reasoning')
    measured = [usage(row.get('usage')) for row in ledger]
    spans = [s for row in ledger for s in row.get('observations', [])]
    inbox = [i for s in spans for i in s.get('inbox', [])]
    calls = [a for s in spans for a in s.get('inference', {}).values()]
    def counts(rows):
        return {k: dict(reported=len(values), subtotal=sum(values) if values else None)
                for k in fields for values in [[r[k] for r in rows if r and k in r]]}
    workers = {w['id']: w for s in spans for w in s.get('worker_returns', [])}
    return dict(worker_process_returns=len(workers) or None, reservations=len(ledger), reserved=sum(r.get('reserved', 0) for r in ledger),
                charged=sum(r.get('charged', 0) for r in ledger),
                missing_usage=measured.count(None), settled_tokens=counts(measured),
                observations=len(spans), observed_tokens=counts([usage(s.get('usage')) for s in spans]),
                inbox_requests=len(inbox), inbox_tokens=counts([usage(i.get('usage')) for i in inbox]),
                unanswered=sum(i['status'] == 'open' for i in inbox),
                context={k: totals(i[k] for i in inbox if i.get(k)) for k in ('request', 'response')},
                binding_duration_ns=sum(s.get('duration_ns', 0) for s in spans),
                timed_bindings=sum('duration_ns' in s for s in spans),
                open_bindings=sum(s['status'] == 'started' for s in spans),
                incomplete_sequences=sum(bool(s.get('incomplete')) for s in spans),
                reported_attempts=len(calls) or None, outcomes=Counter(a['status'] for a in calls),
                attempt_tokens=counts([usage(a.get('usage')) for a in calls]),
                physical_total=None)


def report(directory):
    root = Path(directory).resolve()
    gaps = []
    def read(path, digest=None):
        path = root/path
        try:
            if not path.resolve().is_relative_to(root):
                return None
            data = path.read_bytes()
        except (OSError, RuntimeError):
            return None
        if digest and hashlib.sha256(data).hexdigest() != digest:
            return None
        return data

    def lines(name):
        data = read(name)
        if data is None:
            gaps.append(name + ' unavailable')
            return
        for n, line in enumerate(data.splitlines(), 1):
            try:
                row = json.loads(line)
                if isinstance(row, dict):
                    yield n, row
                    continue
            except (ValueError, UnicodeError):
                pass
            gaps.append(f'{name}:{n} malformed')

    state = json.loads(read('run.json') or b'')
    ledger = state.get('ledger', [])
    journal = 'receipts/records.jsonl'
    receipts = read(journal)
    primary, contracts, nested, seen = [], Counter(), Counter(), set()
    addresses = {}
    skill_replies, workshop_exchanges = [], []
    accepted = {v.get('ticket') for v in state.get('accepted', {}).values() if isinstance(v, dict)}
    for n, item in lines(journal):
        r = item.get('record', {})
        occ = r.get('occurrence') or {}
        if not r.get('exchange') or not r.get('name'):
            gaps.append(f'{journal}:{n} missing exchange')
            continue
        identity = (r['exchange'], r['name'], r.get('contract'), r.get('parent'))
        if identity in seen:
            gaps.append(f'{journal}:{n} repeated contract')
            continue
        seen.add(identity)
        contracts[r.get('verdict', 'unknown')] += 1
        if r['name'] != 'R.run':
            continue
        if r.get('parent'):
            if occ.get('phase') == 'execute':
                nested[r['taker']] += 1
            continue
        if not r['exchange'].endswith('/execute') or not occ.get('ticket'):
            continue
        addresses[occ['ticket']] = occ.get('address')
        sha = r.get('refs', {}).get('reply')
        verified = bool(isinstance(sha, str) and re.fullmatch('[a-f0-9]{64}', sha)
                        and read('refs/'+sha, sha) is not None)
        if verified:
            skill_replies.append((occ['ticket'], occ.get('operator'), dict(sha256=sha)))
            if occ.get('run') == 'workshop' and r.get('verdict') == 'PASS':
                workshop_exchanges.append((occ['ticket'], occ.get('operator'), r['refs'].get('request'), sha))
        primary.append(dict(occ, line=n, patron=r['taker'], verdict=r['verdict'],
                            exchange=r['exchange'], verified_reply=verified,
                            accepted_map=occ['ticket'] in accepted))
    groups = defaultdict(list)
    rows = []
    for row in ledger:
        actor = row.get('actor', 'unknown')
        groups[actor].append(row)
        entry = {k: row[k] for k in ('ticket', 'actor', 'operator', 'phase', 'start', 'end',
                 'charged', 'reserved', 'usage', 'observations') if k in row}
        entry['address'] = (addresses.get(row.get('ticket')) or next(
            (obs['address'] for obs in row.get('observations', []) if obs.get('address')), None))
        if (all(type(row.get(k)) in (float, int) and math.isfinite(row[k]) for k in ('start', 'end'))
                and row['end'] >= row['start']):
            entry['elapsed_s'] = round(row['end']-row['start'], 6)
        rows.append(entry)

    intervals, clocks, ada = [], [], Counter()
    previous = marker = 0
    segment = None
    for n, ev in lines('events.jsonl'):
        t = ev.get('elapsed')
        if not isinstance(t, (float, int)):
            gaps.append(f'events.jsonl:{n} missing elapsed')
            continue
        if clocks and (t < previous or ev.get('segment') != segment):
            marker = 0
            gaps.append(f'events.jsonl:{n} clock boundary, intervening time unknown')
        if not clocks or t < previous or ev.get('segment') != segment:
            clocks.append(0)
        segment = ev.get('segment')
        previous = clocks[-1] = t
        if ev.get('op') == 'ada.checkpoint':
            ada[ev.get('phase', 'unknown')] += 1
        if ev.get('op') in ('horus.settle', 'DELIVERED'):
            address = addresses.get(ev.get('ticket')) or ev.get('address')
            label = address.split('/')[0] if address else ev['op']
            intervals.append(dict(line=n, segment=len(clocks), ticket=ev.get('ticket'),
                                  marker=label, end_s=t, interval_s=round(t-marker, 6)))
            marker = t

    delivery, objects, nodes = [], [], []
    manifest = read('delivery.json')
    if manifest is None:
        gaps.append('delivery manifest unavailable')
    else:
        for name, sha in json.loads(manifest).get('files', {}).items():
            target = (root/'delivery'/name).resolve()
            data = read(target, sha) if (target.is_relative_to(root/'delivery') and
                    isinstance(sha, str) and re.fullmatch('[a-f0-9]{64}', sha)) else None
            if data is None:
                gaps.append('delivery object missing or changed')
            else:
                delivery.append(dict(name=name, sha256=sha, **magnitude(data)))

    # Never follow absolute writer paths from an imported run.
    resolved, sources = {}, {}
    for folder in ('own', 'tests', 'app/own', 'app/tests', 'delivery'):
        if not (root/folder).resolve().is_relative_to(root):
            continue
        for path in sorted((root/folder).rglob('*')):
            if path.is_file():
                data = read(path)
                if data is not None:
                    sha = hashlib.sha256(data).hexdigest()
                    resolved[sha] = magnitude(data)
                    sources[sha] = path
    names = {}
    for line in (read('ast/names.jsonl') or b'').splitlines():
        try:
            key, name = json.loads(line)
            if names.setdefault(key, name) != name:
                names[key] = None
        except (ValueError, TypeError):
            gaps.append('invalid Supergit name')

    def matches(step, ref):
        key, sep, _ = ref.partition('@')
        if not sep or not re.fullmatch('[a-z][a-z0-9_-]*:[0-9a-f]{20}', key):
            return False
        if step == 'spec':
            return key.endswith(':'+'0'*20)
        body, _, tail = step.rpartition('#')
        path = body.split('/', 4)
        if len(path) < 4:
            return False
        attempt, _, edit = tail.partition('/')
        expected = [('5', '/'.join([path[0], path[1], path[3]]))]
        if len(path) == 5:
            expected.append(('7', path[4]))
        expected.append(('a', attempt))
        if edit:
            expected.append(('8', edit))
        prefix, digits = key.split(':')
        for i, (kind, name) in enumerate(expected, 1):
            place = prefix+':'+digits[:4*i+4].ljust(20, '0')
            if digits[4*i] != kind or names.get(place) != name:
                return False
        scope = path[2].split(':', 1)[-1]
        return key == place and names.get(prefix+':'+digits[:4]+'0'*16) == scope

    for step, ref in state.get('ast', {}).items():
        sha = ref.split('@')[-1]
        raw = read('ast/objects/'+sha) if re.fullmatch('[a-f0-9]{64}', sha) else None
        # Legis Store.revision uses Supergit's canonical {"text": text} payload.
        try:
            canonical = json.dumps(dict(text=(raw or b'').decode('utf8')), ensure_ascii=False,
                                   separators=(',', ':')).encode()
            node = json.loads(raw or b'')
            valid = (hashlib.sha256(canonical).hexdigest() == sha and
                     isinstance(node, dict) and node.get('step') == step)
        except ValueError:
            valid = False
        if not valid or not matches(step, ref):
            gaps.append('unresolved AST '+ref)
            continue
        nodes.append(dict(**magnitude(raw), step=step, reference=ref, operator=node.get('op'),
                          inputs=node.get('in', []), outputs=node.get('out', []),
                          parents=node.get('from', []), status=node.get('status')))
    for path, owner in state.get('owned', {}).items():
        sha = owner.get('sha')
        key = state.get('files', {}).get(path)
        size = resolved.get(sha)
        if size is None and isinstance(sha, str) and re.fullmatch('[a-f0-9]{64}', sha):
            raw = read('refs/'+sha, sha)
            if raw is not None:
                size = magnitude(raw)
        if size is None or not key:
            gaps.append('unresolved owned file or key')
        objects.append(dict(key=key, revision=sha, step=owner.get('step'),
                            operator=owner.get('operator'), engine=owner.get('engine'),
                            origin='mechanical' if owner.get('testgen') == 'mechanical' else 'unknown',
                            **(size or {})))
    def fetch(sha):
        return read(sources.get(sha, 'refs/'+sha), sha)

    lineage = material(nodes, set(state.get('files', {}).values()), fetch, delivery, magnitude, totals)
    jobs = (state.get('swarm') or {}).get('by_job', {})
    intervals_by_owner = dict(ledger=timing(rows), scheduler=timing(list(jobs.values())),
                  actors={k: timing(v) for k, v in groups.items()})
    timed = [row for row in rows if 'elapsed_s' in row]
    ledger_clock = intervals_by_owner['ledger']
    ledger_clock['first_start'] = min((r['start'] for r in timed), default=None)
    ledger_clock['last_end'] = max((r['end'] for r in timed), default=None)
    ledger_clock['observed_span_s'] = round(ledger_clock['last_end']-ledger_clock['first_start'], 6) if timed else None
    epochs = defaultdict(list)
    for row in rows:
        epochs[(row.get('address') or 'unattributed').split('/')[0]].append(row)
    epoch_work = {name: dict(timing=timing(items), accounting=meter(items),
                             operations=Counter(row.get('operator') for row in items))
                  for name, items in epochs.items()}

    for name, items in epochs.items():
        intervals = [(r['start'],r['end']) for r in items if 'elapsed_s' in r]
        epoch_work[name]['span_s'] = round(max(end for _,end in intervals) -
                                           min(start for start,_ in intervals), 6) if intervals else None

    def resolve(ref):
        sha = ref.get('sha256') if isinstance(ref, dict) else None
        if not isinstance(sha, str) or not re.fullmatch('[a-f0-9]{64}', sha):
            return {}
        try:
            obj = json.loads(read('refs/'+sha, sha) or b'')
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
        gaps.append('unresolved JSON reference '+sha)
        return {}

    decisions = []
    for row in ledger:
        receipt = resolve(row.get('ada_receipt'))
        if not receipt:
            continue
        decision = resolve(receipt.get('disposition'))
        if decision.get('ticket') != row.get('ticket'):
            gaps.append('unmatched Ada disposition')
            continue
        decisions.append(dict(ticket=row['ticket'], phase=row.get('phase'), operator=row.get('operator'),
                              decision=decision.get('decision'), by_rule=decision.get('by_rule'),
                              receipt=row['ada_receipt']['sha256'], effect=receipt.get('effect')))
    suite = resolve(state.get('report'))
    cases = {}
    for scope, born in state.get('born', {}).items():
        proof = resolve(born.get('archimedes'))
        if proof:
            inventory = proof.get('inventory', {}).get('cases', {})
            cases[scope] = dict(concrete_ids=list(inventory), tests=proof.get('tests'),
                                writers=proof.get('writers'), evidence=born['archimedes']['sha256'])
    healing = state.get('healing') or {}
    quality = dict(ada=decisions, cases=cases, report=state.get('report'),
                   summary=suite.get('summary'), green=suite.get('green'),
                   checks=[{k: row.get(k) for k in ('feature','key','status','spec_keys','born')}
                           for row in suite.get('rows', []) if isinstance(row, dict)],
                   repair_counts={k: len(v) for k,v in healing.get('attempts', {}).items()
                                  if isinstance(v, (dict, list))},
                   populations={k: len(state[k]) for k in ('faults','changes','deferred','retry',
                                'gate_failures','findings','turned_back') if isinstance(state.get(k), (list, dict))})
    if 'ledger' not in state:
        gaps.append('ledger unavailable')
    draft = read('draft.md')
    draft_record = None
    if draft is not None and skill_replies:
        ticket, op, ref = skill_replies[-1]
        reply = resolve(ref)
        value = reply.get('value')
        if (op == 'janus.compare' and reply.get('ticket') == ticket and isinstance(value, dict)
                and isinstance(value.get('draft'), str) and draft == value['draft'].encode('utf8')):
            draft_record = dict(ticket=ticket, sha256=hashlib.sha256(draft).hexdigest(), **magnitude(draft))
        else:
            gaps.append('unmatched Workshop draft')
    import skill_meter, effects
    gaps.extend('producer meter: '+e for e in state.get('meter_errors', []))
    observations = [resolve(ref) for ref in state.get('producer_effects', {}).values()]
    return dict(schema='constellation.telemetry/v1', lightboard_root=state.get('lightboard_root'),
                identity=state.get('identity'),
                effects=effects.project(observations, nodes, fetch, resolve, magnitude, gaps,
                                        effects.baselines(state, read, gaps)),
                skills=skill_meter.project(ledger, skill_replies, resolve, gaps),
                workshop_links=skill_meter.workshop_links(workshop_exchanges, read, gaps),
                accounting=meter(ledger), qualification=quality, ledger=rows, scheduler=state.get('swarm'),
                actors={k: meter(v) for k, v in groups.items()},
                rail=dict(clocks=intervals_by_owner, epoch_work=epoch_work, segment_last_s=clocks, marker_intervals=intervals, ada=ada),
                receipts=magnitude(receipts) if receipts is not None else None,
                primary=primary, patrons=Counter(p['patron'] for p in primary),
                contracts=contracts, nested_execute=nested,
                supergit=dict(workshop_draft=draft_record, lineage=lineage, nodes=nodes, owned=objects, current=totals(objects),
                              mechanical_marked=totals(o for o in objects if o['origin']=='mechanical')),
                delivery=dict(files=delivery, verified=totals(delivery)), gaps=gaps)


def snapshot(directory):
    """Write a replaceable local projection. Export errors never change settlement."""
    tmp = None
    try:
        root = Path(directory)
        result = report(root)
        with tempfile.NamedTemporaryFile(dir=root, prefix='.telemetry-', delete=False,
                                         mode='w', encoding='utf8') as out:
            tmp = Path(out.name)
            json.dump(result, out, sort_keys=True, indent=2)
        os.replace(tmp, root/'telemetry.json')
        return True
    except Exception as exc:
        try:
            print('Telemetry unavailable:', type(exc).__name__, file=sys.stderr)
        except Exception:
            pass
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def reporting(base):
    class ReportingRun(base):
        def record_step(self, frame, result, status='settled', edits=(), judged=None):
            with self.lock:
                value = super().record_step(frame, result, status, edits, judged)
                try:
                    import effects
                    effects.record(self, frame, result, status)
                except Exception as exc:
                    self.state.setdefault('meter_errors', []).append(type(exc).__name__)
                return value

        def run(self, capacity=None):
            try:
                return super().run(capacity)
            finally:
                snapshot(self.directory)

        def resume(self, capacity=None):
            try:
                return super().resume(capacity)
            finally:
                snapshot(self.directory)
    return ReportingRun


def host_window(records, start, end):
    """Wall-clock correlation only. Never use this to settle tickets."""
    from datetime import datetime
    from collections import Counter
    fields = ('input_tokens', 'cached_input_tokens', 'output_tokens',
              'reasoning_output_tokens', 'total_tokens')
    sums, coverage = Counter(), Counter()
    count = malformed = 0
    for line in records:
        try:
            event = json.loads(line)
            if event.get('type') != 'event_msg':
                continue
            payload = event['payload']
            if payload.get('type') != 'token_count':
                continue
            timestamp = datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
            if timestamp.tzinfo is None or not start <= timestamp.timestamp() < end:
                continue
            latest = (payload.get('info') or {}).get('last_token_usage')
            if not isinstance(latest, dict):
                raise ValueError
            for key in fields:
                number = latest.get(key)
                if type(number) is int and number >= 0:
                    sums[key] += number
                    coverage[key] += 1
            count += 1
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            malformed += 1
    return dict(start=start, end=end, usage_records=count, unreadable_records=malformed,
                reported={key:coverage[key] for key in fields},
                totals={key:sums[key] if coverage[key] else None for key in fields},
                attribution='Host records timestamped within ledger window. No ticket or call attribution.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session', type=Path)
    parser.add_argument('--host-session', help='Optional local Codex UUID for separate time-window usage')
    args = parser.parse_args()
    result = report(args.session)
    if args.host_session:
        from lightboard_rollout import session_file
        clock = result['rail']['clocks']['ledger']
        if clock['first_start'] is None:
            parser.error('no ledger time window')
        with session_file(args.host_session).open('rb') as stream:
            result['host_window'] = host_window(stream, clock['first_start'], clock['last_end'])
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
