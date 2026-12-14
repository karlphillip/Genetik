import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_performance_build", ROOT / "scripts" / "check_performance_build.py")
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


SOURCES = CHECKER.REQUIRED_SOURCES


def entry(source, flags):
    return {
        "directory": "/repo",
        "file": "/repo/" + source,
        "command": "/usr/bin/c++ " + flags + " -c /repo/" + source,
    }


class PerformanceBuildCheckTests(unittest.TestCase):
    def run_fixture(self, commands):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "compile_commands.json"
            path.write_text(json.dumps(commands), encoding="utf-8")
            return CHECKER.verify_compile_commands(path, Path("/repo"), SOURCES)

    def test_accepts_optimized_strict_fp_commands(self):
        commands = [entry(source, "-O3 -DNDEBUG -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertEqual(self.run_fixture(commands), [])

    def test_rejects_missing_optimization(self):
        commands = [entry(source, "-fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertTrue(any("effective optimization is none" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_later_unoptimized_override(self):
        commands = [entry(source, "-O3 -fno-fast-math -ffp-contract=off -O0")
                    for source in SOURCES]
        self.assertTrue(any("effective optimization is -O0" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_unsafe_math_even_with_release_level(self):
        commands = [entry(source, "-O3 -ffast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertTrue(any("unsafe floating-point option" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_later_contraction_override(self):
        commands = [entry(source, "-O2 -fno-fast-math -ffp-contract=off -ffp-contract=fast")
                    for source in SOURCES]
        self.assertTrue(any("must retain -ffp-contract=off" in error
                            for error in self.run_fixture(commands)))

    def test_requires_each_performance_sensitive_source(self):
        commands = [entry(source, "-O3 -fno-fast-math -ffp-contract=off")
                    for source in SOURCES[:-1]]
        self.assertTrue(any("benchmarks/symbolic_selection_comparison.cpp" in error
                            for error in self.run_fixture(commands)))

    def test_checks_every_first_party_performance_translation_unit(self):
        commands = [entry(source, "-O3 -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        commands.append(entry("apps/campaigns/local_search.cpp",
                              "-fno-fast-math -ffp-contract=off"))
        self.assertTrue(any("apps/campaigns/local_search.cpp" in error
                            for error in self.run_fixture(commands)))


if __name__ == "__main__":
    unittest.main()
