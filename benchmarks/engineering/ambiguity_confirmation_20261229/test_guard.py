import json
import math
import unittest
from unittest.mock import patch

import dataset
from guard import choices, inspect
from polish import parse


class Contracts(unittest.TestCase):
    def test_prior_collisions(self):
        old = json.loads((dataset.HERE / "regressions.json").read_text())
        self.assertEqual(len(old), 3)
        seen = []
        for r in old:
            with patch.object(dataset, "bits", return_value=bytes.fromhex(r["train"])):
                points = dataset.rows(0, r["case"], "train", r["sha"])
            z = inspect(r["U"], points)
            d = choices(r["source"], (r["U"], "matched"), z)
            single = [h for h in z["collisions"] if h["single"]]
            if r["case"] == 137900144:
                self.assertEqual(d["G"], (r["U"], "matched"))
            else:
                self.assertEqual(len(single), 1)
                j = single[0]["indices"][0]
                v = parse(r["U"])[1][j]
                self.assertEqual(parse(single[0]["expression"])[1][j], math.nextafter(v, math.inf))
                self.assertEqual(d["G"], (r["source"], "veto"))
                self.assertEqual(d["H"], d["G"])
                seen.append(r["case"])
        self.assertEqual(sorted(seen), [137900139, 137900158])

    def test_two_literals(self):
        # Each adjacent change is visible by itself. Equal changes cancel.
        p = [(0.0, 0.0, 0.0, 0.0)] * 128
        z = inspect("0.5 - 0.5", p)
        self.assertEqual(z["single_trials"], 4)
        self.assertEqual(z["trials"], 8)
        self.assertEqual(len(z["collisions"]), 2)
        d = choices("old", ("0.5 - 0.5", "matched"), z)
        self.assertEqual(d["G"][1], "matched")
        self.assertEqual(d["H"][1], "veto")

    def test_inactive(self):
        for status in ("ambiguous", "miss", "keep"):
            d = choices("old", ("old", status), None)
            self.assertEqual(d["G"], ("old", status))
            self.assertEqual(d["H"], d["G"])

    def test_wrong_sign(self):
        with self.assertRaises(ValueError):
            inspect("0.5 * x0", [(0.0, 0.0, 0.0, -0.0)] * 128)

    def test_upper_bound(self):
        z = inspect("2.0 * x0", [(1.0, 0.0, 0.0, 2.0)] * 128)
        self.assertEqual(z["trials"], 1)
        self.assertEqual(z["collisions"], [])

    def test_shift_order(self):
        z = inspect("0.5 * x0 * x1", [(1.0, 1.0, 0.0, 0.5)] * 128)
        self.assertEqual(z["trials"], 6)
        self.assertEqual(z["single_trials"], 2)
        self.assertEqual(z["collisions"], [])


if __name__ == "__main__":
    unittest.main()
