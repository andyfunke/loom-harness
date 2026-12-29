"""Opt-in natural-language holdout. Compiler, model and sandboxed data are local."""
import hashlib
import json
import os
import queue
import random
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path
from unittest.mock import patch

questions = [
    'What is the reading of the north pier tide gauge?',
    'Give me the current tide level at the north pier.',
    'Current water height at the northern dock?',
    'north peir tide reading rn?',
    'What is the reading of the north pier tide gauge?',
    'What is the reading of the north pier tide gauge?',
]


def grade(actual, answer, expected, executed, ok, opaque):
    if not executed:
        return 'unverified' if ok else 'hold'
    if opaque:
        return 'underdetermined'
    if actual != expected:
        return 'wrong recipient'
    return 'verified' if ok and answer.strip()==str(expected) else 'wrong return'


def run(root, dest, seal):
    if os.getenv('LOOM_LIVE_DISCOVERY')!='loom-lc':
        raise SystemExit('Enable the disposable local model explicitly')
    os.environ.pop('LOOM_ENDPOINT',None)
    dest.mkdir(parents=True)
    for name,pin in json.loads(seal.read_bytes())['pins'].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('Product changed')
    sys.path.insert(0,str(root))
    from loom import Channel
    seed=secrets.token_hex(8)
    rng=random.Random(seed)
    data=[rng.randrange(100,500),rng.randrange(501,900)]
    source=dest/'Gauge.cs'
    source.write_text('''class Gauge {
      static void Main() {
        string path=System.Reflection.Assembly.GetExecutingAssembly().Location;
        System.Console.WriteLine(System.IO.File.ReadAllText(path+".reading"));
      }
    }''')
    binary=dest/'sensor.exe'
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(compiler),'/nologo','/out:'+str(binary),str(source)],check=True)
    raw=binary.read_bytes()
    neutral=[secrets.token_hex(5) for _ in data]
    order=list(range(len(questions)))
    rng.shuffle(order)
    for i in order:
        folder=dest/str(i)
        tools=folder/'bin'
        tools.mkdir(parents=True)
        names=neutral if i>=4 else [s+'-tide-'+seed[:4] for s in ('north-pier','south-pier')]
        paths={}
        for j,name in enumerate(names):
            p=tools/(name+'.exe')
            p.write_bytes(raw)
            reading=data[j if i!=5 else 1-j]
            Path(str(p)+'.reading').write_text(str(reading))
            paths[p]=reading
        c=Channel(folder/'profile')
        calls=[]
        approvals=[]
        def approve(req):
            path=Path(req['argv'][0])
            allowed=path in paths and path.read_bytes()==raw
            approvals.append(dict(name=path.name,allowed=allowed))
            return allowed
        def call(op,**kw):
            value=c.host.call(op,**kw)
            if op=='infer':
                calls.append(dict(ms=value['elapsed_ms'],usage=value.get('usage'),text=value['text']))
            return value
        def send(text='',op='input',**kw):
            q=queue.Queue()
            c.send(dict(id=uuid.uuid4().hex,op=op,text=text,**kw),q.put)
            return q.get(timeout=240)
        c.host.approve_process=approve
        c.app.call=call
        try:
            with patch.dict(os.environ,{'PATH':str(tools)}):
                assert send(op='settings',endpoint='http://127.0.0.1:1234/v1',model='loom-lc')['ok']
                assert send('/agent-tools on')['ok']
                start=time.monotonic()
                result=send(questions[i])
                elapsed=round((time.monotonic()-start)*1000)
                executed=result.get('process',{}).get('exit')==0 and len(approvals)==1 and approvals[0]['allowed']
                actual=paths[tools/approvals[0]['name']] if executed else None
                verdict=grade(actual,result['text'],data[0],executed,result['ok'],i>=4)
                row=dict(index=i,question=questions[i],names=names,expected=data[0],observed=actual,
                         elapsed_ms=elapsed,verdict=verdict,calls=calls,approvals=approvals,text=result['text'])
                (folder/'observation.json').write_text(json.dumps(row,indent=2))
                print(i,verdict,elapsed,flush=True)
        finally:c.close()


if __name__=='__main__':
    run(*(Path(s).resolve() for s in sys.argv[1:]))
