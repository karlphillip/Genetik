import json
import math
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import audit as a
import witness_inputs as w


ROOT = None

class Checks(unittest.TestCase):
    def test_pinned_input(self):
        if ROOT is None:
            self.skipTest("run test_audit.py with the pinned input directory")
        actual = a.audit(ROOT)
        self.assertEqual(actual, json.loads(Path(__file__).with_name("partial.json").read_text()))
        self.assertEqual(actual["child_count"], 395)
        self.assertEqual(actual["archive"]["recorded_disproofs"], {"full": 40, "top32": 40})
        self.assertEqual(actual["fresh"]["pooled"]["full"]["all_three"], 53)
        self.assertEqual(actual["fresh"]["pooled"]["min_net"], 26)
        self.assertLess(float(actual["max_arm_including_both_screens_s"]), 6)

    def test_discordance(self):
        self.assertEqual(a.exact(0, 0), 1)
        self.assertEqual(a.exact(4, 0), .125)
        self.assertEqual(a.exact(1, 22), 48/2**23)

    def test_schedule(self):
        self.assertEqual(len(a.expected_jobs(a.FIRST)), 3)
        self.assertEqual(len(a.expected_jobs(a.PAUSED)), 2)
        self.assertEqual(len(a.expected_jobs(a.PAUSED + 1)), 0)

    def test_bad_rows(self):
        for x in ("-1", "nan", "-inf"):
            with self.assertRaises(ValueError):
                a.error(x)
        self.assertEqual(a.error("inf"), math.inf)
        with self.assertRaises(ValueError):
            a.key_rows([1, 1], int)

    def test_families(self):
        log = "0.5*log(x0 + 1.1) + 0.6*sqrt(x1 + 1.2) + 0.7"
        exp = "0.5*exp(0.6*x0*x1) + 0.7*sin(0.8*x2)"
        self.assertEqual(w.control(a.FIRST, log)[0], "0.5*log(x0 + 1.1) + 0.6*(x1 + 1.2) + 0.7")
        self.assertEqual(w.control(a.PAUSED, exp)[0], "0.5*(1 + 0.6*x0*x1) + 0.7*sin(0.8*x2)")
        with self.assertRaises(ValueError):
            w.control(a.FIRST, exp)

    def test_seed_binding(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "trace.txt"
            line = f"RUN\tlog_radical\tA\t6\t{a.FIRST}\ttarget\tother\n"
            p.write_text(line)
            self.assertEqual(w.run_target(p, a.FIRST), "target")
            with self.assertRaises(ValueError):
                w.run_target(p, a.FIRST+1)
            p.write_text(line*2)
            with self.assertRaises(ValueError):
                w.run_target(p, a.FIRST)

    def test_mock_layout(self):
        with TemporaryDirectory() as d:
            orig, new = Path(d)/"old", Path(d)/"new"
            for seed in a.SCHEDULE:
                path = (orig if seed <= a.PAUSED else new)/str(seed)
                path.mkdir(parents=True)
                law = ("0.5*log(x0 + 1.1) + 0.6*sqrt(x1 + 1.2) + 0.7" if a.SCHEDULE[seed] == "log_radical"
                       else "0.5*exp(0.6*x0*x1) + 0.7*sin(0.8*x2)")
                (path/"trace.txt").write_text(f"RUN\t{a.SCHEDULE[seed]}\tA\t6\t{seed}\t{law}\t-\n")
                if seed == a.FIRST:
                    continue
                for pool in a.POOLS:
                    for m in ("cpu-primary", "fixed" if pool == "full" else "fixed-primary"):
                        dest = (orig if seed in a.DONE else new)/str(seed)/f"refit-{pool}"/m
                        dest.mkdir(parents=True)
                        arms = ["A", "SdivScale"]
                        if m == "fixed":
                            arms.extend(["S1", "S2scale", "Sdiv", "LMdivScale", "SrandDivScale"])
                        (dest/"stdout.tsv").write_text("seed\tmode\tarm\texpression\n" + "".join(
                            f"{seed}\t{m.split('-')[0]}\t{x}\tx0\n" for x in arms))
            self.assertEqual(len(list(w.records(orig))), 67 + 65*13)
            records = list(w.records(orig, new))
            self.assertEqual(len({r["id"] for r in records}), 80 + 79*13)
            (new/str(a.FIRST)).mkdir()
            with self.assertRaises(ValueError):
                list(w.records(orig, new))


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        ROOT = Path(sys.argv.pop(1))
    unittest.main()
