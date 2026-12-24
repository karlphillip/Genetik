import math
import unittest

from thresholds import LIMITS, count, joint_pass


class ThresholdTests(unittest.TestCase):
    def test_exact_equality_passes_both_splits(self):
        self.assertTrue(joint_pass(1e-8, 1e-8, 1e-8))

    def test_one_split_passing_is_not_joint_recovery(self):
        self.assertFalse(joint_pass(1e-8, math.nextafter(1e-8, math.inf), 1e-8))

    def test_malformed_and_nonfinite_do_not_pass(self):
        rows = [
            ["FINAL", "family", "1", "x", "expr", "nan", "0", "0"],
            ["FINAL", "family", "1", "x", "expr", "0", "bad", "0"],
            ["FINAL", "family", "1", "x", "expr", "-1", "0", "0"],
        ]
        values, seen = count(rows, ("x",))
        self.assertEqual(seen["x"], 3)
        self.assertEqual(values["x"], [0] * len(LIMITS))

    def test_missing_arm_record_is_detected_by_caller_count(self):
        rows = [["FINAL", "family", "1", "x", "expr", "0", "0", "0"]]
        _, seen = count(rows, ("x", "y"))
        self.assertEqual(seen, {"x": 1, "y": 0})


if __name__ == "__main__":
    unittest.main()
