"""Controlled closed-loop trials through live Horus settlement, not release commissions."""
import json, os, sys
from pathlib import Path
from materialize import ROOT, dispatch, pkg
from governor import Governor, digest
from audit_session import audit

# A producer converts units into packs; the consumer needs both packs and remainder.
# Faults are test inputs. No experiment supplies a trajectory or a governor verdict.
def pack(n):
    return divmod(n, 4)


def benefit(records):
    return sum(4*a+b for a,b in records)


class Trial:
    def __init__(self, root, name, source, enabled=True):
        self.name = name
        self.source = source
        self.work = root/name
        self.work.mkdir()
        self.target = self.work/'reader.json'
        self.target.write_text('[[2,3]]')
        self.expected = 11
        self.attempts = []
        self.seen = set()
        self.limits = None
        self.diagnoses = set()
        self.actual = []
        self.gov = Governor(source,self.measure)
        text = source.read_text(encoding="utf8")
        manifest = slices.manifest(text,'constellation',digest(source.read_bytes()),name)
        self.revision = manifest['authority']
        gen = slices.admit(text,self.work/'ast','constellation')
        if gen['gaps']:
            raise ValueError(gen['gaps'])
        self.run = dispatch.bind(pkg,manifest,self.work,
             {'horus':self.settle,'lovelace':self.ada},governor=self.gov if enabled else None,
             tools=lambda *_:['Read','Write'],settings=dict(mechanical=False))
        self.run.local.ticket=None

    def ada(self,op,f):
        result=self.gov.decide(f)
        return dict(ticket=f['ticket'],current=True,consumed=True,actor='lovelace',
                    revision=self.revision,output=f['output'],value=result['evidence'],**result)

    def settle(self,op,f):
        f['read_instruction']()
        work=f['read_reference'](f['inputs']['operation'])
        method=work['method']
        n=self.expected
        item=pack(n)
        if work.get('prior'):
            disposition=self.run.read(work['prior'])
            if disposition['decision'] not in ('blocked','terminal_hold') or not disposition['evidence']['move']:
                raise ValueError('unbound followup')
        if method=='wrong':
            item=(n//4,0)
        elif method=='lost':
            self.target.write_text('[[0,0]]')
        elif method=='missing':
            self.target.unlink(missing_ok=True)
        elif method=='learning':
            item=(n//4,0)
            if benefit([item])!=n:
                self.diagnoses.add('floor-only loses remainder')
        elif method=='changed':
            self.source.write_bytes(self.source.read_bytes()+b'\nChanged packet size.\n')
        elif method=='restore':
            item=pack(n)
        if method not in ('missing','lost','readback','probe','expand','close','publish'):
            self.target.write_text(json.dumps([item]))
        if method=='readback':
            self.diagnoses.add('observed '+(self.target.read_text() if self.target.exists() else 'no delivery'))
        if method=='expand':
            self.seen.update(work['population'])
        if method=='probe':
            actual=benefit([pack(7)])
            rival=benefit([(7//4,0)])
            if actual==rival:raise ValueError('blind rival')
            self.diagnoses.add(f'7 => {actual} vs {rival}')
        result=dict(produced=item,method=method,prior=work.get('prior'),retained=sorted(self.seen),
                    findings=sorted(self.diagnoses))
        ref=self.run.put('cut',result)
        self.actual.append(method)
        return dict(ticket=f['ticket'],actor='horus',current=True,consumed=True,
                    revision=self.revision,output=f['output'],value=result,evidence=ref)

    def measure(self,f,reply):
        product=reply['value']
        received=benefit(json.loads(self.target.read_bytes())) if self.target.exists() else None
        local=benefit([product['produced']])==self.expected
        external=None if received is None else received==self.expected
        if product['method']=='learning' and product['findings'] and not local:
            external=True
        self.attempts.append([local,external,received is not None])
        facts=dict(series=self.name,point=self.attempts[-1],required=received is None,
                   witness=dict(expected=self.expected,received=received,product=product),
                   alternative=callable(pack))
        if product['method']=='expand':
            facts['population']=sorted(self.seen)
        if product['method']=='close':
            facts['probes']=[[benefit([pack(n)]),4*(n//4)] for n in self.covered]
        if self.limits:
            facts.update(remaining=self.limits-len(self.actual),cost=2)
        return facts

    def step(self,method,prior=None,**more):
        index=len(self.actual)+1
        op='horus.settle'
        node=dict(self.run.book['operators'][op],operator=op,address=f'Admission/CUT/{index:02}',
                  position=index,job='Admission',scope='CUT',requires=[])
        work=dict(method=method,prior=prior,**more)
        f,result,review=self.run.perform(node,self.name,self.revision,{},dict(operation=work))
        accepted=review['decision']=='accept'
        if accepted:self.run.accept(f,result)
        self.run.record_step(f,result,status='settled' if accepted else 'rejected')
        self.run.retire(f,result,review['decision'])
        row=next(x for x in reversed(self.run.state['ledger']) if x.get('parallax') and x['ticket']==f['ticket'])
        receipt=self.run.read(row['ada_receipt'])
        disposition=self.run.read(receipt['disposition'])
        decision=disposition['evidence']
        return dict(method=method,ticket=f['ticket'],decision=review['decision'],
                    mode=decision['mode'] if isinstance(decision,dict) else row['parallax']['trajectory'],
                    move=decision['move'] if isinstance(decision,dict) else 'continue',
                    observation=self.attempts[-1] if self.attempts else None,
                    witness=result['value'],receipt=row['ada_receipt'],disposition=receipt['disposition'],
                    parallax=row['parallax'])

def experiment(root, name, methods, enabled):
    key=name+('Ada' if enabled else 'Base')
    source=root/(key+'.md')
    source.write_bytes(b"""# Pack reconciliation
R01 \xe2\x80\xa2 Pack \xe2\x80\xa2 Packs. Preserve all units including loose remainder.
R02 \xe2\x80\xa2 Read \xe2\x80\xa2 ROOT. Compare delivered units with incoming units.

## Epochs

| Epoch | Module | Contract |
|---|---|---|
| Packs | packs.py | none ~ pack ~ R01 |

## Ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| units | Packs | ROOT | `pack(n)` |
""")
    trial=Trial(root,key,source,enabled)
    trial.covered=[4,8,12]
    if name=='Budget':trial.limits=2
    log=[]
    for method in methods:
        step=trial.step(method,population=['exact','loose'] if method=='expand' else [])
        log.append(step)
        if step['decision']=='accept':continue
        move=step['move']
        # Only the receipt can select an alternative. A hold never replays the original send.
        if move in ('hold','inspect'):break
        follow={'trace':'readback','capture':'probe','alternate':'full',
                'distinguish':'probe','observe':'readback'}[move]
        log.append(trial.step(follow,step['disposition']))
        break
    report=audit(trial.work)
    if report['contracts'].get('FAIL'):raise ValueError('failed native contract '+key)
    return dict(directory=key,actions=trial.actual,steps=log,contracts=report['contracts'])


def main():
    global slices
    dispatch.verify(pkg)
    pat=pkg/'references/patrons'
    os.environ['SUPERGIT']=str(pat/'supergit/scripts/supergit/hashing.py')
    sys.path.insert(0,str(pat/'legis/scripts'))
    import slices
    if not sys.argv[1].isalnum():raise ValueError('fresh alphanumeric ticket required')
    root=ROOT/'runs'/sys.argv[1]
    root.mkdir()
    tests={
        'Healthy':(['full','full'],'FLOW'),
        'Disconnected':(['lost','close'],'TRACE'),
        'Learning':(['learning','wrong'],'CAPTURE'),
        'Repeated':(['wrong','wrong','wrong'],'TROUGH'),
        'Saturation':(['expand','expand','expand'],'SATURATED'),
        'Premature':(['close','finalize'],'CHALLENGE'),
        'Missing':(['missing','close'],'OBSERVE'),
        'Budget':(['full','expensive'],'CONSERVE'),
        'Premise':(['changed','close'],'REBIND'),
        'Recovery':(['wrong','restore','full'],'FLOW')}
    report={}
    for name,(methods,mode) in tests.items():
        pair={k:experiment(root,name,methods,k=='governed') for k in ('baseline','governed')}
        report[name]=pair
        (root/'report.json').write_text(json.dumps(report,indent=2))
        g=pair['governed']
        print(name,pair['baseline']['actions'],g['actions'],[x['mode'] for x in g['steps']],flush=True)
        if mode not in [x['mode'] for x in g['steps']]:raise ValueError('missing disposition '+mode)
        changed=pair['baseline']['actions']!=g['actions']
        if changed!=(name not in ('Healthy','Recovery')):raise ValueError('unexpected intervention')
if __name__=='__main__':main()
