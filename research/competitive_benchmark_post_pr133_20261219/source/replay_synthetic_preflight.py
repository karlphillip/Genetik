#!/usr/bin/env python3
"""Replay the frozen 255-row synthetic pipeline in a disposable directory."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIPELINE = HERE / "pipeline_stage.py"
NAMES = ("preflight-runner.json", "preflight-verifier.json",
         "preflight-scorer.json", "preflight-assessment.json",
         "preflight-aggregator.json")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--predecessor", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    inputs = args.predecessor / "inputs"
    if args.output.exists():
        raise SystemExit("disposable output must be new")
    args.output.mkdir(parents=True)
    fixture_dir = args.output / "fixtures"
    fixture_dir.mkdir()
    manifest_dir = args.output / "manifests"
    manifest_dir.mkdir()
    out = args.output / "pipeline"
    out.mkdir()
    manifests = {}
    copied = {}

    def bind(row: dict, role: str) -> None:
        original = Path(row["path"])
        digest = row["sha256"]
        if not original.is_file() or sha(original) != digest:
            raise ValueError(f"retained {role} fixture missing or hash-mismatched")
        target = copied.get(digest)
        if target is None:
            target = fixture_dir / f"{role}-{digest[:16]}.json"
            shutil.copyfile(original, target)
            if sha(target) != digest:
                raise ValueError(f"copied {role} fixture hash changed")
            copied[digest] = target
        row["path"] = str(target)

    for name in NAMES:
        manifest = json.loads((inputs / name).read_text(encoding="utf-8"))
        for control in manifest.get("controls", []):
            bind(control["training"], "training")
            if "assessment" in control:
                bind(control["assessment"], "assessment")
        manifest["outputs_dir"] = str(out)
        for field in ("candidate_outputs", "verified_receipts", "scores", "report"):
            if field in manifest:
                manifest[field] = str(out / Path(manifest[field]).name)
        target = manifest_dir / name
        target.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        manifests[name] = target

    commands = [
        ("runner", manifests["preflight-runner.json"], out / "candidate-outputs.json", []),
        ("verifier", manifests["preflight-verifier.json"], out / "verified-receipts.json",
         ["--candidate-output", str(out / "candidate-outputs.json")]),
        ("scorer", manifests["preflight-scorer.json"], out / "independent-scores.json",
         ["--candidate-output", str(out / "candidate-outputs.json"),
          "--verified-receipts", str(out / "verified-receipts.json"),
          "--assessment-bundle", str(manifests["preflight-assessment.json"])]),
        ("aggregator", manifests["preflight-aggregator.json"], out / "scientific-report.json",
         ["--scores-input", str(out / "independent-scores.json")]),
    ]
    for stage, manifest, output, extra in commands:
        result = subprocess.run([sys.executable, str(PIPELINE), stage, "--manifest", str(manifest),
                                 *extra, "--output", str(output)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, check=False)
        if result.returncode:
            raise RuntimeError(f"production {stage} failed: {result.stderr[-2000:]}")
    report = json.loads((out / "scientific-report.json").read_text())
    if report.get("status") != "passed" or report.get("run_count") != 255 or report.get("exact_run_count") != 255:
        raise RuntimeError(f"production synthetic aggregate did not pass exactly: {report}")
    result = {"synthetic_only": True, "production_stages": [row[0] for row in commands],
              "run_count": report["run_count"], "exact_run_count": report["exact_run_count"],
              "status": report["status"], "training_assessment_split": True,
              "source_predecessor_unchanged": True,
              "aggregate_sha256": sha(out / "scientific-report.json")}
    (args.output / "qualification-report.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
