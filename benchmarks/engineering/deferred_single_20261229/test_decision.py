"""Exercise displacement and rank checks without using the measured outcomes."""

import json
import unittest

from decision import events, paired
from qualify import kept
from run import HERE


class Check(unittest.TestCase):
    def test_discordant_only(self):
        rows = [
            {"case": i, "D": {"proof": int(i < 7)}, "J": {"proof": int(i == 6)}} for i in range(24)
        ]
        value = paired(rows, "J")
        self.assertEqual(value["wins"], list(range(6)))
        self.assertEqual(value["ties"], 18)
        self.assertEqual(value["p"], 1 / 32)

    def test_rank_stress(self):
        fake = [()] * 400
        from analyze import shape

        fake[91] = shape("cos(x0*x2)+1")
        ids = [45, 91, 0, 1, 2, 3, 4, 5]
        self.assertTrue(kept(ids, ".5*cos(.75*x0*x2)", fake))
        self.assertFalse(kept(ids, ".5*cos(.75*x0*x1)", fake))
        fake[45] = fake[91]
        self.assertFalse(kept(ids, ".5*cos(.75*x0*x2)", fake))
        with self.assertRaises(RuntimeError):
            kept([*ids[:-1], 4], "cos(x0)", fake)

    def test_rank_set(self):
        recs = json.loads((HERE / "selection.json").read_text())
        self.assertEqual(sum(r["keep"] for r in recs), 32)
        from qualify import START

        self.assertEqual([r["case"] for r in recs], list(range(START, START + len(recs))))

    def test_deferred_physical_slots(self):
        def raw(rows, winner=False):
            return {
                "raw": "pool\npool\n"
                + "\n".join("\t".join(r) for r in rows)
                + "\nfinal\t0\t0\t0\t"
                + ("1\tsaved" if winner else "-1\t.")
                + "\t0\t0\n"
            }

        t = [
            [
                "trial",
                str(i),
                "0",
                "0",
                "0",
                "128",
                "1",
                "1",
                "1",
                "1",
                "seed",
                "fit",
                "result",
                "128",
                "stop",
            ]
            for i in range(8)
        ]
        t[1][7] = "0"
        d = [t[0], *t[2:], t[2].copy()]
        d[-1][10] = "retry"
        runs = {"T": raw(t, True), "D": raw(d), "W": raw(d)}
        row = {"seed": "0", "runs": runs}
        expected = {
            "second_only",
            "second_admitted",
            "second_won",
            "swapped",
            "displaced_admitted_second",
        }
        self.assertTrue(expected.issubset(events(row)))
        runs["D"] = raw(t, True)
        with self.assertRaisesRegex(RuntimeError, "retained pairs"):
            events(row)
        runs["D"] = raw(d)
        row["seed"] = "1"
        with self.assertRaisesRegex(RuntimeError, "wrong retry"):
            events(row)
        t[7][7] = "0"
        runs["D"] = raw(d)
        runs["T"] = raw(t, True)
        with self.assertRaisesRegex(RuntimeError, "second solo retention"):
            events(row)


if __name__ == "__main__":
    unittest.main()
