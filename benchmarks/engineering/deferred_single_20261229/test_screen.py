import copy
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from analyze import (
    adjust,
    analyze,
    arms_match,
    audit_run,
    canonical,
    decode,
    exact_p,
    identity,
    shape,
    source_slot,
    witness,
)
from bindings import bind_start
from fixtures import law, rows, schedule
from run import call


class Proof(unittest.TestCase):
    def test_literal(self):
        tiny_change = math.nextafter(0.625, 1.0)
        self.assertFalse(identity("0.625*x0", f"{tiny_change}*x0"))
        self.assertNotEqual(canonical("0.1+0.2"), canonical("0.3"))
        self.assertTrue(identity(".25*(x2+x0)+x1", ".25*x2+x1+.25*x0"))

    def test_argument(self):
        self.assertTrue(identity("sin(.5*(x1+x0*x2))", "-sin(-.5*x2*x0-.5*x1)"))
        self.assertTrue(identity("cos(x0*x1+x2)", "cos(-x2-x1*x0)"))
        self.assertFalse(identity("exp(x0)", "exp(-x0)"))
        self.assertFalse(identity("sin(x0+x1)", "sin(x0)+sin(x1)"))
        self.assertTrue(identity("sin(x0)*cos(x1)", "cos(x1)*sin(x0)"))
        self.assertFalse(identity("log(x0)", "log(x0)"))
        self.assertFalse(identity("0*log(x0)", "0"))
        self.assertEqual(shape("sin(.3*x0)+1"), shape("sin(.5*x0)"))
        self.assertFalse(identity("sin(.3*x0)+1", "sin(.5*x0)"))

    def test_counterexample(self):
        for wrong in ("x0*x1", "sin(1.0000000000000002*x0*x1)"):
            row = {
                "id": "control",
                "target": "sin(x0*x1)",
                "expression": wrong,
                "box": [[-0.9, 0.9]] * 3,
            }
            self.assertEqual(witness.check(row)["status"], "disproved")

    def test_statistics(self):
        self.assertEqual(exact_p(0, 0), 1.0)
        self.assertEqual(exact_p(8, 0), 1 / 128)
        self.assertEqual(exact_p(1, 8), 20 / 512)
        tests = {"x": {"p": 0.04}, "y": {"p": 0.001}, "z": {"p": 0.03}}
        adjust(tests)
        self.assertEqual([tests[k]["holm"] for k in "xyz"], [0.06, 0.003, 0.06])

    def test_zero_seed_still_requires_correct_basis(self):
        expr = "(0.75 * sin(0.625*x0) + 0.0 * exp(-0.625*x1)) + 0.5"
        correct = "exp(-0.625*x1)"
        self.assertEqual(shape(expr), shape("sin(0.625*x0)"))
        bind_start(expr, "sin(0.625*x0)", correct, False)
        for wrong in ("exp(-0.625*x2)", "cos(-0.625*x1)", "exp(0.625*x1)", None):
            with self.assertRaises(RuntimeError):
                bind_start(expr, "sin(0.625*x0)", wrong, False)
        with self.assertRaises(RuntimeError):
            bind_start(expr, "sin(0.625*x0)", correct, True)
        with self.assertRaises(RuntimeError):
            bind_start(expr.replace("0.0 *", "2.0 *"), "sin(0.625*x0)", correct, False)

    def test_capped_route(self):
        def row(n, r):
            return [None] * 5 + [str(n), None, str(r)]

        prefix = [row(128, 2.0e-8), row(128, 3.0e-8)] + [row(127, 0.5) for i in range(5)]
        self.assertEqual(source_slot(prefix, "C", 0), 7)
        prefix[2], prefix[4], prefix[5] = row(128, 0.3), row(128, 0.1), row(128, 0.1)
        self.assertEqual([source_slot(prefix, k, 5) for k in "TCRF"], [7, 4, 5, 2])
        for i in range(7):
            change = prefix.copy()
            change[i] = row(128, 1.0e-12)
            self.assertEqual([source_slot(change, k, 5) for k in "TCRF"], [7] * 4)

    def test_panel(self):
        from collections import Counter

        from fixtures import CONTROL, SIZES

        self.assertEqual(len(CONTROL), 13)
        if not Path(__file__).with_name("selection.json").exists():
            return
        self.assertEqual(len({n for n, _, _ in schedule()}), len(schedule()))
        self.assertEqual(
            Counter(
                name for n, name, _ in schedule() if str(n) not in CONTROL and name != "challenge"
            ),
            SIZES,
        )
        self.assertFalse(set(schedule()) & set(schedule(True)))

    def test_schedule(self):
        case = 44
        target = law(case, "cos_contrast", True)
        training = rows(case, target, "train")
        self.assertEqual(len(training.splitlines()), 128)
        outside = rows(case, target, "outside")
        self.assertTrue(
            all(max(map(abs, map(float, line.split()[:3]))) > 0.9 for line in outside.splitlines())
        )


@unittest.skipUnless("DEV_OUTPUT" in os.environ, "use development rehearsal records")
class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["DEV_OUTPUT"])
        self.binary = self.root.parent / "screen"
        self.record = next(
            json.loads(s)
            for s in (self.root / "runs.jsonl").read_text().splitlines()
            if '"T":' in s
        )

    def test_binding(self):
        with tempfile.TemporaryDirectory() as t:
            summary = analyze(self.root, Path(t) / "output")
            self.assertEqual(summary["n"], len(schedule(True)))

    def test_tamper(self):
        lib = decode((self.root / "library.tsv").read_text())
        r = self.record
        trial = copy.deepcopy(r["runs"]["T"])
        last = trial["raw"].splitlines()[-1].split("\t")
        last[4] = "99"
        trial["raw"] = "\n".join(trial["raw"].splitlines()[:-1] + ["\t".join(last)]) + "\n"
        with self.assertRaisesRegex(RuntimeError, "winner"):
            audit_run(trial, shape(r["target"]), lib, "T", r["target"])

    def test_surgery(self):
        for arm, idx in (("T", 4), ("J", 7), ("F", 8), ("D", 9), ("W", 4)):
            runs = copy.deepcopy(self.record["runs"])
            lines = runs[arm]["raw"].splitlines()
            fields = lines[idx].split("\t")
            fields[10] = "0.7*x0"
            lines[idx] = "\t".join(fields)
            runs[arm]["raw"] = "\n".join(lines) + "\n"
            with self.assertRaises(RuntimeError):
                arms_match(runs, int(self.record["seed"]))

    def test_reject_wrong_final_slot(self):
        observed = False
        for line in (self.root / "runs.jsonl").read_text().splitlines():
            row = json.loads(line)
            runs = row["runs"]
            if "F" not in runs:
                continue
            c = runs["F"]["raw"].splitlines()
            t = runs["T"]["raw"].splitlines()
            if c[9].split("\t")[1] == t[9].split("\t")[1]:
                continue
            c[9] = t[9]
            runs["F"]["raw"] = "\n".join(c) + "\n"
            with self.assertRaisesRegex(RuntimeError, "wrong final choice"):
                arms_match(runs, int(row["seed"]))
            observed = True
            break
        self.assertTrue(observed)

    def test_guard_prefix(self):
        runs = copy.deepcopy(self.record["runs"])
        lines = runs["J"]["raw"].splitlines()
        lines[9] = lines[8]
        runs["J"]["raw"] = "\n".join(lines) + "\n"
        with self.assertRaisesRegex(RuntimeError, "guard deviated"):
            arms_match(runs, int(self.record["seed"]))

    def test_budget_override(self):
        for line in (self.root / "runs.jsonl").read_text().splitlines():
            record = json.loads(line)
            if "J" not in record["runs"]:
                continue
            r = record["runs"]["J"]
            lines = r["raw"].splitlines()
            if len(lines) != 12:
                continue
            row = lines[10].split("\t")
            row[13] = str(int(row[13]) + 1)
            lines[10] = "\t".join(row)
            r["raw"] = "\n".join(lines) + "\n"
            with self.assertRaisesRegex(RuntimeError, "retry limit"):
                arms_match(record["runs"], int(record["seed"]))
            return
        self.fail("no retry")

    def test_replay(self):
        r = self.record
        for a in "TFJDW":
            raw = call(self.binary, [a, r["seed"]], rows(r["case"], r["target"], "train"))["raw"]
            clean = lambda s: s.rsplit("\t", 2)[0]
            self.assertEqual(clean(raw), clean(r["runs"][a]["raw"]))

    def test_reject_extra_columns(self):
        r = self.record
        with self.assertRaisesRegex(RuntimeError, "extra data"):
            call(self.binary, ["T", "0"], rows(r["case"], r["target"], "train") + b"3\n")


if __name__ == "__main__":
    unittest.main()
