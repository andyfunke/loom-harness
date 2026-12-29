import unittest
import json
import sys
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from constellation.application import Conversation
from constellation import loomgen


def exercise(local, reviewer, reader=None, route='adaptive', stale=False, kind='argument'):
    trace=[]
    c=Conversation.__new__(Conversation)
    c.occurrence='occurrence'
    c.persist=lambda:None
    c.event=lambda *a: None
    c.app=SimpleNamespace(effect_reader=reader)
    def host(op,**kw):
        if op=='pair':
            return dict(binding='new' if stale and trace else 'old',
                        routes={'loomgen.'+kind:route} if route else {'chat':'compare'})
        if op=='infer':
            trace.append(kw)
            value=[local,reviewer][kw.get('index',0)]
            if isinstance(value,Exception):
                raise value
            return dict(text=value,elapsed_ms=3)
        raise AssertionError(op)
    c.call=host
    try:
        answer=(loomgen.select(c,'goal',['alpha','beta']) if kind=='argument'
                else loomgen.propose(c,'private phrase alpha',['alpha','beta']))
    except (PermissionError, ValueError, TimeoutError) as e:
        answer=type(e).__name__
    return answer,trace


class Routing(unittest.TestCase):
    def test_rejoin_arguments(self):
        operands = ['--format', 'two words', 'private-value']
        local = json.dumps(dict(tool='unavailable', arguments=operands))
        answer, calls = exercise(local, 'alpha', kind='tool')
        self.assertEqual(answer, dict(tool='alpha', arguments=operands))
        self.assertEqual(len(calls), 2)
        self.assertNotIn('private-value', json.dumps(calls[1]['messages']))
        self.assertIsNone(exercise(local, 'NONE', kind='tool')[0])

    def test_nonrepairable_structure(self):
        for local in ['{"tool":"bad"}', '{"tool":"bad","arguments":"oops"}',
                      '{"tool":"bad","arguments":["secret"],"extra":true}',
                      '{"tool":"bad","arguments":["truncated"']:
            answer, calls = exercise(local, 'alpha', kind='tool')
            self.assertEqual(len(calls), 1)
            self.assertIn(answer, (None, 'ValueError'))

    def test_miss(self):
        answer,calls=exercise('unknown','alpha')
        self.assertEqual(answer,'alpha')
        self.assertEqual(len(calls),2)
        self.assertNotIn('unknown',json.dumps(calls[1]['messages']))

    def test_independent(self):
        def reader(req,value):
            return dict(req,actual=value=='alpha')
        answer,calls=exercise('beta','alpha',reader)
        self.assertEqual((answer,len(calls)),('alpha',2))
        self.assertEqual(exercise('beta','beta',reader)[0],'ValueError')

    def test_disclosure(self):
        answer,calls=exercise('?','alpha',kind='tool')
        self.assertEqual(answer,dict(tool='alpha',arguments=[]))
        self.assertNotIn('private phrase',json.dumps(calls[-1]['messages']))
        self.assertEqual(exercise('alpha','beta',stale=True)[0],'PermissionError')
        self.assertEqual(len(exercise('invalid','alpha',route=None)[1]),1)


class Transport(unittest.TestCase):
    def test_stalled(self):
        import time, threading
        from substrate import Host
        h=Host.__new__(Host)
        h.ctx=threading.local()
        h.ctx.stop=threading.Event()
        h.provider=lambda *a:time.sleep(.4)
        start=time.monotonic()
        with self.assertRaises(TimeoutError):
            h.timed_review(dict(deadline=start+.03),'x')
        self.assertLess(time.monotonic()-start,.35)
