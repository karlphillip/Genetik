"""Falsify the retry audit on modified disposable records only."""

import copy
import json
import os
import unittest
from pathlib import Path

from decision import inspect, tests


class Inference(unittest.TestCase):
    def test_exact(self):
        comparisons = tests({"J": (0, 0, 9), "R": (0, 6, 3)})
        self.assertEqual(comparisons["J"]["p"], 1.0)
        self.assertEqual(comparisons["R"]["holm"], 0.0625)
        self.assertEqual(tests({"J": (3, 3, 7), "R": (1, 8, 4)})["R"]["p"], 20 / 512)


@unittest.skipUnless("DEV_OUTPUT" in os.environ, "needs disposable panel")
class Audit(unittest.TestCase):
    def setUp(self):
        root = Path(os.environ["DEV_OUTPUT"])
        self.rows = list(map(json.loads, (root / "runs.jsonl").read_text().splitlines()))
        self.parsed = [inspect(r["runs"], int(r["seed"])) for r in self.rows]

    def case(self, predicate):
        return next(
            r for r, d in zip(self.rows, self.parsed, strict=True) if "N" in d and predicate(d["N"])
        )

    def test_changed_charge(self):
        r = self.case(lambda n: n["cap"])
        runs = copy.deepcopy(r["runs"])
        lines = runs["N"]["raw"].splitlines()
        f = lines[-1].split("\t")
        f[3] = str(int(f[3]) + 1)
        lines[-1] = "\t".join(f)
        runs["N"]["raw"] = "\n".join(lines) + "\n"
        with self.assertRaisesRegex(RuntimeError, "charge"):
            inspect(runs, int(r["seed"]))

    def test_displaced_admission(self):
        r = self.case(lambda n: n["ordinary"])
        runs = copy.deepcopy(r["runs"])
        lines = runs["N"]["raw"].splitlines()
        f = lines[-1].split("\t")
        f[4:6] = ["-1", "."]
        lines[-1] = "\t".join(f)
        runs["N"]["raw"] = "\n".join(lines) + "\n"
        with self.assertRaisesRegex(RuntimeError, "displaced"):
            inspect(runs, int(r["seed"]))

    def test_short_cap(self):
        r = self.case(lambda n: n["cap"] and n["headroom"] < 128)
        runs = copy.deepcopy(r["runs"])
        runs["N"] = runs["J"]
        with self.assertRaisesRegex(RuntimeError, "retry source|unexpected start"):
            inspect(runs, int(r["seed"]))

    def test_wrong_draw(self):
        r = self.case(lambda n: n["cap"] and n["candidates"] > 1)
        with self.assertRaisesRegex(RuntimeError, "retry source"):
            inspect(r["runs"], (int(r["seed"]) + 1) % 60)


if __name__ == "__main__":
    unittest.main()
