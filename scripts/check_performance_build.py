#!/usr/bin/env python3
"""Check effective compile commands for first-party symbolic performance builds."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from pathlib import Path


REQUIRED_SOURCES = (
    "apps/regression_search.cpp",
    "examples/quickstarts/symbolic.cpp",
    "benchmarks/symbolic_selection_comparison.cpp",
)
PERFORMANCE_SOURCE_DIRS = ("apps", "benchmarks", "examples")

UNSAFE_GNU_FLAGS = {
    "-ffast-math",
    "-Ofast",
    "-fassociative-math",
    "-funsafe-math-optimizations",
    "-ffinite-math-only",
    "-fno-signed-zeros",
    "-fno-trapping-math",
    "-freciprocal-math",
    "-fno-honor-nans",
    "-fno-honor-infinities",
    "-fno-signaling-nans",
    "-fapprox-func",
    "-fno-rounding-math",
    "-fno-math-errno",
    "-fexcess-precision=fast",
}

UNSAFE_CLANG_FLAGS = {
    "-menable-unsafe-fp-math", "-menable-no-infs", "-menable-no-nans",
    "-mno-infs", "-mno-nans", "-mno-signed-zeros", "-mno-trapping-math",
    "-mno-rounding-math", "-mreassociate", "-mrecip",
}


def command_tokens(entry: dict) -> list[str]:
    if isinstance(entry.get("arguments"), list):
        return [str(token) for token in entry["arguments"]]
    command = entry.get("command")
    if not isinstance(command, str):
        raise ValueError("compile command has neither an arguments array nor command string")
    return shlex.split(command, posix=os.name != "nt")


def source_relative(entry: dict, source_root: Path) -> str:
    filename = Path(entry["file"])
    if not filename.is_absolute():
        filename = Path(entry.get("directory", source_root)) / filename
    try:
        return filename.resolve().relative_to(source_root.resolve()).as_posix()
    except ValueError:
        return filename.as_posix()


def inspect_command(tokens: list[str], source: str) -> str | None:
    if not tokens:
        return f"{source}: empty compiler command"

    # CMake may put launchers (ccache/sccache) before the compiler. Accept
    # conventional GNU target triples as well as native/versioned names.
    compiler_pattern = re.compile(
        r"^(?:(?:[a-z0-9_]+-)+)?(?:c\+\+|g\+\+|clang\+\+)(?:-\d+(?:\.\d+)*)?(?:\.exe)?$",
        re.IGNORECASE,
    )
    compiler_index = next((index for index, token in enumerate(tokens)
                           if Path(token).name.lower() in {"cl", "cl.exe", "clang-cl", "clang-cl.exe"}
                           or compiler_pattern.fullmatch(Path(token).name)), None)
    if compiler_index is None:
        return f"{source}: unable to identify compiler in command {tokens[0]!r}"
    compiler = Path(tokens[compiler_index]).name.lower()
    known_launchers = {"ccache", "sccache", "distcc", "icecc"}
    unknown_launchers = [Path(token).name.lower() for token in tokens[:compiler_index]
                         if Path(token).name.lower() not in known_launchers]
    if unknown_launchers:
        return (f"{source}: unsupported compiler launcher {unknown_launchers[0]!r}; "
                "verify flags after replacing it with a recognized launcher")
    flags = tokens[compiler_index + 1:]
    response_files = [token for token in flags if token.startswith("@")]
    if response_files:
        return (f"{source}: unresolved compiler response file {response_files[0]!r}; "
                "expand compiler response files before verification")
    fp_models = [token for token in flags if token.startswith("-ffp-model=")]
    if fp_models:
        return (f"{source}: unsupported floating-point model option {fp_models[0]!r}; "
                "use explicit strict floating-point options")
    unsafe = next((token for token in flags if token in UNSAFE_GNU_FLAGS), None)
    if unsafe:
        return f"{source}: unsafe floating-point option {unsafe} is present"
    unsafe_clang_fp = next((token for token in flags
                            if token in UNSAFE_CLANG_FLAGS or token.startswith("-mrecip=")), None)
    if unsafe_clang_fp:
        return f"{source}: unsafe Clang floating-point option {unsafe_clang_fp!r} is present"
    clang_passthrough = ("-Xclang", "-mllvm", "-load", "-plugin", "-fpass-plugin")
    unsupported_clang = next((token for token in flags
                              if token in clang_passthrough
                              or token.startswith(("-Xclang=", "-mllvm=", "-fpass-plugin=",
                                                  "-load=", "-plugin="))
                              or token.lower().startswith("/clang:")), None)
    if unsupported_clang:
        return (f"{source}: unsupported Clang pass-through option {unsupported_clang!r}; "
                "verify frontend/backend flags separately")
    contracts = [token for token in flags if token.startswith("-ffp-contract=")]
    if contracts and contracts[-1] != "-ffp-contract=off":
        return f"{source}: effective command must retain -ffp-contract=off"
    fast_math = [token for token in flags if token in {"-ffast-math", "-fno-fast-math"}]
    if fast_math and fast_math[-1] != "-fno-fast-math":
        return f"{source}: effective command must retain -fno-fast-math"
    clang_family = compiler in {"clang-cl", "clang-cl.exe"} or compiler.startswith("clang++")
    if not clang_family:
        unsupported = next((token for token in flags
                            if token in {"-fplugin", "-specs", "-wrapper"}
                            or token.startswith(("-fplugin=", "-fplugin-arg-", "-specs=", "-B"))), None)
        if unsupported is not None:
            return (f"{source}: unsupported compiler injection option {unsupported!r}; "
                    "verify the injected compiler configuration separately")
    if compiler in {"cl", "cl.exe", "clang-cl", "clang-cl.exe"}:
        upper = [token.upper() for token in flags]
        relaxed_transcendental = next(
            (token for token in flags
             if token.upper() in {"/QFAST_TRANSCENDENTALS", "-QFAST_TRANSCENDENTALS"}),
            None,
        )
        if relaxed_transcendental:
            return f"{source}: unsupported relaxed transcendental option {relaxed_transcendental}"
        optimization_flags: list[str] = []
        for token in upper:
            if re.fullmatch(r"[-/]O(?:D|[0-3X]|G|S|Z|FAST)", token):
                optimization_flags.append(token)
            elif token.startswith("-O"):
                return f"{source}: unsupported or ambiguous optimization option {token!r}"
        optimized = {"/O2", "-O2", "/OX", "-OX"}
        if compiler.startswith("clang-cl"):
            optimized.add("-O3")
        if not optimization_flags or optimization_flags[-1] not in optimized:
            effective = optimization_flags[-1] if optimization_flags else "none"
            return f"{source}: effective optimization is {effective}; expected /O2 or /Ox"
        if compiler in {"cl", "cl.exe"}:
            unsupported_fp = next((token for token in flags
                                   if token.upper().startswith(("/FP", "-FP"))
                                   and not re.fullmatch(r"[-/]FP:(?:STRICT|PRECISE|FAST)", token.upper())), None)
            if unsupported_fp:
                return f"{source}: unsupported MSVC floating-point option {unsupported_fp!r}"
            unsupported_gnu_fp = next((token for token in flags
                                       if token.lower().startswith("-f")
                                       and not token.lower().startswith("-fp:")), None)
            if unsupported_gnu_fp:
                return (f"{source}: unsupported GNU floating-point option for MSVC: "
                        f"{unsupported_gnu_fp}")
        fp_flags = [token for token in upper if re.fullmatch(r"[-/]FP:(?:STRICT|PRECISE|FAST)", token)]
        if not fp_flags or fp_flags[-1] not in {"/FP:STRICT", "-FP:STRICT"}:
            effective = fp_flags[-1] if fp_flags else "none"
            return f"{source}: effective floating-point mode is {effective}; expected /fp:strict"
        return None

    optimization_flags: list[str] = []
    for token in flags:
        if token == "-O":
            # GCC and Clang define bare -O as -O1.
            optimization_flags.append("-O1")
        elif re.fullmatch(r"-O(?:[0-3]|g|s|z|fast)", token):
            optimization_flags.append("-O" + token[2:])
        elif token.startswith("-O"):
            return f"{source}: unsupported or ambiguous optimization option {token!r}"
    if not optimization_flags or optimization_flags[-1] not in {"-O2", "-O3"}:
        effective = optimization_flags[-1] if optimization_flags else "none"
        return f"{source}: effective optimization is {effective}; expected -O2 or -O3"

    for token in flags:
        if token.startswith(("-fdenormal-fp-math=", "-fdenormal-fp-math-f32=")):
            if not token.endswith("=ieee"):
                return f"{source}: unsupported denormal floating-point option {token!r}"

    if not fast_math or fast_math[-1] != "-fno-fast-math":
        return f"{source}: effective command must retain -fno-fast-math"

    if not contracts or contracts[-1] != "-ffp-contract=off":
        return f"{source}: effective command must retain -ffp-contract=off"
    return None


def verify_compile_commands(compile_commands: Path, source_root: Path,
                            required_sources: tuple[str, ...] = REQUIRED_SOURCES) -> list[str]:
    try:
        entries = json.loads(compile_commands.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"cannot read compile database: {error}"]
    if not isinstance(entries, list):
        return ["compile database root must be a JSON array"]

    errors: list[str] = []
    normalized_entries = [(entry, source_relative(entry, source_root))
                          for entry in entries if isinstance(entry, dict) and "file" in entry]
    for required in required_sources:
        matching = [entry for entry, relative in normalized_entries if relative == required]
        if not matching:
            errors.append(f"required first-party source is absent: {required}")
    performance_entries = [(entry, relative) for entry, relative in normalized_entries
                           if Path(relative).suffix == ".cpp"
                           and Path(relative).parts
                           and Path(relative).parts[0] in PERFORMANCE_SOURCE_DIRS]
    for entry, relative in performance_entries:
        try:
            error = inspect_command(command_tokens(entry), relative)
        except (KeyError, TypeError, ValueError) as failure:
            error = f"{relative}: malformed compile command: {failure}"
        if error:
            errors.append(error)
    if not performance_entries:
        errors.append("compile database has no first-party app, example, or benchmark C++ sources")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile-commands", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args(argv)
    errors = verify_compile_commands(args.compile_commands, args.source_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("First-party app/example/benchmark commands have optimization and strict floating-point flags.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
