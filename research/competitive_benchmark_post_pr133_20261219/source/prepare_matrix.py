#!/usr/bin/env python3
"""Freeze the paired task/seed identities without reading assessment rows."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/competitive_benchmark_post_pr133_20261219"
HIST = ROOT / "research/three_framework_benchmark_20261204/inputs"
FEYN = ROOT / "research/pmlb_external_discovery_20261206/inputs/splits"
RECENT = STUDY / "inputs"

TASKS = {
    "polynomial": (HIST, "polynomial", "historical", "0.25 + 0.9*x0 - 0.45*x0^2 + 0.12*x0^4", "[−1,1]", 3),
    "pole_free_rational": (HIST, "rational", "historical", "(0.55 - 0.22*x0 + 0.18*x0^2)/(1 + 0.12*x0 + 0.08*x0^2)", "[−1,1]", 3),
    "sinusoidal": (HIST, "sinusoidal", "historical", "-0.2 + 0.9*sin(2.1*x0 + 0.35)", "[−1,1]", 3),
    "rational_plus_sinusoidal": (HIST, "mixed", "historical", "(0.42 + 0.25*x0)/(1 + 0.18*x0 + 0.07*x0^2) + 0.3*sin(1.4*x0 - 0.2)", "[−1,1]", 3),
    "multivariate_interaction": (HIST, "interaction", "historical", "0.15 + 0.8*x0*x1 - 0.25*x0 + 0.35*x1^2", "x0,x1 ∈ [−1,1]", 3),
    "mixed_interaction": (RECENT, "mixed_interaction", "recent", "sin(x0*x1) + 0.4*x0 - 0.2*x1", "x0,x1 ∈ [−1,1]", 5),
    "nested_composition": (RECENT, "nested_composition", "recent", "cos(x0 + 0.6*x1)*sin(x1 - x0) + 0.2", "x0,x1 ∈ [−1,1]", 5),
    "logarithmic_radical": (RECENT, "log_radical", "recent", "log(x0 + 2) + 0.4*sqrt(x1^2 + 0.25)", "x0,x1 ∈ [−1,1]", 3),
    "nonlinear_product": (RECENT, "nonlinear_product", "recent", "sin(0.7*x0)*exp(0.2*x1) + 0.15", "x0,x1 ∈ [−1,1]", 3),
    "exponential_cosine": (RECENT, "exponential_cosine", "recent", "exp(-0.4*x0)*cos(x1) + 0.1*x0", "x0,x1 ∈ [−1,1]", 3),
    "new_softplus_radical": (RECENT, "new_softplus_radical", "recent", "log(1 + exp(0.7*x0 - 0.3*x1)) + sqrt(0.2 + (x0-x1)^2)", "x0,x1 ∈ [−1,1]", 2),
    "new_rational_trig_interaction": (RECENT, "new_rational_trig_interaction", "recent", "(x0^2 - 0.2*x1)/(1 + 0.3*x0^2) + cos(0.8*x0*x1)", "x0,x1 ∈ [−1,1]", 2),
    "feynman_I_12_1": (FEYN, "feynman_I_12_1", "feynman", "x0*x1", "retained PMLB source domain", 3),
    "feynman_I_13_12": (FEYN, "feynman_I_13_12", "feynman", "x4*x0*x1*(1/x3 - 1/x2)", "retained PMLB source domain; x2,x3 != 0", 5),
    "feynman_I_12_11": (FEYN, "feynman_I_12_11", "feynman", "x0*(x1 + x2*x3*sin(x4))", "retained PMLB source domain", 5),
}
SEEDS = (202612190101, 202612190102, 202612190103, 202612190104, 202612190105)
CONFIGS = ("A", "B", "C", "PySR", "PyOperon")


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    matrix = []
    files = []
    ordered_tasks = list(TASKS)
    for task_i, (task, (base, stem, family, equation, domain, nseeds)) in enumerate(TASKS.items()):
        seeds = SEEDS[:nseeds]
        if task.startswith("feynman_"):
            train = base / f"{stem}-training.csv"
            heldout = base / f"{stem}-heldout.csv"
        else:
            train = base / f"{stem}-training.csv"
            heldout = base / f"{stem}-heldout.csv"
        # Inspect the training header/row count only. Assessment is identified
        # by path, size and digest; its rows are not parsed here.
        with train.open("r", encoding="utf-8") as source:
            header = source.readline().strip().split(",")
            train_rows = sum(1 for _ in source)
        train_id, heldout_id = f"{task}-training", f"{task}-assessment"
        files.extend([
            {"id": train_id, "path": str(train.resolve()), "sha256": sha(train), "role": "training"},
            {"id": heldout_id, "path": str(heldout.resolve()), "sha256": sha(heldout), "role": "assessment"},
        ])
        files_info = {"training": {"id": train_id, "sha256": sha(train), "rows": train_rows},
                      "assessment": {"id": heldout_id, "sha256": sha(heldout),
                                     "bytes": heldout.stat().st_size}}
        grammar = ("add,sub,mul,div,sin" if family in ("historical", "feynman")
                   else "add,sub,mul,div,sin,cos,exp,log,sqrt")
        for si, seed in enumerate(seeds):
            for ci, config in enumerate(CONFIGS):
                rid = f"{task}-{config.lower()}-{seed}"
                order = (ci + si + task_i) % len(CONFIGS)
                matrix.append({"run_id": rid, "task": task, "task_family": family,
                               "configuration": config, "seed": seed,
                               "training_artifact": train_id, "training_path": str(train.resolve()),
                               "training_sha256": files_info["training"]["sha256"],
                               "assessment_artifact": heldout_id,
                               "assessment_path": str(heldout.resolve()),
                               "assessment_sha256": files_info["assessment"]["sha256"],
                               "dimensions": len(header) - 1, "training_rows": train_rows,
                               "domain": domain, "grammar_family": family,
                               "operon_symbols": grammar, "order_rotation": order})
    task_order = {task: index for index, task in enumerate(TASKS)}
    seed_order = {seed: index for index, seed in enumerate(SEEDS)}
    matrix.sort(key=lambda row: (task_order[row["task"]], seed_order[row["seed"]], row["order_rotation"]))
    plan = {"source_sha": "cd0818bc04604df6aa29d09409dfd3d02efd9178",
            "workloads": [{"id": task, "equation": args[3], "input_domain": args[4],
                           "family": args[2], "data": {"training": str(args[0]/f"{args[1]}-training.csv"),
                                                         "assessment": str(args[0]/f"{args[1]}-heldout.csv")}}
                          for task, args in TASKS.items()],
            "runs": matrix, "artifacts": files,
            "main_run_count": len(matrix), "runs_by_configuration": len(matrix) // len(CONFIGS),
            "seed_policy": "same seed per task across A-E; configuration order rotates by fixed task and seed indices",
            "assessment_policy": "metadata and hashes only at plan time; scorer-only access after training candidate freeze"}
    out = STUDY / "plan"
    out.mkdir(exist_ok=True)
    (out / "matrix.json").write_text(json.dumps(plan, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"workloads": len(TASKS), "runs": len(matrix),
                      "by_configuration": len(matrix)//len(CONFIGS)}, sort_keys=True))


if __name__ == "__main__":
    main()
