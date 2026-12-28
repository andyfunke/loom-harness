"""Matched, bounded controls. Exercises native Horus settlement, not human judgment or release."""
import json,os,sys,time
import qualify_governor as q
from materialize import pkg,ROOT,dispatch

def direct(n,width):
    """Bounded fresh candidate given only the promise and units, no failed candidate."""
    return (n//width,n%width)

def read(pair,damaged):
    return pair[0]*4+(0 if damaged else pair[1])

class Pair(q.Trial):
    def settle(self,op,f):
        f['read_instruction']()
        task=f['read_reference'](f['inputs']['operation'])
        arm=task['method']
        if task.get('prior'):
            d=self.run.read(task['prior'])
            # No earlier send is repeated. Consume only the decision for this branch.
            if d['decision']!='blocked' or d['evidence']['move']!=self.required:
                raise ValueError('wrong deciding return')
        actual=(2,3) if self.required=='trace' else (2,0)
        damaged=self.required=='trace'
        evidence={}
        if arm=='A':
            # The same fixed inputs expose a reader that ignores loose units.
            evidence['before']=[read(x,damaged) for x in [(2,3),(2,0)]]
            if evidence['before']!=[11,8]:damaged=False
            evidence['after']=[read(x,damaged) for x in [(2,3),(2,0)]]
        elif arm=='B':
            actual=direct(11,4)
        got=read(actual,damaged)
        neighbor=read((3,0),damaged)
        result=dict(candidate=actual,received=got,neighbor=neighbor,control=evidence,
                    prior=task.get('prior'),arm=arm)
        self.actual.append(result)
        return dict(ticket=f['ticket'],actor='horus',current=True,consumed=True,
                    revision=self.revision,output=f['output'],value=result,evidence=self.run.put('cut',result))

    def measure(self,f,reply):
        x=reply['value']
        self.attempts.append([x['candidate']==(2,3) or x['candidate']==[2,3],x['received']==11,True])
        return dict(series='same order',point=self.attempts[-1],alternative=True,
                    regression=x['neighbor']!=12,witness=x)

def main(name):
    dispatch.verify(pkg)
    pat=pkg/'references/patrons'
    os.environ['SUPERGIT']=str(pat/'supergit/scripts/supergit/hashing.py')
    sys.path.insert(0,str(pat/'legis/scripts'))
    import slices
    q.slices=slices
    if not name.isalnum():raise ValueError('supply a fresh ticket')
    root=ROOT/'runs'/name
    root.mkdir()
    source=root/'Order.md'
    source.write_bytes("""# Order
R01 • Pack • Packs. Preserve eleven units with four per pack.
R02 • Read • ROOT. Credit eleven units and preserve twelve on the neighbor.

## Epochs

| Epoch | Module | Contract |
|---|---|---|
| Packs | packs.py | none ~ pack ~ R01 |

## Ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|---|
| units | Packs | ROOT | `pack(n)` |
""".encode())
    runs={}
    for move,eligible in [('trace','A'),('alternate','B')]:
        for arm in ['withheld',eligible]:
            key=move+arm
            trial=Pair(root,key,source,True)
            trial.required=move
            start=time.monotonic()
            log=[trial.step('initial')]
            if move=='alternate':log.append(trial.step('repeat'))
            if log[-1]['move']!=move:raise ValueError('expected '+move)
            # Withholding is limited to this read-only experiment. No live safety obligation.
            log.append(trial.step(arm,log[-1]['disposition']))
            elapsed=time.monotonic()-start
            final=trial.actual[-1]
            audit=q.audit(trial.work)
            if (audit['contracts'].get('FAIL') or final['neighbor']!=12 or
                (final['received']==11)!=(arm==eligible) or len(log)>3):
                raise ValueError(key)
            runs[key]=dict(steps=log,elapsed_seconds=elapsed,received=final['received'],
                           tokens=None,cost=None,contracts=audit['contracts'])
            print(key,final,flush=True)
        assert [s['observation'] for s in runs[move+'withheld']['steps'][:-1]]==[
            s['observation'] for s in runs[move+eligible]['steps'][:-1]]
    (root/'report.json').write_text(json.dumps(runs,indent=2))

if __name__=='__main__':main(sys.argv[1])
