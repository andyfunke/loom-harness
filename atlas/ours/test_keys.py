import copy, json, unittest
from pathlib import Path
import keys

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / 'io-manifest.json').read_text(encoding='utf-8'))
OVERLAY = json.loads((HERE / 'overlay.json').read_text(encoding='utf-8')) if (HERE / 'overlay.json').exists() else {'engine_contracts': []}
COUNT = sum(len(MANIFEST[f]) for _, f in keys.KINDS) + len(OVERLAY.get('engine_contracts', []))


class Keys(unittest.TestCase):
    def test_every_item_has_one_unique_key(self):
        k = keys.build(MANIFEST, OVERLAY)
        self.assertEqual(len(k['rows']), COUNT)
        self.assertEqual(len({r['key'] for r in k['rows']}), COUNT)
        self.assertEqual(keys.check(MANIFEST, OVERLAY, k), [])

    def test_rebuild_is_identical(self):
        self.assertEqual(keys.build(MANIFEST, OVERLAY), keys.build(copy.deepcopy(MANIFEST), copy.deepcopy(OVERLAY)))

    def test_changing_one_port_changes_only_its_revision(self):
        a = keys.build(MANIFEST, OVERLAY)
        m = copy.deepcopy(MANIFEST)
        m['ports'][0]['name'] = m['ports'][0]['name'] + '_x'
        b = keys.build(m, OVERLAY)
        changed = [(x['id'], x['key'] == y['key']) for x, y in zip(a['rows'], b['rows']) if x['revision'] != y['revision']]
        self.assertEqual(changed, [(MANIFEST['ports'][0]['id'], True)])
        self.assertNotEqual(a['root']['revision'], b['root']['revision'])
        self.assertEqual(a['root']['key'], b['root']['key'])

    def test_lookup_returns_exactly_that_item(self):
        k = keys.build(MANIFEST, OVERLAY)
        row = next(r for r in k['rows'] if r['kind'] == 'route' and r['id'] == 'R012')
        self.assertEqual(keys.get(MANIFEST, OVERLAY, k, row['key']), next(r for r in MANIFEST['routes'] if r['id'] == 'R012'))

    def test_tampered_item_fails(self):
        k = keys.build(MANIFEST, OVERLAY)
        m = copy.deepcopy(MANIFEST)
        m['routes'][11]['guard'] = 'tampered'
        problems = keys.check(m, OVERLAY, k)
        self.assertEqual(problems, ['revision differs for route ' + MANIFEST['routes'][11]['id'], 'root differs'])
        row = next(r for r in k['rows'] if r['id'] == MANIFEST['routes'][11]['id'])
        with self.assertRaises(ValueError):
            keys.get(m, OVERLAY, k, row['key'])

    def test_a_removed_or_added_key_fails(self):
        k = keys.build(MANIFEST, OVERLAY)
        k2 = copy.deepcopy(k); k2['rows'].pop(0)
        self.assertTrue(any(p.startswith('missing key') for p in keys.check(MANIFEST, OVERLAY, k2)))
        k3 = copy.deepcopy(k); k3['rows'].append(dict(k3['rows'][0], key='atlas:ffffffffffffffffffff'))
        self.assertTrue(any(p.startswith('key with no item') for p in keys.check(MANIFEST, OVERLAY, k3)))


if __name__ == '__main__':
    unittest.main()
