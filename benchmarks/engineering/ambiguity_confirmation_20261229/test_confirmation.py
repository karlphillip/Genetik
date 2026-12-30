"""Additional audit regressions on the closed confirmation. No fit calls."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from compare import decode
from dataset import DATA, HERE, inputs
from decision import exact, holm, summarize_panel
from generate import schedule
from polish import parse
from portability import load
from route import library, verify_route
from score import read_closed, stats, verify_choices

REF = HERE / "evidence"


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scores = decode(REF, "scores")
        cls.raw = load(REF)
        cls.meta = json.loads((REF / "meta.json").read_text())

    def test_schedule(self):
        plan = schedule(False)
        self.assertEqual([x["case"] for x in inputs()], [t[0] for t in plan])
        self.assertEqual([(x["case"], x["name"], x["kind"]) for x in self.scores], plan)
        self.assertEqual(len({t[0] for t in plan}), 256)
        self.assertFalse({t[0] for t in plan}.intersection(t[0] for t in schedule(True)))
        prior = json.loads((HERE / "prior.json").read_text())
        self.assertEqual(len(prior), 1681)
        self.assertFalse(set(prior.values()).intersection(t["sha"] for t in inputs()))

    def test_adjacent_controls(self):
        keys = json.loads((DATA / "keys.json").read_text())
        n = 0
        for row in keys:
            if row["kind"] != "adjacent":
                self.assertIsNone(row["grid_control"])
                continue
            n += 1
            lhs, a = parse(row["target"])
            rhs, b = parse(row["grid_control"])
            self.assertEqual(lhs, rhs)
            delta = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
            self.assertEqual(len(delta), 1)
            x, y = delta[0]
            self.assertEqual(x, math.nextafter(y, math.inf if row["case"] % 2 else -math.inf))
        self.assertEqual(n, 64)

    def test_exact_paired(self):
        self.assertEqual(exact(0, 0), 1)
        self.assertEqual(exact(6, 0), 0.03125)
        self.assertEqual(exact(1, 7), 18 / 256)
        self.assertEqual(exact(1, 7), exact(7, 1))
        self.assertEqual(holm([0.03, 0.02]), [0.04, 0.04])
        self.assertEqual(holm([0.75, 0.8]), [1, 1])

    def test_enrollment_and_decision(self):
        expected = json.loads((REF / "summary.json").read_text())
        computed = summarize_panel(self.scores, stats)
        self.assertEqual(computed, {k: expected[k] for k in computed})
        with self.assertRaisesRegex(ValueError, "strata"):
            summarize_panel(self.scores[:-1], stats)

    def test_one_unverified_change_blocks(self):
        records = copy.deepcopy(self.scores)
        row = next(
            x
            for x in records
            if x["kind"] == "adjacent" and x["arms"] and x["arms"]["G"]["status"] == "matched"
        )
        row["arms"]["G"]["proof"] = False
        decision = summarize_panel(records, stats)["criteria"]["G"]
        self.assertEqual(decision["unverified"], [row["case"]])
        self.assertFalse(decision["outcome_criteria"])

    def test_proof_and_strict_losses_block(self):
        for metric in ("proof", "strict"):
            records = copy.deepcopy(self.scores)
            row = next(x for x in records if x["arms"] and x["arms"]["O"][metric])
            row["arms"]["G"][metric] = False
            result = summarize_panel(records, stats)["criteria"]["G"]
            self.assertEqual(result["lost"][metric], [row["case"]])
            self.assertFalse(result["outcome_criteria"])

    def test_edited_veto(self):
        row = next(
            x
            for x in self.raw
            if x.get("proposal", {}).get("guarded", {}).get("G", [0, 0])[1] == "veto"
        )
        p = copy.deepcopy(row["proposal"])
        p["guarded"]["G"] = p["choices"]["U"]
        with self.assertRaisesRegex(ValueError, "veto"):
            verify_choices(row["expression"], p)

    def test_overbudget(self):
        record = copy.deepcopy(self.raw[0])
        record["runs"]["B"]["cpu"] = 3.1
        with self.assertRaisesRegex(ValueError, "native cost"):
            verify_route(record, library(REF, self.meta))

    def test_no_incomplete_or_corrupt_log(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "meta.json").write_text(json.dumps({**self.meta, "complete": False}))
            with self.assertRaisesRegex(ValueError, "incomplete"):
                read_closed(folder)
            (folder / "meta.json").write_text(json.dumps(self.meta))
            (folder / "library.tsv").write_bytes((REF / "library.tsv").read_bytes())
            (folder / "proposals.jsonl").write_text("{}\n")
            with self.assertRaisesRegex(ValueError, "training log"):
                read_closed(folder)


if __name__ == "__main__":
    unittest.main()
