"""Read native evidence without starting or resuming a job."""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def audit(folder, *, suspended=False):
    folder = Path(folder)
    run = json.loads((folder / 'run.json').read_bytes())
    binding=folder/'maintenance.json'
    maintenance=json.loads(binding.read_bytes()) if binding.exists() else None

    def read(key, directory='refs'):
        check(isinstance(key, str) and re.fullmatch('[0-9a-f]{64}', key), 'invalid reference')
        data = (folder / directory / key).read_bytes()
        payload = data if directory == 'refs' else json.dumps(
            {'text': data.decode()}, ensure_ascii=False, separators=(',', ':')).encode()
        check(sha(payload) == key, 'changed reference ' + key)
        return json.loads(data)

    admission = None
    if run.get('chiron'):
        from archived_rules import fingerprint
        admission = read(run['chiron']['sha256'])
        request, permit = admission['request'], admission['decision']
        check(admission == json.loads((folder/'chiron.json').read_bytes())
              and permit['binding']==fingerprint(request)
              and permit['status']=='authorized'
              and permit['target']==request['proposed']==run['identity']['commission']
              and request['revision']==run['identity']['authority']
              and request['caller']==run['identity']['execution'], 'unbound Chiron admission')
    if 'chiron_actions' in run:
        check(admission, 'missing Chiron admission')
        for ticket, phases in run['chiron_actions'].items():
            for phase, reference in phases.items():
                packet=read(reference['sha256'])
                action, accepted = packet['request'], packet['decision']
                check(action['parent']==admission['decision']['binding'] and action['caller']==ticket
                      and action['phase']==phase and fingerprint(action)==accepted['binding']
                      and accepted['status']=='authorized'
                      and accepted['target']==action['proposed'] in action['options'],
                      'changed Chiron authorization')
    if suspended:
        check(run.get('suspended') and run['identity']['commission']=='workshop', 'no suspended Workshop')
    rows, previous = [], None
    for line in (folder / 'receipts/records.jsonl').read_bytes().splitlines():
        item = json.loads(line)
        raw = json.dumps(item['record'], ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        check(item['prev'] == previous and sha(raw) == item['key'], 'broken receipt chain')
        previous = sha(line)
        rows.append(item['record'])
    check(rows, 'no native receipts')
    steps, interrupted = [], []
    construction = run['identity']['commission'] != 'workshop'
    def location(o):
        return f"{o['run']}/{o['address']}#{o['attempt']}"

    for r in rows:
        occ, ran = r['occurrence'], r.get('ran', {})
        if ran.get('mode') not in ('worker', 'script') or occ['phase'] != 'execute' or not occ.get('ticket'):
            continue
        ticket = occ['ticket']
        if ran['mode'] == 'script' and not r['refs']['request'] and not r['refs']['reply']:
            continue
        group = [v for v in rows if v['exchange'] == r['exchange']]
        key = location(occ)
        if construction and key not in run['ast'] and occ['operator'] in ('megistus.gates', 'examiner.independent'):
            retry = next((x['occurrence'] for x in rows if x.get('ran', {}).get('mode') == 'worker'
                          and all(x['occurrence'][k] == occ[k] for k in ('address','scope','run','operator','revision','phase'))
                          and x['occurrence']['attempt'] > occ['attempt']
                          and location(x['occurrence']) in run['ast']), None)
            check(retry and run['complete'] and not any(h[2] == ticket for h in run['history']),
                  'unresolved interruption ' + ticket)
            interrupted.append(dict(ticket=ticket, retry=retry['ticket'], outcome=ran['outcome'], reason=r['reason']))
            if ran['outcome'] == 'crashed':
                check(r['verdict'] == 'FAIL', 'unconfirmed crash')
                continue
        marks = [v['verdict'] for v in group if v['name'] == 'R.readonce']
        check(marks == ['PASS'] and ran['outcome'] == 'returned', 'unconfirmed read or return ' + ticket)
        request, reply = (read(r['refs'][k]) for k in ['request', 'reply'])
        check(request['ticket'] == reply['ticket'] == ticket and reply['consumed'] is True
              and request['operator'] == occ['operator'] and reply['revision'] == occ['revision']
              and request['output'] == reply['output'], 'mismatched exchange ' + ticket)
        if interrupted and ticket == interrupted[-1]['ticket']:
            continue
        node = run['ast'][key]
        entry = read(node.split('@')[1], 'ast/objects')
        check(entry['op'] == occ['operator'] and entry['step'] == key, 'mismatched AST node')
        value = sha(json.dumps(reply['value'], sort_keys=True).encode())
        if occ['operator'] == 'hecate.enumerate' and construction and isinstance(reply['value'], str):
            ref = run['case_lists'][occ['scope']]
            check(ref['address'] == occ['address'] + '/cases', 'wrong case address')
            tree = read(ref['sha256'])['tree']
            raw = reply['value']
            if raw == ticket + '-tree' and re.fullmatch('[a-f0-9]{32}', ticket):
                source = folder / 'records' / raw
            else:
                suffix = 'mechanical/' + occ['scope'].replace(':','-') + '/cases.json'
                check(raw.endswith('/' + suffix) and '..' not in suffix and re.fullmatch('[A-Za-z0-9_:-]+', occ['scope']), 'unknown case source')
                source = folder / suffix
            check(source.resolve().is_relative_to(folder.resolve()) and json.loads(source.read_bytes()) == tree,
                  'changed case source')
            value = sha(json.dumps(ref, sort_keys=True).encode())
        check(any(ref.endswith('@' + value) for ref in entry['out']), 'wrong AST output')
        steps.append(dict(ticket=ticket, operator=occ['operator'], request=r['refs']['request'],
                          reply=r['refs']['reply'], node=node))
    expected = [row['ticket'] for row in run['ledger'] if row['phase'] == 'execute']
    check(steps and Counter(expected) == Counter(s['ticket'] for s in steps + interrupted),
          'missing worker execution or unmatched execute ticket')
    check(all(any(x['ticket']==i['retry'] for x in steps) for i in interrupted),'missing settled retry')
    check(not run['active'], 'active tickets remain')
    recovery_links={}
    parent_only=[]
    if construction and ('ada_windows' in run or any(
            x['name']=='observer.complete' and x['verdict']=='PASS' for x in rows)
            and (folder/'proofs.json').exists()):
        index = {(x['ticket'],x['phase']):x for x in run['ledger']}
        for step in steps:
            t = step['ticket']
            executed = index[t,'execute']
            decided = index.get((t,'review'),executed)
            ada = read(decided['ada_receipt']['sha256'])
            disposition = read(ada['disposition']['sha256'])
            advice = decided['parallax']
            cast = read(advice['reference']['sha256'])
            journal = read(executed['execution']['sha256'])
            packet = cast['evidence']
            req, reply = read(step['request']), read(step['reply'])
            check(ada['occurrence']['ticket']==disposition['ticket']==cast['ticket']==packet['ticket']==t
                  and cast['execution']==executed['execution'] and ada['parallax']==advice
                  and cast['revision']==packet['revision']==req['revision']
                  and cast['result']['causal']==advice['causal']=='PASS'
                  and cast['result']['verdict']==advice['verdict']
                  and cast['result']['trajectory']==advice['trajectory']
                  and packet['operator']==step['operator'],'unbound governor receipt')
            locator = packet['receipts'][0]['locator']
            effect = read(locator)
            events = journal['events']
            check([e.get('action') if isinstance(e,dict) else e for e in events]
                  == ['send','start','finish','ack','seal']
                  and all(e['epoch']==t and e['ticket']==packet['root'] and e['revision']==req['revision']
                          for e in events[:-1])
                  and events[2]['evidence']==locator and events[2]['passed'] is True
                  and effect['ticket']==t and effect['revision']==req['revision']
                  and effect['value']==reply['value'] and effect['operator']==step['operator']
                  and effect['measurement']['history']==packet['history'],'changed governor effect')
            value=reply['value']
            if step['operator'] in ('horus.admit','examiner.independent','horus.flash','horus.deliver'):
                link=effect['measurement'].get('witness',{}).get('maintenance')
                check(link==maintenance,'changed maintenance binding')
                if link:
                    check(link['authority']==req['revision'] and link['parent']!=folder.name
                          and re.fullmatch('[0-9a-f]{64}',link['journal']),'invalid maintenance parent')
                    step['parent_journal']=link['journal']
            if isinstance(value,dict) and 'recovery' in value and step['operator'].startswith('megistus.'):
                recovery=read(value['recovery']['sha256'])
                frame=recovery['frame']
                binding=recovery['decision']['binding']
                ret=recovery['returned']
                ack=recovery['read']
                def key(obj):
                    return sha(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
                check(frame['occurrence']==t==ack['occurrence'] and frame['caller']==req['address']==ack['caller']
                      and frame['authority_revision']==req['revision'] and frame['run']==req['run']
                      and frame['epoch']==req['job'] and frame['attempt']==req['attempt']
                      and recovery['operator']==step['operator'] and ack['scope']==req['scope']
                      and frame['evidence_revision']==key([recovery['before'],recovery['stall']])
                      and binding==ret['binding'] and all(frame[k]==v for k,v in binding.items())
                      and key(recovery['decision'])==ret['program']==recovery['program'],'changed recovery binding')
                check(set(binding)==set('run epoch node caller occurrence attempt authority_revision evidence_revision'.split()),
                      'incomplete recovery identity')
                targets={'megistus.lower_plan':'megistus.plan','megistus.lower_code':'megistus.code',
                         'megistus.gates':'megistus.wire_gate'}
                check(binding['node']==targets.get(step['operator'],step['operator'])
                      and recovery['decision']['move'] in (['observe'] if step['operator']=='megistus.gates' else ['fresh','other'])
                      and re.fullmatch('[0-9a-f]{32}',recovery['child']) and recovery['child']!=t,'foreign recovery role')
                phases={'deciding':'stall','selected':'decision','claimed':'child','returned':'returned'}
                for phase,field in phases.items():
                    mark=json.loads((folder/'records'/(t+'-cc-'+phase)).read_bytes())
                    snapshot=read(mark['sha256'])
                    check(mark['address']=='recovery.'+phase and field in snapshot and snapshot['frame']==frame
                          and all(recovery[k]==v for k,v in snapshot.items() if k!='handshakes'),'changed claim')
                    if 'handshakes' in recovery:
                        want=[] if phase=='deciding' else ['govern','intervene'] if phase=='returned' else ['govern']
                        check(snapshot.get('handshakes',{})=={k:recovery['handshakes'][k] for k in want},'changed phase handshakes')
                if 'handshakes' not in recovery:
                    parent_only.append(recovery['child'])
                else:
                    for role,ticket,reply_key in [('govern',t,'decision'),('intervene',recovery['child'],'returned')]:
                        h=recovery['handshakes'][role]
                        eid=ticket+'/'+role
                        check(eid not in recovery_links and h['exchange']==eid and h['parent']==t+'/execute','wrong recovery parent')
                        group=[z for z in rows if z['exchange']==eid]
                        check([z['name'] for z in group]==['R.run','R.bound'] and all(
                              z['verdict']=='PASS' and z['parent']==h['parent'] and z['occurrence']['ticket']==ticket
                              and z['occurrence']['phase']==role and z['occurrence']['revision']==req['revision']
                              and z['refs']['request']==h['request'] and z['refs']['reply']==h['reply'] for z in group),
                              'unobserved recovery exchange')
                        request,answer=read(h['request']),read(h['reply'])
                        check(answer==recovery[reply_key] and answer['ticket']==request['ticket']==ticket
                              and answer['consumed'] is True and answer['evidence'] and request['binding']==binding
                              and (role=='govern' or request['program']==recovery['program']),'unbound child return')
                        recovery_links[eid]=h
                if step['operator']=='megistus.gates':
                    manifest=json.loads((folder/'manifest.json').read_bytes())
                    check(ack['matrix']=={x['id']:[x['from'],x['to']] for x in manifest['crossings']}
                          and set(ret['edges'])==set(ack['matrix']) and all(x['root_tests']>0 for x in ret['edges'].values()),
                          'unbound wire recovery')
                else:
                    check(value['files']==ret['files'] and len(value['files'])==len(ack['files'])
                          and all((folder/p).resolve().is_relative_to(folder.resolve())
                                  and sha((folder/p).read_bytes())==ack['files'][p] for p in value['files']),
                          'changed recovery consumer')
                step['recovery']=value['recovery']['sha256']
            child = disposition.get('value',{}).get('counsel',{}).get('consultation') if isinstance(disposition.get('value'),dict) else None
            if child:
                check(re.fullmatch('[0-9a-f]{32}',t),'invalid caller')
                directory=folder/'consultations'/t
                check(directory.resolve().is_relative_to(folder.resolve()),'invalid consultation path')
                sub=audit(directory)
                def subread(key):
                    check(re.fullmatch('[0-9a-f]{64}',key),'invalid child reference')
                    raw=(directory/'refs'/key).read_bytes()
                    check(sha(raw)==key,'changed child ref')
                    return json.loads(raw)
                first=subread(sub['exchanges'][0]['request'])
                origin=json.loads(subread(first['inputs']['premise']['sha256']))
                check(origin['ticket']==child['caller']==t and origin['revision']==req['revision']
                      and origin['target']==first['operator'] and origin['operator']==req['operator']
                      and sub['last_line_sha256']==child['audit'],'wrong consultation caller')
                counsel=disposition['value']['counsel']
                if 'patron' in counsel:
                    check(counsel['patron']==origin['target'] and counsel['question']==origin['question'],'substituted consultation')
                if disposition['value'].get('move')!='continue' and disposition['decision']=='accept':
                    renewed=disposition['value'].get('recheck',{})
                    check(renewed.get('point')==[True,True,True] and renewed.get('witness'),'unobserved recovery')
                actual=[]
                for event in sub['exchanges']:
                    answer=subread(event['reply'])
                    actual.append(dict(ticket=event['ticket'],operator=event['operator'],value=answer['value'],why=answer['evidence']))
                check(child['steps']==actual and child['recommendation']==answer['recommendation']
                      and disposition['value']['counsel']['consumed_ticket']==answer['ticket'],'wrong consumed return')
                step['consultation']=answer['ticket']
            step.update(ada=decided['ada_receipt']['sha256'],parallax=advice['reference']['sha256'],
                        decision=disposition['decision'],trajectory=advice['trajectory'])
    if run['identity']['commission'] == 'workshop':
        prior, coaching, transfer = [], None, None
        reviews = {r['ticket']: r for r in run['ledger'] if r['phase'] == 'review'}
        executions = {r['ticket']: r for r in run['ledger'] if r['phase'] == 'execute'}
        for step in steps:
            req, ans = read(step['request']), read(step['reply'])
            premise = read(req['inputs']['premise']['sha256'])
            check(sha(premise.encode()) == run['identity']['authority'], 'premise changed')
            check(read(req['inputs']['previous']['sha256']) == prior, 'broken continuation')
            if prior:
                check(continuation == step['operator'], 'wrong next recipient')
            if transfer:
                check(read(req['inputs']['ada_transfer']['sha256']) == transfer and
                      transfer['target']==step['operator'] and transfer['caller']==prior[-1]['ticket'],
                      'unbound intervention')
                if 'operand_sha256' in transfer:
                    from archived_rules import fingerprint
                    check(fingerprint(transfer['reason'])==transfer['operand_sha256']==ans.get('instruction_read'),
                          'missing effective instruction read')
                step['from_ada']=transfer['caller']
            else:
                check('ada_transfer' not in req['inputs'],'unexpected intervention')
            if coaching:
                check(read(req['inputs']['coaching']['sha256']) == coaching, 'missing Ada counterexample')
            else:
                check('coaching' not in req['inputs'], 'unexpected Ada counterexample')
            coaching = None
            row = reviews.get(step['ticket'])
            execution = executions[step['ticket']]
            if execution.get('execution'):
                advice = (row or execution)['parallax']
                cast = read(advice['reference']['sha256'])
                journal = read(execution['execution']['sha256'])
                proof = cast['evidence']
                check(cast['execution'] == execution['execution']
                      and cast['ticket'] == step['ticket'] == proof['ticket']
                      and cast['revision'] == req['revision'] == proof['revision']
                      and proof['operator'] == step['operator']
                      and cast['result']['causal'] == advice['causal'] == 'PASS'
                      and cast['result']['verdict'] == advice['verdict'], 'mismatched Ada cast')
                locator = req['inputs']['previous']['sha256']
                check(len(proof['receipts']) == 1 and proof['receipts'][0]['locator'] == locator
                      and any(isinstance(e, dict) and e.get('action') == 'finish'
                              and e.get('evidence') == locator and e.get('passed') is True
                              for e in journal['events']), 'unjoined Workshop observation')
                step['parallax'] = advice['reference']['sha256']
            if row and row.get('ada_receipt'):
                receipt = read(row['ada_receipt']['sha256'])
                decision = read(receipt['disposition']['sha256'])
                check(decision['ticket'] == step['ticket'] == receipt['occurrence']['ticket'],
                      'wrong Ada ticket')
                check(read(receipt['effect']['sha256']) == ans and receipt['parallax'] == row['parallax'],
                      'unbound Ada decision')
                step['ada'] = row['ada_receipt']['sha256']
                if decision.get('policy')=='Governer/v1' and decision['decision']!='repeat':
                    from archived_rules import successor, PIN
                    links = decision['evidence']
                    q = read(links['question']['sha256'])
                    d = read(links['disposition']['sha256'])
                    check(q['caller']==step['ticket'] and q['phase']=='review'
                          and q['revision']==req['revision'] and q['scope']==req['scope']
                          and q['address']==req['address'] and q['attempt']==req['attempt']
                          and q['current']==step['operator'] and q['previous']==prior
                          and q['proposal']==ans['value'] and q['proposed']==ans['continuation']
                          and q['parallax']==row['parallax'] and q['premise']==premise,
                          'wrong governing occurrence')
                    if 'polaris' in q:
                        from archived_polaris import verify
                        check(verify(q, read, (folder/'polaris.binding').read_text(encoding='ascii')), 'changed Polaris witness')
                    if admission and admission['request']['source']==PIN['commit']:
                        check(successor(q,lambda _:d.get('reply'))==d,'changed governing disposition')
                    step['governance']=links['disposition']['sha256']
                    if decision['decision']=='blocked':
                        resumed=run.get('resumed',{}).get(step['ticket'])
                        if resumed:
                            packet=read(resumed['sha256'])
                            child, disposition=packet['request'], packet['decision']
                            saved=read(child['suspended']['sha256'])
                            check(saved['review']==decision and saved['result']==ans
                                  and saved['ticket']==step['ticket'] and saved['prior']==prior
                                  and child==dict(q,phase='resume',suspended=child['suspended'],
                                                  observation=child['observation'],
                                                  options=(['daedalus.construct'] if q.get('polaris',{}).get('status')=='hold'
                                                           else q['options']))
                                  and child['observation'].strip() and disposition['status']=='authorized'
                                  and successor(child,lambda _:disposition.get('reply'))==disposition,
                                  'unbound Workshop resumption')
                            continuation=disposition['target']
                            reason=disposition.get('operand') or disposition['reply']['value']['reason']
                            transfer=dict(mode='RESUME',target=continuation,proposed=q['proposed'],
                                          caller=step['ticket'],reason=reason,operand_sha256=fingerprint(reason),
                                          source=resumed)
                            if q.get('constraint') and 'coverage' in q['constraint']:
                                transfer['coverage']=q['constraint']['coverage']
                            step['resumed']=resumed['sha256']
                            prior.append(dict(operator=step['operator'],ticket=step['ticket'],
                                              value=ans['value'],why=ans['evidence']))
                            continue
                        check(suspended and step is steps[-1], 'unsettled review')
                        pending=read(run['suspended']['sha256'])
                        check(pending['ticket']==step['ticket'] and pending['review']==decision
                              and pending['result']==ans and pending['prior']==prior,
                              'wrong suspended caller')
                        continuation='held'
                        transfer=None
                        step['hold']=links['reason']
                        continue
                    check(d['status']=='authorized' and d['target']==links['next_trigger']
                          and d['target']==decision.get('redirect',{}).get('target',ans['continuation']),
                          'unrealized continuation')
                    if 'reply' in d:
                        check(decision['judgment']==dict(d['reply']['value'],caller=q['caller'],
                              revision=q['revision'],proposed=q['proposed']), 'changed informed response')
                    if decision.get('redirect'):
                        check(decision['redirect']['source']==links['disposition']
                              and decision['redirect']['reason']==(d.get('operand') or d['reply']['value']['reason']),
                              'changed effective operand')
                if 'judgment' in decision:
                    j=decision['judgment']
                    check(j['caller']==step['ticket'] and j['revision']==req['revision']
                          and j['proposed']==ans['continuation'] and
                          ((j['move']=='continue' and not j['conflicts'] and
                            decision.get('redirect',{}).get('target',ans['continuation'])==ans['continuation'])
                           or j['move']==decision.get('redirect',{}).get('target')), 'changed semantic judgment')
                    step['judgment']=j
                if decision['decision'] == 'repeat':
                    check(decision.get('counterexample') and ans.get('stall'), 'unexplained repeat')
                    coaching = decision
                    continuation = step['operator']
                    continue
                check(decision['decision'] == 'accept', 'unsettled review')
            transfer=None
            continuation = ans['continuation']
            if row and row.get('ada_receipt') and decision.get('redirect'):
                transfer=dict(decision['redirect'],receipt=row['ada_receipt'])
                check(transfer['proposed']==continuation and transfer['caller']==step['ticket'],
                      'changed proposed route')
                continuation=transfer['target']
                step['redirect']=transfer
            if continuation=='return':
                check(json.loads(premise)['ticket']==ans['caller'] and ans['recommendation'],
                      'unbound consultation')
            prior.append(dict(operator=step['operator'], ticket=step['ticket'],
                              value=ans['value'], why=ans['evidence']))
        check((continuation=='held' if suspended else continuation in ('ask','draft','return'))
              and transfer is None, 'unfinished Workshop')
        draft = folder/'draft.md'
        if draft.exists():
            check(continuation == 'draft' and isinstance(ans['value'], dict)
                  and isinstance(ans['value'].get('draft'), str)
                  and draft.read_bytes() == ans['value']['draft'].encode('utf8'),
                  'draft differs from accepted return')
    runs=[z for z in rows if z['name']=='R.run']
    check(Counter(z['exchange'] for z in runs if z['occurrence']['phase'] in ('govern','intervene'))==
          Counter(recovery_links.keys()),'unmatched recovery exchange')
    verified=[]
    for z in runs:
        refs=z['refs']
        if not (refs['request'] and refs['reply']):continue
        incoming,outgoing=read(refs['request']),read(refs['reply'])
        ticket=z['occurrence']['ticket']
        if not isinstance(incoming,dict) or not isinstance(outgoing,dict):continue
        if (ticket and incoming.get('ticket')==ticket==outgoing.get('ticket') and outgoing.get('consumed') is True
                and z['ran']['outcome']=='returned' and any(
                    k['name']=='R.bound' and k['verdict']=='PASS' and k['exchange']==z['exchange'] for k in rows)):
            verified.append(z['exchange'])
    summary=dict(bound_pairs=verified,exchanges=len(runs),by_mode=dict(Counter(z['ran']['mode'] for z in runs)),
                 paired_refs=sum(bool(z['refs']['request'] and z['refs']['reply']) for z in runs),
                 main_execute=len(steps),recovery=recovery_links,parent_only_children=parent_only,
                 holds_by_reason=dict(Counter(z['reason'] for z in rows if z['verdict']=='HOLD')))
    gaps = Counter(x['name'] for x in rows if x['verdict'] != 'PASS')
    return dict(suspended=suspended,handshakes=summary,exchanges=steps, interrupted=interrupted, contracts=dict(Counter(x['verdict'] for x in rows)), unresolved=dict(gaps),
                last_line_sha256=previous, scope='worker and script exchanges only, no release judgment')


if __name__ == '__main__':
    try:
        print(json.dumps(audit(sys.argv[1],suspended='--suspended' in sys.argv[2:]), indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        sys.exit('HOLD: ' + str(exc))
