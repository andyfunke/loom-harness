"""Read-only Octrl2 inputs, fresh Horus runs. Controlled actors, no model credit."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/chiron-constellation/scripts'))
import workshop

AUTHORITY = 'a956c1a2ec09d83f1a9245b430ac9d5df2f5b668ec61e47c80445cd71b846c5e'


def read(path):
    return json.loads(path.read_bytes())


def qualify(source, out, package):
    tickets = [r['ticket'] for r in read(source/'run.json')['ledger'] if r['phase']=='execute']
    requests = [read(source/(t+'.request.json')) for t in tickets]
    answers = [read(source/(t+'.reply.json')) for t in tickets[:4]]
    premise = requests[0]['inputs']['premise']
    assert hashlib.sha256(premise.encode()).hexdigest() == AUTHORITY
    assert tickets[3] == '1a968dfa8eb344509b80e2e7a7009d00'
    assert answers[1]['value'] == answers[3]['value']
    assert requests[2]['task'] == requests[4]['task']
    out.mkdir(parents=True, exist_ok=False)
    report = {}
    for mode in ('unchanged','changed','hold','resume'):
        folder = out/mode
        seen, decisions = [], []
        renewed = 'Check a new caller requirement for invalid inputs with the owner.'

        def actor(_, q):
            i = len(seen)
            seen.append(q['operator'])
            assert q['operator']==requests[i]['operator'] and q['inputs']['premise']==premise
            assert [x['value'] for x in q['inputs']['previous']] == [x['value'] for x in answers[:i]]
            if i == 4:
                assert mode in ('changed','resume') and q['inputs']['ada_transfer']['reason']==renewed
                assert renewed in q['task']
                return dict(ticket=q['ticket'],value={'question':'Does the new scope include invalid inputs?'},
                            next='ask',why='controlled neighboring question')
            return dict(answers[i],ticket=q['ticket'])

        def counsel(_, q):
            i = len(seen)
            assert len(q['previous'])==i-1 and q['proposal']==answers[i-1]['value']
            decisions.append(q['caller'])
            v = dict(move='continue', conflicts=[], reason='controlled contrast',
                     expected='separate obligations', alternative='hold', next_trigger='new observation')
            if i==2:
                v.update(operand='Check whether the internal state affects a commissioned output.',
                         delta='Janus introduced the stateful rival')
            elif i==3:
                v.update(operand='Compare order independence against the delegated choices.',
                         delta='Daedalus returned its revised challenge')
            elif i==4:
                if mode=='changed':
                    v.update(operand=renewed,delta='Counterfactual owner inquiry about domain expansion')
                elif mode in ('hold','resume'):
                    v.update(move='hold',reason='no changed grounds')
            return dict(ticket=q['ticket'],value=v)

        try:
            with contextlib.redirect_stdout(sys.stderr):
                workshop.start(package,folder,premise,'daedalus.construct',actor,review=counsel)
        except RuntimeError as e:
            if mode=='changed' or 'unsettled Workshop step Workshop/ROOT/04' not in str(e):
                raise
        state = read(folder/'run.json')
        actual = [x['ticket'] for x in state['ledger'] if x['phase']=='execute']
        assert decisions==actual[:4] and len(actual)==len(seen)==(5 if mode=='changed' else 4)
        def ref(o):
            raw=(folder/'refs'/o['sha256']).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==o['sha256']
            return json.loads(raw)
        row=next(x for x in state['ledger'] if x['ticket']==actual[3] and x['phase']=='review')
        decision=ref(ref(row['ada_receipt'])['disposition'])
        if mode=='changed':
            assert decision['redirect']['reason']==renewed
            assert workshop.audit(folder)['exchanges'][4]['from_ada']==actual[3]
        else:
            assert workshop.audit(folder,suspended=True)['suspended']
            assert decision['decision']=='blocked' and ref(state['suspended'])['ticket']==actual[3]
            assert decision['evidence']['reason']==('no changed grounds' if mode in ('hold','resume')
                                                     else 'missing changed question or observation')
        if mode=='resume':
            def resolve(_,q):
                assert q['phase']=='resume' and q['caller']==actual[3]
                return dict(ticket=q['ticket'],value=dict(move='continue',reason='new question',
                    operand=renewed,delta=q['observation'],conflicts=[],expected='owner answer',
                    alternative='hold',next_trigger='answer'))
            with contextlib.redirect_stdout(sys.stderr):
                workshop.start(package,folder,premise,'daedalus.construct',actor,
                               review=resolve,resume='Owner requests domain clarification')
            done=workshop.audit(folder)['exchanges']
            assert len(done)==5 and done[-1]['from_ada']==actual[3] and done[-2]['resumed']
            try:
                workshop.start(package,folder,premise,'daedalus.construct',actor,
                               review=resolve,resume='Owner requests domain clarification')
            except ValueError as e:
                assert 'no suspended' in str(e)
            else:
                raise AssertionError('duplicate resume')
        report[mode]=dict(seen=seen,review=actual[3],decision=decision['decision'],
                          effect=decision['evidence'],counsel=len(decisions))
    (out/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('output', type=Path)
    args=cli.parse_args()
    qualify(args.archive.resolve(),args.output.resolve(),Path(os.getenv('CHIRON_PACKAGE',ROOT/'runs/package')))
