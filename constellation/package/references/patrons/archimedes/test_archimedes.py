import unittest
from itertools import product
from pathlib import Path
from archimedes import BlindPair, decoder, fit, interactions, reduce_cases, minimum_suite


class Assay(unittest.TestCase):
    def test_custody(self):
        paths = ["AAA", "ABA"]
        with self.assertRaises(BlindPair) as failure:
            decoder(paths, len, lambda p: p == "AAA")
        self.assertEqual((failure.exception.left, failure.exception.right), tuple(paths))
        self.assertEqual(decoder(paths, str, lambda p: p == "AAA"), {"AAA": True, "ABA": False})

    def test_groups(self):
        rows = {x: dict(zip("ABC", x)) for x in product(range(2), repeat=3)}
        for groups, expected in [(["AB", "AC", "BC"], 4), (["ABC"], 8)]:
            duties = interactions(rows, groups)
            required = set().union(*duties.values())
            self.assertEqual(len(minimum_suite(required, duties)), expected)
        with self.assertRaises(ValueError):
            minimum_suite(required, {k: v for k, v in duties.items() if not all(k)})

    def test_certificate(self):
        worlds = list(product(range(8), range(3)))
        duties = {x: {x[0]} for x in worlds}
        models = {m: lambda x, m=m: ((m >> x[0]) & 1) == (x[0] == 7) for m in range(256)}
        reps = reduce_cases(worlds, lambda x: x[0], duties, models)
        self.assertEqual(len(set(reps.values())), 8)
        models["leak"] = lambda x: x != (7, 2)
        with self.assertRaises(BlindPair):
            reduce_cases(worlds, lambda x: x[0], duties, models)

    def test_fit(self):
        rules = {'n // 30': lambda n: n // 30, '(n + 29) // 30': lambda n: (n + 29) // 30,
                 '-(-n // 30)': lambda n: -(-n // 30), 'n // 30 + 1': lambda n: n // 30 + 1}
        does = lambda name: tuple(rules[name](n) for n in range(100))
        known = lambda *cases: lambda name: all(rules[name](n) == want for n, want in cases)
        up = ('(n + 29) // 30', '-(-n // 30)')
        self.assertEqual(fit(rules, known((31, 2)), does), ('several', (up, ('n // 30 + 1',))))
        self.assertEqual(fit(rules, known((31, 2), (30, 1)), does), ('one', (up,)))
        self.assertEqual(fit(rules, known((31, 3)), does), ('none', ()))
        self.assertEqual(fit((), known(), does), ('none', ()))
        with self.assertRaises(ValueError):
            fit(['a', 'a'], bool, str)

    def test_fit_keeps_types_apart(self):
        always = lambda name: True
        for a, b in [(1, True), (1, 1.0), (0, False), (0.0, -0.0), ((0, (1,)), (0, (True,))), (frozenset({1}), frozenset({True})),
                     (('answers', 1), ('answers', True))]:
            self.assertEqual(fit('ab', always, {'a': a, 'b': b}.get), ('several', (('a',), ('b',))), (a, b))
            self.assertEqual(fit('ab', always, {'a': a, 'b': a}.get), ('one', (('a', 'b'),)), a)

    def test_proof_matches_document(self):
        root = Path(__file__).parent
        proof = (root / "superlative_testgen.md").read_text(encoding="utf8")
        self.assertEqual(proof.split("```python\n")[1].split("```")[0],
                         (root / "crown.py").read_text(encoding="utf8"))
