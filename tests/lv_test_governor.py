"""Boundary controls use randomized identities. No network recipients."""
import sys, os, tempfile, unittest, threading, uuid, sqlite3
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from constellation import governer, residual, loomgen, environment
from lv_review import exercise as transport
from lv_test_route import exercise


class Controls(unittest.TestCase):
    def audit(self, **facts):
        advice=dict(causal='PASS',verdict='PASS',trajectory='OBSERVE')
        return governer.route(facts,advice)[1]

    def test_g01_02(self):
        for route in ('adaptive',None):
            result,calls=exercise('alpha','beta',route=route)
            self.assertEqual((result,len(calls)),('alpha',1))

    def test_g03(self):
        self.assertEqual(loomgen.restore('work/one','wo?one'),'work/one')

    def test_g04_05(self):
        c=type('Control',(),{'occurrence':'case','model':lambda self,*a,**kw:'selected'})()
        self.assertEqual(loomgen.select(c,'meaning',['selected','other']),'selected')
        self.assertEqual(self.audit(rival=True),'distinguish')

    def test_g06_07(self):
        self.assertEqual(exercise('?', 'alpha')[0],'alpha')
        self.assertEqual(exercise('?', 'alpha',route=None)[0],'ValueError')

    def test_g08_15(self):
        db=sqlite3.connect(':memory:',check_same_thread=False)
        self.addCleanup(db.close)
        book=residual.Allowance(db,threading.RLock())
        successes=[]
        def attempt():
            try:book.reserve('shared',uuid.uuid4().hex,1,80,2,0)
            except ValueError:return
            successes.append(1)
        threads=[threading.Thread(target=attempt) for _ in range(8)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(successes,[1])
        self.assertEqual(book.read('shared')['spend']['calls'],1)

    def test_g09(self):
        with self.assertRaises(ValueError):
            residual.Node('tool','private/path',['a']).packet()

    def test_g10(self):
        self.assertEqual(self.audit(required=True),'observe')
        self.assertEqual(exercise('alpha','beta',lambda req,v:None)[0],'ValueError')

    def test_g11(self):
        self.assertEqual(exercise('alpha','beta',route='compare')[0],'ValueError')
        self.assertEqual(self.audit(regression=True),'hold')

    def test_g12_13_14(self):
        with patch.dict(os.environ,{'LOOM_ENDPOINT':''}):
            folder=Path(tempfile.gettempdir())/uuid.uuid4().hex
            key='k'+uuid.uuid4().hex
            node=residual.Node('argument','attribute',[key,'other'])
            for i,(reply,deny,revoke,expected) in enumerate([
                    ('?',False,False,None),(key,False,False,key),
                    (key,True,False,None),(key,False,True,None)]):
                row=transport(folder/str(i),node,reply,deny=deny,revoke=revoke)
                self.assertEqual(row['answer'],expected)
                self.assertEqual(len(row['sends']),1 if deny else 2)
                self.assertEqual(len(row['ledger']['ledger']),1 if deny else 2)

    def test_g16(self):
        error=environment.ProcessFailure(dict(cancelled=False,timed_out=True,
                                              exit=1,stderr='',stdout=''))
        self.assertTrue(error.uncertain)
        self.assertEqual(governer.route({},dict(causal='UNKNOWN',verdict='PASS'))[1],'hold')

    def test_g17_18(self):
        self.assertEqual(self.audit(saturated=True),'inspect')
        self.assertEqual(self.audit(changed=True),'hold')
        self.assertEqual(exercise('?', 'alpha',stale=True)[0],'PermissionError')

    def test_g19_20(self):
        def invalid(req,value):
            return dict(req,revision='stale',actual=True)
        self.assertEqual(exercise('alpha','beta',invalid)[0],'ValueError')
        self.assertEqual(self.audit(),'continue')
