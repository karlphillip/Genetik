import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_performance_build", ROOT / "scripts" / "check_performance_build.py")
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


SOURCES = CHECKER.REQUIRED_SOURCES


class CompileDatabase:
    def __init__(self, commands):
        self.content = json.dumps(commands)

    def read_text(self, encoding="utf-8"):
        return self.content


def entry(source, flags, compiler="/usr/bin/c++"):
    return {
        "directory": "/repo",
        "file": "/repo/" + source,
        "command": compiler + " " + flags + " -c /repo/" + source,
    }


class PerformanceBuildCheckTests(unittest.TestCase):
    def run_fixture(self, commands):
        return CHECKER.verify_compile_commands(CompileDatabase(commands), Path("/repo"), SOURCES)

    def test_accepts_optimized_strict_fp_commands(self):
        commands = [entry(source, "-O3 -DNDEBUG -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertEqual(self.run_fixture(commands), [])

    def test_accepts_versioned_gnu_compiler(self):
        commands = [entry(source, "-O2 -fno-fast-math -ffp-contract=off", "/usr/bin/g++-13")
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

    def test_rejects_msvc_optimization_disabled_by_later_override(self):
        commands = [entry(source, "/O2 /fp:strict /Od", "cl.exe") for source in SOURCES]
        self.assertTrue(any("effective optimization is /OD" in error
                            for error in self.run_fixture(commands)))

    def test_accepts_msvc_strict_optimized_commands(self):
        commands = [entry(source, "/O2 /fp:strict", "cl.exe") for source in SOURCES]
        self.assertEqual(self.run_fixture(commands), [])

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
