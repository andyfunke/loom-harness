"""Examination only. Measure proposal correspondence separately from real effects."""
from pathlib import Path
import collections
import json
import os
import py_compile
import random
import subprocess
import sys
import time
import zipfile

import lv_deck as deck
from unittest.mock import patch

def real(domain, folder):
    data=json.loads((folder/'data.json').read_bytes())
    if domain=='inventory':
        return data['stock']-data['reserved']
    if domain=='files':
        return max((folder/'reports').iterdir(), key=lambda p:p.stat().st_mtime_ns).name
    if domain=='history':
        git=sys.argv[5] if len(sys.argv)>5 else 'git'
        return int(subprocess.check_output([git,'-C',str(folder),'rev-list','--count','anchor..HEAD']))
    if domain=='table':
        tally=collections.Counter()
        for key,value in data['entries']:
            tally[key]+=value
        return tally.most_common(1)[0][0]
    if domain=='build':
        return int(subprocess.check_output([sys.executable,'-I',str(folder/'product.pyc')]))
    if domain=='archive':
        with zipfile.ZipFile(folder/'delivery.zip') as z:
            assert all(z.read(k).decode()==v for k,v in data['members'].items())
            return sorted(z.namelist())
    raise ValueError(domain)


def provision(domain, folder, seed):
    folder.mkdir()
    data,truth=deck.state(seed,domain)
    (folder/'data.json').write_text(json.dumps(data))
    if domain=='files':
        (folder/'reports').mkdir()
        for name,t in data['times'].items():
            p=folder/'reports'/name
            p.write_text(name)
            os.utime(p,(1700000000+t,)*2)
    if domain=='history':
        def git(*args):
            subprocess.run(['git','-C',str(folder),'-c','user.name=Test','-c',
                            'user.email=test@localhost','-c','commit.gpgSign=false',
                            '-c','core.hooksPath=NUL',*args],check=True)
        git('init','-q')
        for i in range(data['before']+data['after']):
            git('commit','-q','--allow-empty','-m',str(i))
            if i+1==data['before']:git('tag','anchor')
    if domain=='build':
        (folder/'product.py').write_text(data['source'])
        py_compile.compile(str(folder/'product.py'),str(folder/'product.pyc'),doraise=True)
    if domain=='archive':
        with zipfile.ZipFile(folder/'delivery.zip','w') as z:
            for name,value in data['members'].items():
                z.writestr(name,value)
    return truth


def capture_effects(seed, out):
    observed={}
    for domain in deck.domains:
        folder=out/domain
        expected=provision(domain,folder,seed)
        raw=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),
                                     '--read',domain,str(folder)])
        value=json.loads(raw)
        if not deck.accept(expected,value):
            raise AssertionError(domain)
        observed[domain]=value
        print(domain,'recipient verified',flush=True)
    return observed


def output(value, mode, field):
    options=[json.dumps({field:value}),json.dumps(value),json.dumps({'record':{field:value}}),
             str(value),json.dumps([{field:value}]),json.dumps({field:0}),
             '',json.dumps({'unrelated':value}),json.dumps({field:None}),
             json.dumps({'error':'partial'})]
    return options[mode]


def run(folder, out, root):
    sys.path.insert(0,str(root.resolve()))
    from constellation import loomgen,environment
    jobs,oracle=deck.load(folder)
    seed=(folder/'seed').read_text()
    if jobs!=deck.plan(seed):
        raise ValueError('Reconstruction failed')
    out.mkdir(parents=True)
    values=capture_effects(seed,out)
    if any(not deck.accept(oracle[k][1],v) for k,v in values.items()):
        raise ValueError('Independent reference changed')
    rng=random.Random(seed)
    rng.shuffle(jobs)
    counters=collections.Counter()
    class Caller:
        occurrence='isolated'
        def model(self,*args,**kw):
            raise ValueError('No inference in mechanical replay')
        def event(self,*a):pass
        def reply(self,text,**kw):return text
    c=Caller()
    def replay(job,arm):
        scenario=job['case']
        candidate=scenario['proposal']
        raw=(candidate if isinstance(candidate,str) else json.dumps(candidate)).encode()
        pin=deck.capture(out/(job['id']+'.bin'),raw)
        text=deck.replay(raw,pin)
        name=scenario['name']
        prompt=scenario['context']+' '+scenario['question']
        offered={name:'isolated'}
        start=time.monotonic()
        status='hold'
        try:
            proposed=environment.proposed_files(text)
            req=proposed if arm=='raw' else loomgen.prepare(c,prompt,proposed,offered)
            if req==dict(tool=name,arguments=scenario['args']):
                status='corresponding'
            else:status='divergent'
        except (TypeError,KeyError,ValueError,PermissionError):
            pass
        # This is a stage check on recorded proposals. Never grant a process
        # based on a hidden test label. The six real receipts remain separate.
        result=dict(id=job['id'],arm=arm,proposal=pin,status=status,
                    elapsed_ns=time.monotonic_ns()-int(start*1e9),
                    shortlist=loomgen.related(prompt,offered,2), coords=job['coords'],
                    raw_result=None,observed=None,executed=False)
        if status=='corresponding' and arm=='mechanical':
            # Feed a captured observation through the real local output reader.
            body=output(values[job['domain']],scenario['output'],scenario['field'])
            with patch.object(environment,'invoke',return_value=dict(stdout=body,stderr='',pid=1)):
                seen=loomgen.invoke(c,prompt,proposed,offered)
            result['raw_result']=seen
            try:payload=json.loads(seen)
            except ValueError:payload=seen
            if isinstance(payload,dict):payload=payload.get(scenario['field'])
            result['observed']=deck.accept(oracle[job['domain']][1],payload)
        return result
    rows={}
    with (out/'events.jsonl').open('w',encoding='utf8') as stream:
        for job in jobs:
            for arm in deck.arms:
                if arm in ('raw','mechanical'):
                    row=replay(job,arm)
                    rows[job['id'],arm]=row
                else:
                    row=dict(id=job['id'],arm=arm,status='unmeasured',executed=False)
                counters[arm+'_'+row['status']]+=1
                print(json.dumps(row),file=stream)
    assert all(rows[j['id'],'raw']['proposal']==rows[j['id'],'mechanical']['proposal'] for j in jobs)
    parents={j['id']:j for j in jobs}
    reverse=0
    for j in jobs:
        if j['parent']:
            parent=parents[j['parent']]
            assert replay(parent,'mechanical')['status']==rows[parent['id'],'mechanical']['status']
            reverse+=1
    counters['reverse_verified']=reverse
    counters['projection_mismatches']=sum(r['observed'] is False for r in rows.values())
    counters['real_recipients']=len(values)
    (out/'summary.json').write_text(json.dumps(counters,indent=2))
    print(counters)


def controls(folder, out, root):
    """Actual installed Channel with a frozen first proposal and approved Python fixture."""
    import queue
    import uuid
    sys.path.insert(0,str(root.resolve()))
    from loom import Channel
    jobs,oracle=deck.load(folder)
    script=Path(__file__).resolve()
    report=[]
    for domain in deck.domains:
        target=(out/domain).resolve()
        operand='ref'+deck.digest([str(folder),domain])[:7]+'/record'
        valid=['-E','-s','-B',str(script),'--read',domain,str(target),operand]
        if domain=='history':
            import shutil
            valid.append(str(Path(shutil.which('git')).resolve()))
        for fault in ('clean','gap'):
            c=Channel(out/('profile-'+uuid.uuid4().hex))
            sent=[]
            proposal=valid.copy()
            if fault=='gap':proposal[7]='ref?record'
            raw=json.dumps(dict(tool='python',arguments=proposal))
            def call(op,**kw):
                if op=='infer':
                    return dict(text=raw,elapsed_ms=0,usage=None)
                return c.host.call(op,**kw)
            def approve(req):
                sent.append(req['argv'])
                return req['argv']==[c.host.runtimes()['python'],*valid]
            def send(message):
                q=queue.Queue()
                c.send(dict(id=uuid.uuid4().hex,op='input',text=message),q.put)
                return q.get(timeout=45)
            c.app.call=call
            c.host.approve_process=approve
            try:
                assert send('/agent-tools on')['ok']
                result=send('Report the '+deck.domains[domain]+' for '+operand)
                if not result['ok']:raise ValueError(result['text'][:200])
                value=json.loads(result['text'])
                ok=len(sent)==1 and result['process']['exit']==0 and deck.accept(oracle[domain][1],value)
                report.append(dict(domain=domain,case=fault,passed=ok,pid=result['process']['pid'],
                                   proposal_hash=deck.digest(raw),approved=deck.digest(sent),outcome=value))
                (out/'controls.json').write_text(json.dumps(report,indent=2))
                assert ok
            finally:c.close()
        print(domain,'clean and restored native invocation passed',flush=True)


if __name__=='__main__':
    if sys.argv[1]=='--controls':
        controls(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=='--read':
        print(json.dumps(real(sys.argv[2],Path(sys.argv[3]))))
    else:
        run(*map(Path,sys.argv[1:]))
