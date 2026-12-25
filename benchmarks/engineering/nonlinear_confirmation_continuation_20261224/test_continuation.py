import csv
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuation as c


class FrozenContinuation(unittest.TestCase):
    def test_exact_schedule_and_no_retry(self):
        self.assertEqual(c.launch_plan(c.FIRST), [])
        self.assertEqual(len(c.launch_plan(c.PAUSED)), 4)
        self.assertEqual(c.launch_plan(c.PAUSED)[0], f"refit-{c.PAUSED}-full-fixed")
        for seed in c.NEW_IDS:
            plan = c.launch_plan(seed)
            self.assertEqual(len(plan), 6)
            self.assertEqual(plan[:2], [f"trace-{seed}", f"pairs-{seed}"])
            pools = [x.split("-", 3)[2] for x in plan[2:]]
            self.assertEqual(pools, ["full", "full", "top32", "top32"] if seed % 2 else
                             ["top32", "top32", "full", "full"])

    def test_allowance_boundaries(self):
        self.assertAlmostEqual(c.arm_allowance(.5, 1.), 4.45)
        with self.assertRaises(ValueError):
            c.arm_allowance(5.8, .0)
        with self.assertRaises(ValueError):
            c.arm_allowance(5.851, .0)

    def test_paused_saved_evidence_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "work"
            sd = root / str(c.PAUSED)
            (sd / "pairs" / "full").mkdir(parents=True)
            (sd / "pairs" / "top32").mkdir(parents=True)
            trace = [f"RUN\texp_product3\tA\t6\t{c.PAUSED}\ttarget\tkey\n"]
            trace += [f"PROPOSAL\t{g}\t{j}\t0\tx0\n" for g in range(1, 21) for j in range(46)]
            (sd / "trace.txt").write_text("".join(trace))
            for pool in ("full", "top32"):
                slots = sd / "pairs" / pool / f"pair-slots-{c.PAUSED}.tsv"
                with slots.open("w") as f:
                    f.write("seed\tgeneration\trank\tleft\tright\tstatus\ttraining_mse\texpression\n")
                    for g in range(1, 21):
                        for rank in range(1, 9):
                            status, score, expr = ("qr_invalid", "inf", ".") if (g, rank) == (20, 8) else ("ok", "0", "x0")
                            f.write(f"{c.PAUSED}\t{g}\t{rank}\t0\t1\t{status}\t{score}\t{expr}\n")
                work = sd / "pairs" / pool / f"pair-work-{c.PAUSED}.tsv"
                with work.open("w") as f:
                    f.write("seed\tgeneration\tcpu_seconds\n")
                    for g in range(1, 21): f.write(f"{c.PAUSED}\t{g}\t0.01\n")
            acct = root.parent / "process-accounting.tsv"
            with acct.open("w") as f:
                f.write("name\tcpu_s\twall_s\texit\n")
                f.write(f"trace-{c.PAUSED}\t0.424812000\t0.5\t0\n")
                f.write(f"pairs-{c.PAUSED}\t1.193985000\t1.2\t0\n")
            trace_cpu, screens, trace_wall, pair_wall, pair_cpu = c.validate_paused(root)
            self.assertAlmostEqual(trace_cpu, .424812)
            self.assertEqual(screens, {"full": .2, "top32": .2})
            self.assertEqual((trace_wall, pair_wall), (.5, 1.2))
            self.assertEqual(pair_cpu, 1.193985)
            slots = sd / "pairs" / "full" / f"pair-slots-{c.PAUSED}.tsv"
            lines = slots.read_text().splitlines()
            slots.write_text("\n".join(lines[:-1]) + "\n")
            with self.assertRaises(ValueError): c.validate_paused(root)

    def test_tar_rejects_links_and_traversal(self):
        import tarfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); archive = root / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                import io
                info = tarfile.TarInfo("../escape")
                info.size = 1
                tf.addfile(info, io.BytesIO(b"x"))
            with self.assertRaises(ValueError): c.safe_extract(archive, root / "out")

    def test_tar_omits_links_without_following_them(self):
        import tarfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); archive = root / "linked.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                import io
                info = tarfile.TarInfo("data.txt"); info.size = 3
                tf.addfile(info, io.BytesIO(b"ok\n"))
                link = tarfile.TarInfo("data-link"); link.type = tarfile.SYMTYPE; link.linkname = "data.txt"
                tf.addfile(link)
            regular, links = c.safe_extract(archive, root / "out")
            self.assertEqual((regular, links), (1, 1))
            self.assertEqual((root / "out" / "data.txt").read_bytes(), b"ok\n")
            self.assertFalse((root / "out" / "data-link").exists())


if __name__ == "__main__":
    unittest.main()
