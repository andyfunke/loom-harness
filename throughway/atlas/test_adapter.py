import json
import unittest
from adapter import ROOT, CHECK, MANIFEST, STATIONS, ROUTES, snapshot, check
from audit_net import audit

EXAMPLES = (ROOT/'adapter.example.jsonl').read_text().splitlines()


class Contract(unittest.TestCase):
    def test_every_route(self):
        CHECK.check_schema(CHECK.schema)
        report = audit(json.loads((ROOT/'rail.json').read_bytes()))
        self.assertTrue(report['ok'])
        self.assertEqual(len(ROUTES),104)
        self.assertEqual(len(MANIFEST['ports']),185)
        adapted = {f"R{e['route']:03}" for e in report['adapted_routes']}
        self.assertEqual(adapted,{e['id'] for e in ROUTES.values() if e['adapter']!='identity'})
        self.assertEqual(len(MANIFEST['dynamic']),6)
        self.assertIsNone(MANIFEST['dynamic'][2]['source_type'])
        for key, route in ROUTES.items():
            event = json.loads(EXAMPLES[-1])
            n = STATIONS[route['from']]
            event.update(route=key,source_port=route['source'],target_port=route['target'],
                         guard=route['guard'],adapter=route['adapter'])
            event['record'].update(node_id=n['id'],recipient=route['to'],actor=n['actor'],
                                   procedure=n['procedure'],module=n['entry'])
            self.assertEqual(check(event),route)

    def test_examples(self):
        out = snapshot(EXAMPLES*2)
        self.assertEqual(out['issues'],[])
        self.assertEqual([row['record'] for row in out['records']],list(map(json.loads,EXAMPLES)))

    def test_rejections(self):
        base = json.loads(EXAMPLES[-1])
        cases = [dict(base,**{k:v}) for k,v in
                 [('source_port','S01.O01'),('target_port','bad'),('adapter','identity'),
                  ('guard','wrong'),('revision','other'),('route','DY03'),('route','D01'),
                  ('source_revision','orphan'),('evidence_revision','orphan')]]
        cases.append({k:v for k,v in base.items() if k!='caller'})
        for patch in [dict(status='excluded'),dict(recipient='other'),dict(attempt=0),
                      dict(actor='other'),dict(status='qualified',evidence_refs=[])]:
            cases.append(dict(base,record={**base['record'],**patch}))
        out = snapshot(map(json.dumps,cases))
        self.assertEqual(len(out['issues']),len(cases))
        self.assertFalse(out['records'])
        out = snapshot([EXAMPLES[-1],json.dumps(dict(base,caller='different'))])
        self.assertEqual((len(out['records']),len(out['issues'])),(1,1))


if __name__ == '__main__':
    unittest.main()
