#!/usr/bin/env python3
"""Regression: a second synthetic fixture is rejected before child startup."""
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuning_launcher


class TuningLauncherTests(unittest.TestCase):
    def test_different_same_row_count_fixture_is_rejected_before_spawn(self):
        original = tuning_launcher.APPROVED_FIXTURE.read_text(encoding="ascii")
        changed = original.replace("-1,0.054726368159203967", "-1,0.055726368159203967", 1)
        self.assertNotEqual(original, changed)
        with tempfile.TemporaryDirectory() as temp:
            other = Path(temp) / "second-synthetic.csv"
            other.write_text(changed, encoding="ascii")
            self.assertEqual(len(original.splitlines()), len(changed.splitlines()))
            child_runner = Mock(side_effect=AssertionError("binary must not start"))
            with self.assertRaises(tuning_launcher.FixtureRejected):
                tuning_launcher.run_fixture(other, 3800, runner=child_runner)
            child_runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
