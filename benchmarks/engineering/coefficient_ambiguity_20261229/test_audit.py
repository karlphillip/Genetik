import copy
import math
import unittest
from collections import Counter

from compare import decode
from dataset import HERE
from guard_audit import adjacent
from score import read_closed, summarize_panel, verify_choices


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = read_closed(HERE / "evidence")
        cls.scores = decode(HERE / "evidence", "scores")
        cls.evidence = decode(HERE / "evidence", "witnesses")

    def test_training_tamper(self):
        src, pr, _ = next(x for x in self.inputs if x[1] and x[1].get("guard"))
        for field in ("choices", "guarded"):
            a = copy.deepcopy(pr)
            a[field][next(iter(a[field]))][1] = "invalid"
            with self.assertRaises(ValueError):
                verify_choices(src["expression"], a)
        a = copy.deepcopy(pr)
        a["guard"] = None
        with self.assertRaises((ValueError, TypeError)):
            verify_choices(src["expression"], a)

    def test_neighbors(self):
        for x in [-1.0, 1.0, 0.1, -0.999, 0.5, -0.5]:
            self.assertEqual(
                adjacent(x), (x, math.nextafter(x, -math.inf), math.nextafter(x, math.inf))
            )

    def test_coverage(self):
        self.assertEqual(len(self.scores), 513)
        for (src, pr, choices), s in zip(self.inputs, self.scores, strict=True):
            self.assertEqual(src["case"], s["case"])
            self.assertEqual(set(choices), set(s["arms"]))
            for name, (expr, status) in choices.items():
                m = s["arms"][name]
                self.assertEqual((m["expression"], m["status"]), (expr, status))
                if status == "matched":
                    self.assertEqual(m["bits"][0], 128)
                if status == "veto":
                    self.assertEqual(m["expression"], src["expression"])
                    self.assertTrue(pr["guard"]["collisions"])
                    if name == "G":
                        self.assertEqual(s["arms"]["H"]["status"], "veto")
        self.assertEqual(Counter(bool(r["arms"]) for r in self.scores), {True: 363, False: 150})

    def test_interval(self):
        keys = set()
        for v in self.evidence:
            self.assertNotIn(v["id"], keys)
            keys.add(v["id"])
            if v["status"] == "disproved":
                a, b = map(int, v["target_bounds"])
                c, d = map(int, v["candidate_bounds"])
                self.assertTrue(a <= b and c <= d and (b < c or d < a))
            else:
                self.assertEqual(v["status"], "unresolved")
        for row in self.scores:
            for a in row["arms"].values():
                if not a["proof"]:
                    self.assertIn(a["witness"], keys)

    def test_loss_gate(self):
        data = copy.deepcopy(self.scores)
        row = next(x for x in data if x["arms"] and x["arms"]["O"]["proof"])
        row["arms"]["G"]["proof"] = False
        decision = summarize_panel(data)["criteria"]["G"]
        self.assertFalse(decision["outcome_criteria"])
        self.assertIn(row["case"], decision["proof_losses"])


if __name__ == "__main__":
    unittest.main()
