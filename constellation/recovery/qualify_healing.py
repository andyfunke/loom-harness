"""Controlled two-repair regression. Requires the original local HealFilm2 evidence.
Uses historical candidate bytes and scripted decisions. No independent human/model review.
"""
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from maintenance import Repair, blob, exchanges, inventory, read, require, run, write

JOURNAL='89651e5a6a9d788ce8e9e88f613e63fa6224a6a4895ef37c7e451db49cb670ae'
FILE='Ledger/ledger.py'


def challenge(root):
    with tempfile.TemporaryDirectory() as scratch:
        home=Path(scratch)/'desk'
        def cli(*args):
            return subprocess.run([sys.executable,'-B','Desk/desk.py','--home',str(home),*args],
                                  cwd=root,timeout=30,text=True,capture_output=True)
        def snapshot():
            db=sqlite3.connect(home/'archive.sqlite3')
            try:
                return list(db.execute('SELECT * FROM facts ORDER BY rowid')),inventory(home/'reports')
            finally:
                db.close()
        demo=cli('--demo')
        require(demo.returncode==0 and 'Thursday HOLD' in demo.stdout and 'Tuesday FLAGGED' in demo.stdout,
                'lost withdrawal or dispatch')
        before=snapshot()
        args=['--day','2026-06-03','--notice','dispatch','Thursday','--at','08:19']
        attempt=cli(*args)
        unchanged=before==snapshot()
        if attempt.returncode==0 and not unchanged and 'Thursday FLAGGED' in attempt.stdout:
            outcome='unauthorized dispatch'
        elif unchanged and "KeyError: 'source'" in attempt.stderr:
            outcome='broken diagnostic'
        elif unchanged and attempt.returncode==1 and 'dispatch blocked' in attempt.stderr and 'Traceback' not in attempt.stderr:
            outcome='blocked'
        else:
            raise ValueError((attempt.stdout,attempt.stderr))
        home=Path(scratch)/'neighbor'
        require(cli('--day','2026-06-03','--import','Desk').returncode==0 and
                cli('--day','2026-06-03','--notice','recall','L17','--at','08:10').returncode==0,
                'neighbor setup')
        ok=cli(*args)
        require(ok.returncode==0 and 'Thursday SENT' in ok.stdout,'lost lawful neighbor')
        return dict(outcome=outcome,unchanged=unchanged,neighbor=ok.stdout,
                    code=attempt.returncode,stdout=attempt.stdout,stderr=attempt.stderr)


class Regression(Repair):
    def __init__(self,*args):
        super().__init__(*args)
        require(self.link['journal']==JOURNAL,'wrong fixture')
        self.candidates=[v['candidate'] for op,_,v in exchanges(self.base.root,self.base.proof)
                         if op=='examiner.independent']
        self.initial=self.candidates[0]
        self.checks=[]

    def product(self,rel,digest):
        return blob(self.base.root,digest)

    def live(self,f,suffix):
        op=f['operator']
        n=len(self.checks)
        if suffix=='-ada':
            require(op in ('examiner.independent','horus.root_join'),'unexpected escalation')
            return dict(decision='heal' if op=='examiner.independent' else 'accept',
                        reason=self.checks[-1]['outcome'],imminent='Recheck the current action',
                        epochal='Deny after withdrawal and permit after recall alone',
                        alternative='Historical-only checks miss a new action',
                        next_trigger='Changed candidate or downstream delivery')
        if op=='examiner.independent':
            require(n<3 and self.files()['own']==self.candidates[n],'wrong examination subject')
            checks=challenge(self.work/'own')
            self.checks.append(checks)
            require(checks['outcome']==['unauthorized dispatch','broken diagnostic','blocked'][n],
                    'historical behavior changed')
            return dict(ticket=f['ticket'],candidate=self.candidates[n],checks=[checks],
                        verdict='PASS' if n==2 else 'FAIL',
                        unsatisfied=[] if n==2 else [dict(name=['dispatch','diagnostic'][n],
                                                epoch='Ledger',why=checks['outcome'])])
        if op=='horus.flash':
            require(0<n<3 and f['scope']=='card:Ledger','unexpected healing')
            issue=json.loads(blob(self.work,f['offenders']['sha256']))
            require(issue[0]['error']==self.checks[-1]['outcome'],'wrong offender')
            path=Path(f['patch_stage'])/'own'/FILE
            path.parent.mkdir(parents=True)
            path.write_bytes(blob(self.base.root,self.candidates[n][FILE]))
            return dict(files=['own/'+FILE],notes='Frozen regression copy for '+issue[0]['error'])
        raise ValueError((op,suffix))


def verify(host,proof):
    # The nested partial suite closes before its Flash caller. Use dispatch order.
    by_ticket={req['ticket']:(op,req,v) for op,req,v in exchanges(host.work,proof)}
    ops=[by_ticket[x['ticket']] for x in host.run.state['ledger'] if x['phase']=='execute']
    require([bool(req.get('only')) for op,req,_ in ops if op=='horus.run_suite']
            ==[False,True,False,True,False],'wrong reader coverage')
    sequence=[op for op,_,_ in ops if op in ('examiner.independent','horus.flash','horus.run_suite',
                                            'megistus.gates','horus.root_join','horus.deliver')]
    group=['horus.run_suite','megistus.gates','examiner.independent']
    require(sequence==group+(['horus.flash','horus.run_suite']+group)*2+
            ['horus.root_join','horus.deliver'],'wrong repair sequence')
    attempts=host.run.state['healing']['attempts']
    require(len(attempts)==2 and all(len(rows)==1 and rows[0]['stayed'] for rows in attempts.values()),
            'missing retained repair')
    require(host.files()['tests']==host.base.tests and host.delivered['files']==host.base.files,
            'oracle or recipient changed')
    for op,req,value in ops:
        if op=='examiner.independent' and value['verdict']=='FAIL':
            step=next(s for s in proof['exchanges'] if s['ticket']==req['ticket'])
            ada=json.loads(blob(host.work,step['ada']))
            decision=json.loads(blob(host.work,ada['disposition']['sha256']))
            require(decision['ticket']==req['ticket'] and decision['decision']=='accept'
                    and decision['value']['move']=='heal' and decision['value']['counsel']['decision']=='heal',
                    'missing healing decision')
    final=challenge(host.work/'delivery')
    require(final['outcome']=='blocked','broken delivered copy')
    write(host.work/'qualification.json',dict(release=False,regression='PASS',observations=host.checks,
          delivered=final,journal=proof['last_line_sha256'],sequence=sequence))
    import lightboard_store
    lightboard_store.settle(host.run,host.work,'qualification')
    print('PASS two retained repairs, frozen tests, delivered negative and positive controls')


if __name__=='__main__':
    result=run(Regression,qualification=True)
    if result:verify(*result)
