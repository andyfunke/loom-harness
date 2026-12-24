import tempfile, unittest, json
from pathlib import Path
from collect import collect

class Coverage(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            result=collect(d)
            self.assertEqual(len(result['unseen_events']),19)
            self.assertTrue(all(x['state']=='missing' for x in result['sources'].values()))
            self.assertFalse(result['records'])
    def test_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'events.jsonl').write_text('{"event":"return"}\nbad\n{"kind":"extra"}\n')
            (root/'report-canary-matrix.json').write_text('{"rows":[{},{"disposition":"missing"}]}')
            (root/'CanaryBox.json').write_text('{"identity":{"run":"a"},"ledger":[],"extra":{"foo":7}}')
            result=collect(d)
            self.assertEqual(result['sources']['journal']['state'],'attention')
            self.assertIn('extra',[r['kind'] for r in result['records']])
            self.assertIn('host.extra',[r['kind'] for r in result['records']])
            self.assertEqual(result['sources']['matrix']['records'],1)
            self.assertIn('canary.actual',result['unmapped_nodes'])
            json.dumps(result,allow_nan=False)
if __name__=='__main__': unittest.main()
