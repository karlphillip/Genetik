"""Frozen program packages require an explicit durable data root."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import prepare_admission


class PersistentProgramPathTests(unittest.TestCase):
    def test_program_package_is_placed_under_explicit_data_root(self):
        root = Path("/durable/Genetik-data/research-runs").resolve()
        self.assertEqual(prepare_admission.persistent_program_dir(str(root)),
                         root / prepare_admission.PROGRAM_ID / "frozen-program")

    def test_missing_or_relative_data_root_is_rejected(self):
        for value in (None, "", "relative/research-runs", "/tmp/research-runs"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                prepare_admission.persistent_program_dir(value)


if __name__ == "__main__":
    unittest.main()
