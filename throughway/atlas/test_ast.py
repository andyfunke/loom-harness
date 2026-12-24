import hashlib,json,tempfile,unittest
from pathlib import Path
from collect import collect

class TestAst(unittest.TestCase):
    def test_ast(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            obj=root/'ast'/'objects'
            obj.mkdir(parents=True)
            text=json.dumps(dict(sg='node',step='run/check#1',op='megistus.test_gate',out=[],**{'from':[],'in':[]}))
            rev=hashlib.sha256(json.dumps({'text':text},separators=(',',':')).encode()).hexdigest()
            (obj/rev).write_text(text)
            (root/'CanaryBox.json').write_text(json.dumps(dict(identity={},ledger=[],ast={'run/check#1':'step@'+rev})))
            (root/'diagnostics.jsonl').write_text('{"code":"E001","step":"run/check#1","file":"a","line":5,"column":1}\n')
            data=collect(root)
            self.assertEqual([x['kind'] for x in data['records']],['ast.node','compiler.diagnostic'])
            (obj/rev).write_text('{}')
            self.assertIn('revision mismatch',collect(root)['issues'][0]['message'])
if __name__=='__main__': unittest.main()
