import csv
import itertools
import unittest
from pathlib import Path

import run_five_arms as runner


class FrozenOrchestrationTests(unittest.TestCase):
    def test_orders_are_balanced_permutations(self):
        self.assertEqual(len(runner.SCREEN_ORDER), 6)
        self.assertEqual(len(set(runner.SCREEN_ORDER)), 6)
        self.assertTrue(all(set(x) == {"A", "P", "R"} for x in runner.SCREEN_ORDER))
        self.assertEqual(len(runner.FIT_ORDER), 6)
        self.assertEqual(len(set(runner.FIT_ORDER)), 6)
        self.assertTrue(all(set(x) == {"A", "D", "T"} for x in runner.FIT_ORDER))

    def test_schedule_has_frozen_pairing(self):
        path = Path(__file__).with_name("schedule.tsv")
        with path.open(newline="") as stream:
            data = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(len(data), 72)
        self.assertEqual(len({r["seed"] for r in data}), 72)
        self.assertEqual(sum(r["pair_family"] == "0" for r in data), 36)
        self.assertEqual(sum(r["pair_family"] == "1" for r in data), 36)
        self.assertEqual(sorted(map(int, (r["seed"] for r in data))),
                         list(range(31417001, 31417037)) + list(range(31418001, 31418037)))

    def test_fit_and_screen_mapping(self):
        self.assertEqual(runner.FIT_BIN, {"A": "gradient", "D": "guard", "T": "tree",
                                          "P": "guard", "R": "guard"})
        self.assertEqual(runner.SCREEN_BIN, {"A": "fresh_pair_screen", "P": "product", "R": "random"})


if __name__ == "__main__":
    unittest.main()
