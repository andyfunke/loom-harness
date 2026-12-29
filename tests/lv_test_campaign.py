import unittest
from lv_campaign import visible, prepare, review, verify, digest


class Campaign(unittest.TestCase):
    def test_blind(self):
        case = dict(question='Which?', context='', name='x', proposal='?', args=['secret'])
        request = visible(case)
        self.assertNotIn('secret', str(request))
        self.assertNotIn('proposal', request)
        self.assertIsNone(prepare(request, '{'))
        self.assertIsNone(prepare(request, dict(tool='y', arguments=[])))
        self.assertEqual(prepare(request, dict(tool='x', arguments=[]))['arguments'], [])

    def test_missing(self):
        with self.assertRaises(KeyError):
            review({}, {'query':'changed'})
        request = dict(query='old')
        with self.assertRaises(ValueError):
            review({digest(request):dict(request={},answer='guess')}, request)

    def test_evidence(self):
        with self.assertRaises(ValueError):
            verify(dict(request={}, text='fabricated'), {})

    def test_adaptive_replay(self):
        import json
        import secrets
        from lv_campaign import branch, narrow
        tool = 't' + secrets.token_hex(5)
        req = dict(question='Read the instrument',context='',name=tool)
        initial = json.dumps(dict(tool='unavailable',arguments=['read']))
        packet = json.loads(narrow(req)[0].packet()[0]['content'])
        book = {digest(packet):dict(request=packet,answer=tool)}
        trace = []
        result = branch('a', req, initial, 'NONE', True, book, trace)
        self.assertEqual(result, dict(tool=tool,arguments=['read']))
        self.assertEqual(sum('host' in x for x in trace), 1)
        self.assertIsNone(branch('b', req, initial, 'NONE', False, {}, []))
        self.assertIsNone(branch('c', req, '{', 'NONE', True, book, []))
        self.assertEqual(branch('d', req, initial, tool, True, {}, []), result)
        with self.assertRaises(KeyError):
            branch('e', req, initial, 'NONE', True, {}, [])

    def test_grade(self):
        from lv_campaign import grade
        job = dict(case=dict(name='x',args=['read'],question='Read',output=0,field='amount'))
        right = dict(tool='x',arguments=['read'])
        wrong = dict(tool='x',arguments=['other'])
        self.assertEqual(grade(job, wrong, 5, 5), ('divergent',None))
        self.assertEqual(grade(job, right, 5, 6), ('corresponding',False))
        self.assertEqual(grade(job, right, 5, 5), ('corresponding',True))
