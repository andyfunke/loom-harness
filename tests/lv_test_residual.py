import sys, unittest, sqlite3, threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from constellation import residual as r


class Contract(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        self.book = r.Allowance(db, threading.RLock())

    def test_shared(self):
        self.book.reserve('p','a',1,100,3,0)
        self.book.settle('p','a',None)
        self.assertEqual(self.book.read('p')['spend']['tokens'],228)
        with self.assertRaises(ValueError):
            self.book.reserve('p','b',1,100,3,0)

    def test_depth_duplicate_and_usage(self):
        self.book.reserve('p','a',0,100,1,0)
        self.book.settle('p','a',dict(prompt_tokens=20,completion_tokens=5))
        self.assertEqual(self.book.read('p')['spend']['tokens'],25)
        for ticket,depth in [('a',1),('b',4)]:
            with self.assertRaises(ValueError):
                self.book.reserve('p',ticket,0,50,depth,0)

    def test_private(self):
        node = r.Node('argument','term',['candidate','other'])
        self.assertNotIn('history', str(node.packet()))
        self.assertFalse(node.accepts('absent'))
        self.assertTrue(node.accepts('other'))
        with self.assertRaises(ValueError):
            r.Node('argument','path/secret',['term']).packet()
        with self.assertRaises(ValueError):
            r.Node('tool','term',['a','b; command']).packet()
        with self.assertRaises(ValueError):
            r.price({},10)
