"""Reconstruct observed occurrences. The source index never authorizes an event."""
from collections import Counter
import json


def workshop_links(exchanges, read, gaps):
    """Match the previous value supplied to each Workshop recipient to the prior return."""
    prior, links = {}, []
    for ticket, op, request_sha, reply_sha in exchanges:
        try:
            def get(key):
                if not isinstance(key, str) or len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
                    raise ValueError
                return json.loads(read('refs/'+key, key) or b'')

            request, reply = get(request_sha), get(reply_sha)
            if (request['ticket'] != ticket or request['operator'] != op
                    or reply['ticket'] != ticket or request['revision'] != reply['revision']
                    or request['recipient'] != reply['actor'] or reply['consumed'] is not True):
                raise ValueError
            previous_sha = request['inputs']['previous']['sha256']
            previous = get(previous_sha)
            if not isinstance(previous, list):
                raise ValueError
            if previous:
                last = previous[-1]
                source = last['ticket']
                parent_op, parent, digest = prior[source]
                if (last['operator'] != parent_op or parent['revision'] != request['revision']
                        or json.dumps(last['value'], sort_keys=True) != json.dumps(parent['value'], sort_keys=True)):
                    raise ValueError
                link = dict(source=source, target=ticket, producer=parent_op, recipient=op,
                            prior_reply=digest, prior_input=previous_sha, request=request_sha, reply=reply_sha)
                if (parent_op, op) == ('megistus.rules', 'megistus.cases'):
                    rules = parent['value']['rules']
                    cases = reply['value']['cases']
                    if (not isinstance(rules, dict) or not rules or not isinstance(cases, dict)
                            or cases.keys() != rules.keys()
                            or not all(isinstance(v, list) and len(v) == 3 and all(v) for v in cases.values())):
                        raise ValueError
                    link['matched_rule_triples'] = len(rules)
                if op == 'megistus.rules':
                    import effects
                    baseline = next((v for v in reversed(previous)
                                     if v.get('operator') == op), None)
                    if baseline:
                        old_op, old_reply, old_digest = prior[baseline['ticket']]
                        if (old_op != op or old_reply['revision'] != request['revision']
                                or baseline['value'] != old_reply['value']):
                            raise ValueError
                        link['rule_map_baseline'] = old_digest
                        link['rule_map_changes'] = effects.rule_changes(
                            old_reply['value']['rules'], reply['value']['rules'])
                links.append(link)
            prior[ticket] = (op, reply, reply_sha)
        except (AttributeError, KeyError, TypeError, ValueError, IndexError):
            gaps.append('unmatched Workshop handoff '+str(ticket))
    return links


def project(ledger, replies, resolve, gaps):
    """resolve checks the content digest in this session before parsing an object."""
    calls, actors, outcomes = Counter(), Counter(), Counter()
    executions, journals, reviews = {}, {}, {}
    seen, actions = set(), Counter()
    claims = traces = 0
    for row in ledger:
        ticket, op = row.get('ticket'), row.get('operator')
        for span in row.get('observations', []):
            key = span.get('id')
            if not key or key in seen:
                gaps.append('missing or repeated binding identity')
                continue
            seen.add(key)
            calls[op or 'unknown'] += 1
            actors[row.get('actor') or 'unknown'] += 1
            outcomes[span.get('status', 'unknown')] += 1
            claims += len(span.get('skills', [])) + span.get('unverified_claims', 0)
        if row.get('phase') != 'execute' or not row.get('execution'):
            continue
        ref = row['execution']
        sha = ref.get('sha256')
        revisions = {span.get('revision') for span in row.get('observations', [])}
        if not sha or len(revisions) != 1 or None in revisions:
            gaps.append('missing execution identity')
            continue
        revision = revisions.pop()
        journal = resolve(ref)
        events = journal.get('events')
        if not isinstance(events, list):
            gaps.append('missing Parallax journal')
            continue
        sequence = []
        for item in events:
            if isinstance(item, dict):
                if (item.get('epoch') != ticket or item.get('revision') != revision
                        or item.get('action') not in ('send', 'start', 'finish', 'ack')):
                    break
                sequence.append(item['action'])
            elif item in ('seal', 'invalidate'):
                sequence.append(item)
            else:
                break
        if len(sequence) != len(events):
            gaps.append('foreign or malformed Parallax journal')
            continue
        if sha not in journals:
            actions.update(sequence)
            journals[sha] = dict(ticket=ticket, operator=op, events=sequence)
        executions[ticket, revision, sha] = op

    for row in ledger:
        if not row.get('parallax'):
            continue
        rule = row.get('phase') == 'execute'
        if rule:
            # Code-first Horus attaches the review to the producer's execute row.
            receipt = resolve(row.get('ada_receipt'))
            occ = receipt.get('occurrence', {})
            if (receipt.get('actor') != 'lovelace' or receipt.get('phase') != 'execute'
                    or receipt.get('parallax') != row['parallax']
                    or occ.get('ticket') != row.get('ticket')
                    or occ.get('operator') != row.get('operator')
                    or occ.get('revision') not in {s.get('revision') for s in row.get('observations', [])}):
                gaps.append('unmatched rule review')
                continue
        elif (row.get('phase') != 'review' or row.get('actor') != 'lovelace'
              or row.get('operator') != 'ada.checkpoint'):
            continue
        ref = row['parallax'].get('reference') or {}
        sha = ref.get('sha256')
        data = resolve(ref)
        evidence, result = data.get('evidence'), data.get('result')
        ticket, revision = row.get('ticket'), data.get('revision')
        execution = (data.get('execution') or {}).get('sha256')
        op = executions.get((ticket, revision, execution))
        if (not sha or not op or data.get('ticket') != ticket or not isinstance(evidence, dict)
                or any(span.get('revision') != revision for span in row.get('observations', []))
                or evidence.get('ticket') != ticket or evidence.get('revision') != revision
                or evidence.get('operator') != op or not isinstance(result, dict)
                or result.get('verdict') not in ('PASS', 'FAIL', 'HOLD')
                or result.get('causal') not in ('PASS', 'FAIL', 'HOLD')
                or result.get('trajectory') not in ('OBSERVE','FLOW','PROVISIONAL','TRACE','CAPTURE','TROUGH')
                or any(row['parallax'].get(k, result[k]) != result[k]
                       for k in ('verdict','causal','trajectory'))):
            gaps.append('unmatched Parallax review')
            continue
        reviews[sha] = dict(ticket=ticket, revision=revision, operator=op, execution=execution,
                            reference=sha, rule_row=rule, **{k:result[k] for k in ('verdict','causal','trajectory')})

    sizes, units, counted = [], Counter(), set()
    for ticket, op, ref in replies:
        reply = resolve(ref)
        key = (ticket, ref.get('sha256'))
        if not ticket or reply.get('ticket') != ticket or key in counted:
            gaps.append('unmatched or repeated reply')
            continue
        counted.add(key)
        value = reply.get('value')
        if value is None:
            continue
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(',', ':'))
        sizes.append(dict(ticket=ticket, operator=op, sha256=key[1], characters=len(text),
                          bytes=len(text.encode('utf8', 'replace')), lines=len(text.splitlines())))
        if not isinstance(value, dict):
            continue
        if op == 'janus.compare' and 'trace' in value:
            traces += 1
        field = {'hecate.sentences':'sentences', 'megistus.rules':'rules', 'megistus.cases':'cases'}.get(op)
        if field and isinstance(value.get(field), (list, dict)):
            units[field] += len(value[field])
            if field == 'cases' and isinstance(value[field], dict):
                units['examples'] += sum(len(v) for v in value[field].values() if isinstance(v, list))

    return dict(schema='constellation.occurrences/v2', binding_calls=calls, binding_actors=actors,
                binding_outcomes=outcomes, unverified_actor_records=claims, unverified_traces=traces,
                parallax=dict(owner='lovelace', spell='Parallax', completed_reviews=len(reviews) or None,
                              reviews=list(reviews.values()), events=actions, journals=journals,
                              verdicts=Counter(r['verdict'] for r in reviews.values())),
                serialized_values=sizes, returned_items=units,
                coverage='Only joined review references establish completed Parallax reviews. '
                         'Unknown activity is not zero. Returned items do not prove transformations.')
