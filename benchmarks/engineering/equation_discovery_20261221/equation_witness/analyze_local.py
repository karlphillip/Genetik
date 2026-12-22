"""Run conservative witness checks on the frozen 128-run local archive."""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from witness import check


def domain(workload):
    if workload == "log_radical":
        return [[0.02, 2.5], [0.02, 2.5]]
    if workload == "rational":
        return [[-1.44, 1.44], [-1.08, 1.08]]
    dims = {"linear": 2, "polynomial3": 3, "trig_interaction": 2,
            "nested3": 3, "exp_product3": 3, "feynman5": 5}[workload]
    return [[-1.44, 1.44]] * dims


def main(root):
    root = Path(root)
    run_path = root / "results" / "runs.tsv"
    runs = list(csv.DictReader(run_path.open(encoding="utf-8"), delimiter="\t"))
    if len(runs) != 128:
        raise ValueError(f"expected 128 frozen runs, found {len(runs)}")
    ids = set()
    out = root / "results" / "witnesses.jsonl"
    with out.open("w", encoding="utf-8") as dst:
        for r in runs:
            rid = f"{r['workload']}/{r['arm']}/{r['cpu_budget_s']}/{r['dataset_seed']}"
            if rid in ids:
                raise ValueError(f"duplicate run identity {rid}")
            ids.add(rid)
            if not r["expression"]:
                result = {"id": rid, "status": "missing_candidate",
                          "reason": "the constructor returned no equation"}
            else:
                result = check({"id": rid, "target": r["target_equation"],
                                "expression": r["expression"], "box": domain(r["workload"])})
            dst.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    witnesses = [json.loads(line) for line in out.read_text().splitlines()]
    by_id = {w["id"]: w for w in witnesses}
    prior = {r["workload"] + "/" + r["arm"] + "/" + r["budget_s"] + "/" + r["dataset_seed"]: r
             for r in csv.DictReader((root / "results" / "symbolic.tsv").open(encoding="utf-8"), delimiter="\t")}
    expected_ids = {f"{r['workload']}/{r['arm']}/{r['cpu_budget_s']}/{r['dataset_seed']}" for r in runs}
    if set(prior) != expected_ids:
        raise ValueError("prior symbolic result identities do not match the run archive")
    summary = defaultdict(lambda: {"proved": 0, "disproved": 0, "unresolved": 0, "missing_candidate": 0,
                                    "n": 0, "train": [], "interp": [], "extra": [],
                                    "threshold": defaultdict(int), "structural": 0, "extra_invalid": 0})
    for r in runs:
        rid = f"{r['workload']}/{r['arm']}/{r['cpu_budget_s']}/{r['dataset_seed']}"
        witness = by_id[rid]
        symbolic = prior.get(rid, {}).get("disposition", "unresolved")
        disposition = ("proved" if symbolic == "proved" else
                       "disproved" if symbolic == "disproved" or witness["status"] == "disproved" else
                       "missing_candidate" if witness["status"] == "missing_candidate" else "unresolved")
        key = (r["workload"], r["arm"])
        s = summary[key]
        s[disposition] += 1
        s["n"] += 1
        s["train"].append(float(r["training_mse"]))
        s["interp"].append(float(r["interpolation_mse"]))
        s["extra"].append(float(r["extrapolation_mse"]))
        s["extra_invalid"] += bool(r["expression"]) and not math.isfinite(float(r["extrapolation_mse"]))
        if r["target_structure_key"] == r["expression_structure_key"]:
            s["structural"] += 1
        for threshold in (1e-4, 1e-6, 1e-8, 1e-12):
            if float(r["training_mse"]) <= threshold and float(r["interpolation_mse"]) <= threshold:
                s["threshold"][threshold] += 1
    output = root / "results" / "witness_summary.tsv"
    with output.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["workload", "arm", "n", "proved", "disproved", "unresolved", "missing_candidate",
                    "training_median_mse", "interpolation_median_mse", "extrapolation_median_mse",
                    "extrapolation_invalid",
                    "joint_1e-4", "joint_1e-6", "joint_1e-8", "joint_1e-12",
                    "same_structure_key"])
        import statistics
        for (workload, arm), s in sorted(summary.items()):
            w.writerow([workload, arm, s["n"], s["proved"], s["disproved"], s["unresolved"], s["missing_candidate"],
                        f"{statistics.median(s['train']):.12g}",
                        f"{statistics.median(s['interp']):.12g}",
                        f"{statistics.median(s['extra']):.12g}",
                        s["extra_invalid"],
                        *(s["threshold"][t] for t in (1e-4, 1e-6, 1e-8, 1e-12)), s["structural"]])
    if len(by_id) != 128 or set(by_id) != ids:
        raise ValueError("witness identity mismatch")
    stages = list(csv.DictReader((root / "results" / "stages.tsv").open(encoding="utf-8"), delimiter="\t"))
    runs_by_key = {(r["workload"], r["arm"], r["dataset_seed"],
                    str(int(float(r["cpu_budget_s"])) )): r for r in runs}
    stage_counts = defaultdict(lambda: [0, 0])
    for row in stages:
        workload, arm, seed, budget = row["run_id"].rsplit("-", 3)
        run = runs_by_key.get((workload, arm, seed, budget))
        if run is None:
            raise ValueError(f"stage row has no run binding: {row['run_id']}")
        slot = stage_counts[(workload, arm, row["stage"])]
        slot[0] += 1
        slot[1] += row["expression_structure_key"] == run["target_structure_key"]
    if len(stages) != 15541:
        raise ValueError(f"expected 15,541 retained stage snapshots, found {len(stages)}")
    stage_path = root / "results" / "stage_structure_summary.tsv"
    with stage_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["workload", "arm", "stage", "retained_rows", "target_structure_key_matches"])
        for key, counts in sorted(stage_counts.items()):
            w.writerow([*key, *counts])
    print(f"wrote {out} and {output}: {len(by_id)} exact run bindings")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: analyze_local.py BENCHMARK_DIRECTORY")
    main(sys.argv[1])
