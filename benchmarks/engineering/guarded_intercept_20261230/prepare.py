"""Freeze the 241-case archived N cohort and validate its training-row digests."""

import gzip
import hashlib
import json
import subprocess
from pathlib import Path

from fixtures import rows

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
N_COMMIT = "b32cf3ec94bef77b3789f8ce1feb47e22462dcb8"
AUDIT_COMMIT = "75a1887baa50634879120dc8383cfa5177c00b47"


def show(revision, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{revision}:{path}"])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    n_runs = [
        json.loads(line)
        for line in gzip.decompress(
            show(N_COMMIT, "benchmarks/engineering/full_ninth_20261229/evidence/runs.jsonl.gz")
        ).splitlines()
    ]
    n_by_case = {int(item["case"]): item for item in n_runs}
    keys = json.loads(
        show(AUDIT_COMMIT, "benchmarks/engineering/coefficient_ambiguity_20261229/data/keys.json")
    )
    audit = {int(item["case"]): item for item in keys if item["source"] == "N" and item["panel"] == "ninth"}
    controls = json.loads((HERE / "controls.json").read_text())
    if len(audit) != 241 or len(n_by_case) != 497:
        raise SystemExit("unexpected archived panel dimensions")
    schedule = []
    for case in sorted(audit):
        key, reference = audit[case], n_by_case.get(case)
        if reference is None or "N" not in reference["runs"]:
            raise SystemExit(f"missing archived N case {case}")
        if reference["name"] != key["name"] or bool(reference["grid"]) != bool(key["grid"]):
            raise SystemExit(f"archived metadata mismatch at {case}")
        if reference["sha"] != key["sha"][0]:
            raise SystemExit(f"archive training hash mismatch at {case}")
        target = reference["target"]
        if case in controls and controls[str(case)]["target"] != target:
            raise SystemExit(f"saved control target mismatch at {case}")
        training = rows(case, target, "train")
        if digest(training) != reference["sha"]:
            raise SystemExit(f"regenerated training data mismatch at {case}")
        group = controls[str(case)]["group"] if str(case) in controls else "ordinary"
        if group == "archive":
            group = "ordinary"
        schedule.append(
            {
                "case": case,
                "group": group,
                "name": reference["name"],
                "grid": bool(reference["grid"]),
                "seed": str(reference["seed"]),
                "train_sha256": reference["sha"],
            }
        )
    counts = {}
    for item in schedule:
        counts[item["group"]] = counts.get(item["group"], 0) + 1
    if counts != {"ordinary": 192, "stress": 32, "regression": 13, "legacy": 4}:
        raise SystemExit(f"cohort grouping mismatch: {counts}")
    payload = {
        "N_source": N_COMMIT,
        "audit_source": AUDIT_COMMIT,
        "production_base": "7f9e845780d1c9442822dccf1d1a2b0dedd38aab",
        "row_count": 128,
        "training_only_schedule": schedule,
        "group_counts": counts,
    }
    (HERE / "schedule.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"cases": len(schedule), "groups": counts, "schedule_sha256": digest((HERE / "schedule.json").read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    main()
