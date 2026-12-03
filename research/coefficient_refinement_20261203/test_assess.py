#!/usr/bin/env python3
"""Direct semantic regressions for the evidence assessor (no checksum layer)."""
import copy
import json
import unittest

import assess


class AssessorRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = [json.loads(line) for line in (assess.HERE / "results.jsonl").read_text().splitlines()]

    def test_all_six_frozen_rows_are_valid(self):
        self.assertEqual(len(assess.validate_records(self.records)), 6)

    def test_changed_integer_exponent_is_rejected(self):
        row = copy.deepcopy(next(r for r in self.records if r.get("kind") == "fit"))
        row["equation"] = row["equation"].replace("powi(x0,2)", "powi(x0,3)")
        with self.assertRaisesRegex(ValueError, "exponent must be integer literal 2"):
            assess.validate_equation(row)

    def test_interior_divisor_zero_between_training_points_is_rejected(self):
        row = copy.deepcopy(next(r for r in self.records if r.get("kind") == "fit"))
        row["equation"] = row["equation"].replace(
            "(1.0 + (0.10000000000000001 * x0))",
            "((-0.033333333333333333 + (1.0 * x0)))",
        )
        # Remove one pair of parentheses so the changed denominator retains
        # the frozen topology exactly.
        row["equation"] = row["equation"].replace("/ ((-0.033333333333333333 + (1.0 * x0)))", "/ (-0.033333333333333333 + (1.0 * x0))")
        row["coefficients"][3:] = [-1 / 30, 1.0]
        with self.assertRaisesRegex(ValueError, "original divisor has a zero"):
            assess.validate_equation(row)

    def test_missing_fit_row_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exactly the six expected combinations"):
            assess.validate_records(self.records[:-3])

    def test_duplicated_fit_row_is_rejected(self):
        rows = copy.deepcopy(self.records)
        rows.append(copy.deepcopy(next(r for r in rows if r.get("kind") == "fit")))
        with self.assertRaisesRegex(ValueError, "exactly the six expected combinations"):
            assess.validate_records(rows)


if __name__ == "__main__":
    unittest.main()
