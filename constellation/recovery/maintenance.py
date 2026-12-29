"""Admit an immutable delivered Genesis application into an isolated Horus repair."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
import genesis as g
from genesis import audit, read, require, sha, write, inventory, ROOT, pkg, dispatch


def blob(parent, digest):
    require(re.fullmatch('[a-f0-9]{64}',digest),'invalid parent reference')
    path=parent/'refs'/digest
    require(path.resolve()==path,'indirect reference')
    raw=path.read_bytes()
    require(sha(raw)==digest,'changed parent reference')
    return raw


def exchanges(parent, proof):
    for step in proof['exchanges']:
        yield (step['operator'],json.loads(blob(parent,step['request'])),
               json.loads(blob(parent,step['reply']))['value'])


class Baseline:
    def __init__(self,parent):
        self.root=parent=parent.resolve()
        require(not (parent/'qualification.json').exists(),'qualification fixture is not a product')
        state=read(parent/'run.json')
        require(state['complete'] and not state['active'] and not state['deferred'],'unfinished parent')
        self.proof=audit(parent)
        self.data=parent.with_suffix('.md').read_bytes()
        self.man=read(parent/'manifest.json')
        identity=state['identity']
        require(sha(self.data)==identity['authority']==self.man['authority']
                and identity['execution']==self.man['execution']==parent.name,'wrong parent commission')
        self.inputs={}
        exams=[]
        delivered=[]
        for op,req,value in exchanges(parent,self.proof):
            if op=='examiner.independent':
                exams.append(value)
            if op=='horus.deliver':
                delivered.append(value)
            if op=='hecate.enumerate':
                self.inputs[op,req['scope']]=read(parent/'records'/(req['ticket']+'-tree'))
            if op in ('megistus.testgen','megistus.root_integration_testgen','megistus.lower_plan','megistus.lower_code'):
                self.inputs[op,req['scope']]=dict(files=value['files'])
        self.delivery=read(parent/'delivery.json')
        self.files=self.delivery['files']
        require(delivered==[self.delivery] and exams and exams[-1]['verdict']=='PASS'
                and exams[-1]['candidate']==self.files and not exams[-1]['unsatisfied']
                and any(b['run']==self.delivery['battery'] and b['verdict']=='PASS'
                        for b in state['false_battery'].values()),'missing qualified parent')
        self.tests={}
        for record in state['born'].values():
            frozen=json.loads(blob(parent,record['value']['sha256']))['files']
            for path,digest in frozen.items():
                self.tests['/'.join(Path(path).parts[-2:])]=digest
        self.binding=dict(parent=parent.name,authority=sha(self.data),journal=self.proof['last_line_sha256'],
                          delivery=self.files,tests=self.tests)
        self.check()

    def check(self):
        for name,expected in [('delivery',self.files),('tests',self.tests)]:
            folder=self.root/name
            require(expected and {Path(k).as_posix():v for k,v in inventory(folder).items()}==expected and all(
                (folder/path).resolve()==folder/path for path in expected),'changed parent '+name)


class Repair(g.Host):
    def __init__(self,work,spec,resume,base,request,qualification=False):
        self.base=base
        self.link=dict(base.binding,request=request,qualification=qualification)
        self.initial=base.files
        if resume:
            require(read(work/'maintenance.json')==self.link,'changed maintenance binding')
        super().__init__(work,spec,resume,base.man.get('allowance'))
        if not resume:
            write(work/'maintenance.json',self.link)
            if qualification:
                write(work/'qualification.json',dict(release=False))

    def ask(self,f,suffix=''):
        key=f['operator'],f['scope']
        if not suffix and key in self.base.inputs and not f.get('mend'):
            value=self.base.inputs[key]
            if key[0]!='hecate.enumerate':
                for name in value['files']:
                    parts=Path(name).parts
                    require(len(parts)==3 and parts[0] in ('tests','own') and '..' not in parts,'bad inherited file')
                    rel='/'.join(parts[1:])
                    if parts[0]=='tests':
                        raw=(self.base.root/'tests'/rel).read_bytes()
                        expected=self.base.tests[rel]
                    else:
                        expected=self.initial[rel]
                        raw=self.product(rel,expected)
                    dest=self.work/'staging'/name
                    require(dest.resolve()==dest and sha(raw)==expected,'changed inherited file')
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    if dest.exists():
                        require(dest.read_bytes()==raw,'changed staging')
                    else:
                        dest.write_bytes(raw)
            self.event('inherit',ticket=f['ticket'],parent=self.link['journal'],operation=key[0])
            return value
        if f.get('mend') and f['operator'].startswith('megistus.'):
            raise ValueError('maintenance cannot replace the frozen oracle')
        return self.live(dict(f,maintenance=self.link),suffix)

    def product(self,rel,digest):
        return (self.base.root/'delivery'/rel).read_bytes()

    def live(self,f,suffix):
        return super().ask(f,suffix)

    def measure(self,frame,reply):
        facts=super().measure(frame,reply)
        if frame['operator'] in ('horus.admit','examiner.independent','horus.flash','horus.deliver'):
            facts['witness']['maintenance']=self.link
        return facts

    def actor(self,actor):
        call=super().actor(actor)
        def operate(op,f):
            if f['phase']=='execute' and op in ('examiner.independent','horus.deliver'):
                current=self.files()
                require(current['tests']==self.base.tests,'changed frozen tests')
                if 'maintenance_initial' not in self.proofs:
                    require(op=='examiner.independent' and current['own']==self.initial,'baseline mismatch')
                    self.proofs['maintenance_initial']=self.link
                if op=='horus.deliver':
                    require(current['own']!=self.initial and self.proofs.get('rejection')
                            and any(t['stayed'] for group in self.run.state['healing']['attempts'].values()
                                    for t in group),'no verified change')
                    require(Baseline(self.base.root).binding==self.base.binding,'parent changed during repair')
            reply=call(op,f)
            if f['phase']=='execute' and op=='examiner.independent':
                if reply.get('unsatisfied'):
                    self.proofs['rejection']=f['ticket']
                    write(self.work/'proofs.json',self.proofs)
            return reply
        return operate


def run(cls=Repair,qualification=False):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('parent',type=Path)
    cli.add_argument('ticket')
    if not qualification:
        g.worker_options(cli)
        cli.add_argument('--request',required=True)
        cli.add_argument('--resume',action='store_true')
    cli.add_argument('--go',action='store_true')
    args=cli.parse_args()
    require(re.fullmatch('[A-Za-z][A-Za-z0-9]{1,48}',args.ticket),'invalid ticket')
    work=ROOT/'runs'/args.ticket
    require(work.resolve()==work and not work.is_relative_to(args.parent.resolve())
            and work.name.casefold()!=args.parent.name.casefold(),'unsafe child')
    base=Baseline(args.parent)
    request='Two successive examiner rejections, frozen film archive checks' if qualification else args.request.strip()
    require(request,'empty repair request')
    print('Parent',base.binding['journal'],'Request',request,flush=True)
    if not args.go:return
    require(sys.platform=='linux' and os.environ.get('FALSE_BATTERY_HOME'),'use prepared Linux or WSL')
    dispatch.verify(pkg)
    pat=pkg/'references/patrons'
    os.environ['SUPERGIT']=str(pat/'supergit/scripts/supergit/hashing.py')
    sys.path[:0]=[str(pat/'legis/scripts'),str(pat/'testgen'),str(pat/'archimedes')]
    import slices
    g.slices=slices
    spec=work.with_suffix('.md')
    resume=getattr(args,'resume',False)
    if resume:
        require(spec.read_bytes()==base.data,'different specification')
    else:
        require(not work.exists() and not spec.exists(),'use a fresh maintenance ticket')
        with spec.open('xb') as stream:stream.write(base.data)
    host=cls(work,spec,resume,base,request,qualification)
    capacity=1 if qualification else g.configure_workers(host,args)
    (host.run.resume if resume else host.run.run)(capacity)
    require(host.delivered and host.run.complete,'no qualified delivery')
    write(work/'delivery.json',host.delivered)
    proof=audit(work)
    write(work/'audit.json',proof)
    changed=sorted(k for k,v in base.files.items() if host.delivered['files'].get(k)!=v)
    host.event('QUALIFIED' if qualification else 'DELIVERED',changed=changed,parent=base.binding['journal'])
    if not qualification:
        import lightboard_store
        lightboard_store.settle(host.run,work)
    return host,proof


if __name__=='__main__':
    run()
