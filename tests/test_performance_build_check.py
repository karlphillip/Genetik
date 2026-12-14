import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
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

    def test_accepts_target_prefixed_versioned_gnu_compilers_and_launcher(self):
        commands = [entry(source, "-O2 -fno-fast-math -ffp-contract=off",
                          "/usr/bin/ccache /usr/bin/x86_64-linux-gnu-g++-14")
                    for source in SOURCES]
        # AArch64 cross compilers are common on Jetson build hosts.
        commands[0] = entry(SOURCES[0], "-O3 -fno-fast-math -ffp-contract=off",
                            "/usr/bin/aarch64-linux-gnu-g++-13")
        self.assertEqual(self.run_fixture(commands), [])

    def test_rejects_unknown_compiler_launcher(self):
        commands = [entry(source, "-O2 -fno-fast-math -ffp-contract=off",
                          "/opt/custom-wrapper /usr/bin/g++") for source in SOURCES]
        self.assertTrue(any("unsupported compiler launcher" in error
                            for error in self.run_fixture(commands)))

    def test_bare_optimization_option_is_effective_o1(self):
        commands = [entry(source, "-O3 -O -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertTrue(any("effective optimization is -O1" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_unresolved_response_file(self):
        commands = [entry(source, "-O3 @later.rsp -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertTrue(any("unresolved compiler response file" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_ambiguous_optimization_option(self):
        commands = [entry(source, "-O3 -O4 -fno-fast-math -ffp-contract=off")
                    for source in SOURCES]
        self.assertTrue(any("unsupported or ambiguous optimization option" in error
                            for error in self.run_fixture(commands)))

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

    def test_rejects_clang_composite_fp_model_in_either_order(self):
        for flags in (
            "-O2 -ffp-model=fast -fno-fast-math -ffp-contract=off",
            "-O2 -fno-fast-math -ffp-contract=off -ffp-model=fast",
        ):
            with self.subTest(flags=flags):
                commands = [entry(source, flags) for source in SOURCES]
                self.assertTrue(any("unsupported floating-point model option" in error
                                    for error in self.run_fixture(commands)))

    def test_rejects_clang_cl_fast_fp_model(self):
        commands = [entry(source, "/O2 /fp:strict -ffp-model=fast", "clang-cl.exe")
                    for source in SOURCES]
        self.assertTrue(any("unsupported floating-point model option" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_clang_frontend_and_backend_passthroughs(self):
        for passthrough in ("-Xclang -menable-unsafe-fp-math",
                            "-mllvm -enable-unsafe-fp-math",
                            "-fpass-plugin=relax-fp.so"):
            with self.subTest(passthrough=passthrough):
                commands = [entry(source, f"-O2 -fno-fast-math -ffp-contract=off {passthrough}",
                                  "/usr/bin/clang++") for source in SOURCES]
                self.assertTrue(any("Clang" in error and
                                    ("unsupported Clang pass-through option" in error or
                                     "unsafe Clang floating-point option" in error)
                                    for error in self.run_fixture(commands)))

    def test_rejects_clang_internal_unsafe_fp_options(self):
        for unsafe in ("-menable-unsafe-fp-math", "-menable-no-infs", "-menable-no-nans",
                       "-mno-infs", "-mno-nans", "-mno-signed-zeros", "-mreassociate", "-mrecip"):
            with self.subTest(unsafe=unsafe):
                commands = [entry(source, f"-O2 -fno-fast-math -ffp-contract=off {unsafe}",
                                  "/usr/bin/clang++") for source in SOURCES]
                self.assertTrue(any("unsafe Clang floating-point option" in error
                                    for error in self.run_fixture(commands)))

    def test_rejects_parameterized_clang_reciprocal_modes(self):
        commands = [entry(source, "-O2 -fno-fast-math -ffp-contract=off -mrecip=all",
                          "/usr/bin/c++") for source in SOURCES]
        self.assertTrue(any("unsafe Clang floating-point option" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_clang_unsafe_options_through_ambiguous_cxx_alias(self):
        for unsafe in ("-menable-unsafe-fp-math", "-Xclang -menable-unsafe-fp-math",
                       "-mllvm -enable-unsafe-fp-math"):
            with self.subTest(unsafe=unsafe):
                commands = [entry(source, f"-O2 -fno-fast-math -ffp-contract=off {unsafe}",
                                  "/usr/bin/c++") for source in SOURCES]
                self.assertTrue(self.run_fixture(commands))

    def test_rejects_gnu_plugin_and_specs_injection(self):
        for injection in ("-fplugin=relax-fp.so", "-specs=relax-fp.specs",
                          "-wrapper tool arg", "-Bcustom-toolchain/"):
            with self.subTest(injection=injection):
                commands = [entry(source, f"-O2 -fno-fast-math -ffp-contract=off {injection}")
                            for source in SOURCES]
                self.assertTrue(any("unsupported compiler injection option" in error
                                    for error in self.run_fixture(commands)))

    def test_rejects_additional_relaxed_gnu_fp_controls(self):
        for unsafe in ("-fno-honor-nans", "-fno-honor-infinities", "-fno-signaling-nans",
                       "-fapprox-func",
                       "-fno-rounding-math", "-fno-math-errno", "-fexcess-precision=fast",
                       "-fdenormal-fp-math=positive-zero"):
            with self.subTest(unsafe=unsafe):
                commands = [entry(source, f"-O2 -fno-fast-math -ffp-contract=off {unsafe}")
                            for source in SOURCES]
                self.assertTrue(any("unsafe floating-point option" in error or
                                    "unsupported denormal floating-point option" in error
                                    for error in self.run_fixture(commands)))

    def test_rejects_msvc_optimization_disabled_by_later_override(self):
        commands = [entry(source, "/O2 /fp:strict /Od", "cl.exe") for source in SOURCES]
        self.assertTrue(any("effective optimization is /OD" in error
                            for error in self.run_fixture(commands)))

    def test_accepts_msvc_strict_optimized_commands(self):
        commands = [entry(source, "/O2 /fp:strict", "cl.exe") for source in SOURCES]
        self.assertEqual(self.run_fixture(commands), [])

    def test_rejects_msvc_later_precise_fp_override(self):
        commands = [entry(source, "/O2 /fp:strict /fp:precise", "cl.exe") for source in SOURCES]
        self.assertTrue(any("effective floating-point mode is /FP:PRECISE" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_msvc_hyphen_od_override(self):
        commands = [entry(source, "/O2 /fp:strict -Od", "cl.exe") for source in SOURCES]
        self.assertTrue(any("effective optimization is -OD" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_msvc_hyphen_fast_fp_override(self):
        commands = [entry(source, "/O2 /fp:strict -fp:fast", "cl.exe") for source in SOURCES]
        self.assertTrue(any("effective floating-point mode is -FP:FAST" in error
                            for error in self.run_fixture(commands)))

    def test_rejects_msvc_fast_transcendentals(self):
        for flag in ("/Qfast_transcendentals", "-Qfast_transcendentals"):
            with self.subTest(flag=flag):
                commands = [entry(source, f"/O2 /fp:strict {flag}", "cl.exe") for source in SOURCES]
                self.assertTrue(any("unsupported relaxed transcendental option" in error
                                    for error in self.run_fixture(commands)))

    def test_rejects_clang_cl_gnu_optimization_and_fp_overrides(self):
        for flags in ("/O2 /fp:strict -Ofast",
                      "/O2 /fp:strict -ffast-math",
                      "/O2 /fp:strict -ffp-contract=fast",
                      "/O2 /fp:strict -O3 /Od"):
            with self.subTest(flags=flags):
                commands = [entry(source, flags, "clang-cl.exe") for source in SOURCES]
                self.assertTrue(self.run_fixture(commands))

    def test_rejects_gnu_fp_flags_for_msvc(self):
        for flag in ("-ffast-math", "-fno-fast-math", "/fp"):
            with self.subTest(flag=flag):
                commands = [entry(source, f"/O2 /fp:strict {flag}", "cl.exe") for source in SOURCES]
                self.assertTrue(self.run_fixture(commands))

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("c++"),
                         "real GNU CMake compile database requires CMake and a C++ compiler")
    def test_real_cmake_compile_databases_for_default_and_release(self):
        try:
            temporary_context = tempfile.TemporaryDirectory(prefix="genetik-performance-db-")
        except OSError as error:
            self.skipTest(f"real compile-database test needs a writable temporary directory: {error}")
        with temporary_context as temporary:
            root = ROOT
            for build_type, expected in (("", False), ("Release", True)):
                build = Path(temporary) / (build_type or "default")
                command = ["cmake", "-S", str(root), "-B", str(build),
                           "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
                           "-DGENETIK_BUILD_TESTS=OFF", "-DGENETIK_BUILD_EXAMPLES=ON",
                           "-DGENETIK_INSTALL=OFF",
                           f"-DCMAKE_BUILD_TYPE={build_type}"]
                # This fixture tests the build-type policy itself. Keep the
                # user's compiler selection and other environment intact, but
                # prevent inherited CXXFLAGS from changing the generated
                # commands (CMake imports CXXFLAGS during first configure).
                environment = os.environ.copy()
                environment["CXXFLAGS"] = ""
                subprocess.run(command, check=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, timeout=30,
                               env=environment)
                database = build / "compile_commands.json"
                before = json.loads(database.read_text(encoding="utf-8"))
                if build_type:
                    subprocess.run(command + ["-DGENETIK_VERIFY_PERFORMANCE_BUILD=ON"],
                                   check=True, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, timeout=30,
                                   env=environment)
                    after = json.loads(database.read_text(encoding="utf-8"))
                    self.assertEqual(before, after,
                                     "enabling the verification target must not alter compile commands")
                errors = CHECKER.verify_compile_commands(database, root, SOURCES)
                self.assertEqual(not errors, expected, msg=f"{build_type or 'default'}: {errors}")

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
