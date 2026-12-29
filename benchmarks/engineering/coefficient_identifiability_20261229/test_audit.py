import copy
import math
import unittest
from collections import Counter

from algebra import identity
from dataset import HERE
from oracle import edits, layouts
from polish import evaluator, parse, render, same
from score import read_closed, verify_choices
from sensitivity import decode, ulp_distance


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = read_closed(HERE / "evidence")
        cls.scores = decode(HERE / "evidence", "scores")
        cls.evidence = decode(HERE / "evidence", "witnesses")

    def test_orders(self):
        for s, n in [
            ("0.75*x0*x1*x2", 15),
            ("0.4*x0*x1", 3),
            ("0.7*cos(0.6*x1*x2)*sin(0.8*x0)", 9),
            ("0.7*x0*x0", 2),
        ]:
            t, p = parse(s)
            self.assertEqual(len(layouts(t)), n)
            for form in layouts(t):
                self.assertTrue(identity(render(form, p), s))

    def test_sign(self):
        edits0 = list(edits((0.75, -0.75, 0.125)))
        self.assertEqual(len(edits0), 10)
        pair = next(q for m, g, d, q in edits0 if len(g) == 2 and d == 1)
        self.assertEqual(pair[0], math.nextafter(0.75, math.inf))
        self.assertEqual(pair[1], -pair[0])
        self.assertEqual(ulp_distance(pair[1], -0.75), 1)
        self.assertTrue(same(pair[2], 0.125))

    def test_training_tamper(self):
        src, pr, _ = next(x for x in self.inputs if x[1] and x[1].get("ind", {}).get("hits"))
        a = copy.deepcopy(pr)
        a["choices"]["U"][1] = "invalid"
        with self.assertRaises(ValueError):
            verify_choices(src["expression"], a)
        a = copy.deepcopy(pr)
        a["ind"]["hits"][0]["p"][0] = math.pi
        with self.assertRaises(ValueError):
            verify_choices(src["expression"], a)

    def test_distinct_numeric(self):
        s = "0.5*sin(0.75*x0)"
        t = "(" + s + ")+" + repr(2.0**-80)
        x, p = parse(s)
        y, q = parse(t)
        self.assertFalse(identity(s, t))
        self.assertTrue(same(evaluator(x)([1], p), evaluator(y)([1], q)))

    def test_coverage(self):
        self.assertEqual(len(self.scores), 256)
        self.assertEqual(len(self.inputs), 256)
        for (src, pr, choices), s in zip(self.inputs, self.scores, strict=True):
            self.assertEqual(src["case"], s["case"])
            self.assertEqual(set(choices), set(s["arms"]))
            for name, (expr, status) in choices.items():
                m = s["arms"][name]
                self.assertEqual((m["expression"], m["status"]), (expr, status))
                if status == "matched":
                    self.assertEqual(m["bits"][0], 128)
        self.assertEqual(Counter(bool(r["arms"]) for r in self.scores), {True: 195, False: 61})

    def test_interval(self):
        keys = set()
        for v in self.evidence:
            self.assertNotIn(v["id"], keys)
            keys.add(v["id"])
            self.assertEqual(v["status"], "disproved")
            a, b = map(int, v["target_bounds"])
            c, d = map(int, v["candidate_bounds"])
            self.assertTrue(a <= b and c <= d and (b < c or d < a))
        for row in self.scores:
            for a in row["arms"].values():
                if not a["proof"]:
                    self.assertIn(a["witness"], keys)


if __name__ == "__main__":
    unittest.main()
