#!/usr/bin/env python3
"""Read-only additive verification for residual proposal correction v4."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "c1332905371cf28a375cd45fb65a851fba34e580"
PROTOTYPE = "e4ff7e45d7dea7582f640e0ebc9051be92df66f8"
EXPECTED = {
    "docs/BASELINE.md",
    "docs/ROADMAP.md",
    "docs/SYMBOLIC_REGRESSION.md",
    "genetik/ScalarMathematicsRun.hpp",
    "genetik/SymbolicRegression.hpp",
    "tests/CMakeLists.txt",
    "tests/CTestCategories.txt",
    "scripts/check_ci_manifest.py",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need(condition, message):
    if not condition:
        raise SystemExit(message)


def load_assessor():
    path = ROOT / "source/assess_point_difference_v4.py"
    spec = importlib.util.spec_from_file_location("point_assessor_v4", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    # Checks frozen packages, receipts and both historical checksum sets. The
    # original verifier is preserved unchanged.
    subprocess.run([sys.executable, str(ROOT / "source/verify_evidence.py")], check=True)

    expected_rows = load_assessor().assess_rows()
    record = json.loads((ROOT / "evidence/v4/point-differences.json").read_text())
    need(len(expected_rows) == 16, "assessor did not load exactly 16 saved winners")
    need(record["rows"] == expected_rows, "saved interval output differs from recomputation")
    need(all(row["status"] == "proved_nonzero_difference" for row in expected_rows),
         "a candidate-target interval contains zero or could not be assessed")

    frozen = json.loads((ROOT / "evidence/v1/independent-assessment.json").read_text())["scores"]
    total = {
        key: sum(row["proposal"][key] for row in frozen if row["method"] == "residual")
        for key in ("residual_attempts", "residual_generated", "residual_fitted", "residual_useful",
                    "residual_rejections", "residual_invalid_fits")
    }
    need(total == {
        "residual_attempts": 235894,
        "residual_generated": 11904,
        "residual_fitted": 11904,
        "residual_useful": 9205,
        "residual_rejections": 223990,
        "residual_invalid_fits": 904,
    }, "saved proposal-funnel counters changed")
    need(total["residual_attempts"] == total["residual_rejections"] + total["residual_generated"],
         "attempt counter reconciliation failed")

    repo = ROOT.parent.parent
    for path in EXPECTED:
        actual = (repo / path).read_bytes()
        frozen_bytes = subprocess.run(["git", "show", f"{BASE}:{path}"], cwd=repo,
                                      check=True, stdout=subprocess.PIPE).stdout
        need(actual == frozen_bytes, "production file differs from frozen base: " + path)
    subprocess.run(["git", "merge-base", "--is-ancestor", PROTOTYPE, "HEAD"], cwd=repo, check=True)

    manifest = ROOT / "checksums/derived-v4.sha256"
    entries = manifest.read_text().splitlines()
    for line in entries:
        expected, rel = line.split("  ", 1)
        need(sha(ROOT / rel) == expected, "v4 checksum mismatch: " + rel)
    sine_regression = load_assessor().regression_sin_half_alternating_series()
    need(sine_regression["passed"], "exact rational sin(1/2) regression failed")
    need(record.get("sin_half_exact_alternating_series_regression", {}).get("passed") is True,
         "saved exact rational sin(1/2) regression record missing")
    print(json.dumps({
        "status": "passed", "point_rows": 16, "proved_nonzero": 16,
        "sin_half_exact_alternating_series_regression": True,
        "funnel_attempts": total["residual_attempts"], "production_files_match_base": len(EXPECTED),
        "prototype_commit_preserved": True, "v4_checksum_files": len(entries),
    }))


if __name__ == "__main__":
    main()
