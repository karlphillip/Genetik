"""Synthetic runtime binding regression tests."""
import tempfile
import unittest
from pathlib import Path

from runtime_contract import configured_path, framework_seed


class RuntimeContractTests(unittest.TestCase):
    def test_virtualenv_interpreter_symlink_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "system-python"
            target.write_text("executable placeholder")
            venv = root / "venv" / "bin"
            venv.mkdir(parents=True)
            interpreter = venv / "python"
            interpreter.symlink_to(target)
            self.assertEqual(configured_path(str(interpreter), "python"), interpreter)
            self.assertEqual(configured_path(str(interpreter), "python").resolve(), target)

    def test_runtime_paths_reject_ambiguous_or_missing_values(self):
        with self.assertRaises(ValueError):
            configured_path("relative/python", "python")
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                configured_path(str(Path(temp) / "missing"), "python")

    def test_protocol_seeds_map_deterministically_to_numpy_range(self):
        seed = 202612190101
        self.assertEqual(framework_seed(seed), seed % 2**32)
        self.assertEqual(framework_seed(seed), framework_seed(seed))
        self.assertLess(framework_seed(seed), 2**32)
        for invalid in (-1, True, 2.5):
            with self.assertRaises(ValueError):
                framework_seed(invalid)


if __name__ == "__main__":
    unittest.main()
