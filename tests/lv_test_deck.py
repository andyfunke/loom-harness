import json
import unittest
import lv_deck as deck


class Campaign(unittest.TestCase):
    def test_coverage(self):
        jobs = deck.plan('x')
        self.assertEqual(len(jobs), 864)
        self.assertEqual(len({j['id'] for j in jobs}), 864)
        self.assertEqual(sum(len(j['arms']) for j in jobs), 6048)
        self.assertEqual(sum(j['kind']=='pair' for j in jobs), 360)
        self.assertEqual(sum(j['kind']=='cascade' for j in jobs), 60)
        for job in jobs:
            self.assertEqual(deck.digest(job['case']), job['pin'])
            self.assertNotIn('oracle', job['case'])

    def test_join(self):
        jobs = deck.plan('test')
        deck.check(jobs)
        jobs[-1]['case']['question'] += '!'
        with self.assertRaises(ValueError):
            deck.check(jobs)

    def test_blind(self):
        self.assertNotEqual(deck.plan('a')[0]['case']['name'], deck.plan('b')[0]['case']['name'])
        for domain in deck.domains:
            data, expected = deck.state('a', domain)
            self.assertTrue(deck.accept(expected, expected))
            self.assertFalse(deck.accept(expected, None))
            self.assertFalse(deck.accept(0, False))
            self.assertFalse(deck.accept(expected, 'wrong'))
            self.assertNotIn('expected', data)

    def test_reversed(self):
        jobs = deck.plan('x')
        for job in jobs:
            if job['parent']:
                parent = next(j for j in jobs if j['id'] == job['parent'])
                self.assertEqual(job['reverse'], parent['pin'])
