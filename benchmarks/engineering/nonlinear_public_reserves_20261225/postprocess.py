"""Independent, post-selection detail scoring for the frozen public run."""
import csv
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import ast

import runner
from witness import check as witness_check


def load(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def json_safe(value):
    """Keep non-finite numeric outcomes explicit in JSON diagnostics."""
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


class WrongShape(ast.NodeTransformer):
    """Linearized control: sin(arg)->arg and sqrt(arg)->arg, offline only."""
    def visit_Call(self, node):
        node = self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in ("sin", "sqrt"):
            return node.args[0]
        return node


def child_score(binary, seed, expression):
    output = subprocess.check_output(
        [binary / "fixtures", "score", str(seed)], input=expression + "\n",
        text=True, timeout=5
    ).strip().split("\t")
    if len(output) != 6:
        raise ValueError(f"scorer output schema for {seed}: {output}")
    return output


def node_stats(binary, rows):
    answer = {}
    for dims in (2, 3):
        keys = [k for k, r in rows.items() if r["expression"] not in (".", "") and
                ((r["family"] == "log_radical") == (dims == 2))]
        if not keys:
            continue
        proc = subprocess.run([binary / "candidate_stats", str(dims)],
            input="".join(rows[k]["expression"] + "\n" for k in keys),
            text=True, capture_output=True, check=True, timeout=10)
        parsed = list(csv.DictReader(proc.stdout.splitlines(), delimiter="\t"))
        if len(parsed) != len(keys):
            raise ValueError("candidate stat count mismatch")
        for key, r in zip(keys, parsed, strict=True):
            answer[key] = (int(r["nodes"]), int(r["depth"]))
    return answer


def main(binary: Path, out: Path, score_path: Path, draws_path: Path,
         destination: Path) -> None:
    binary = binary.resolve()
    calls = load(out / "calls.tsv")
    score_rows = load(score_path)
    sched = {seed: (family, pair, mode) for seed, family, pair, mode, _ in runner.schedule()}
    if len(calls) != 480 or len(score_rows) != 480 or len(sched) != 120:
        raise ValueError("expected complete 120 x 4 schedule")
    by = {(int(r["seed"]), r["arm"]): r for r in score_rows}
    if len(by) != 480:
        raise ValueError("duplicate or missing scored identity")

    details = []
    stage_inputs = {}
    stage_checks = []
    wrong_rows = []
    witness_rows = []
    for seed, (family, _, _) in sched.items():
        candidate_target = next((by[seed, arm]["target"] for arm in "BDPR"
                                 if by[seed, arm]["target"] not in (".", "")), None)
        if candidate_target is None:
            continue
        control_tree = WrongShape().visit(ast.parse(candidate_target, mode="eval"))
        control_expr = ast.unparse(control_tree)
        ctrl = child_score(binary, seed, control_expr)
        wrong_rows.append({"seed": seed, "family": family,
            "control": "replace sin/sqrt by argument", "expression": control_expr,
            "axis": ctrl[0], "corners": ctrl[1], "train": ctrl[2],
            "interpolation": ctrl[3], "wide": ctrl[4]})

    for seed, (family, product, mode) in sched.items():
        for arm in "BDPR":
            row = by[seed, arm]
            call = next(r for r in calls if int(r["seed"]) == seed and r["arm"] == arm)
            selected_expr = row["expression"]
            selected_stats_key = f"{seed}/{arm}"
            stage_inputs[selected_stats_key] = {"family": family, "expression": selected_expr}
            if call["status"] != "success":
                details.append({"seed": seed, "family": family, "product": product,
                    "mode": mode, "arm": arm, "status": call["status"],
                    "process_cpu": float(call["cpu"]), "elapsed": float(call["elapsed"]),
                    "search_cpu": None, "screen_cpu": None, "post_fit_cpu": None,
                    "published_generations": None, "candidate_evaluations": None,
                    "training_loss_attempts": None, "final_fit_starts": None,
                    "final_fit_loss_attempts": None, "engine_return_training_mse": None,
                    "engine_return_expression": ".", "selected_stage": row["stage"],
                    "selected_training_mse": None, "interpolation_mse": None,
                    "wide_mse": None, "axis_valid": False,
                    "joint_corners_valid": False, "expression": ".",
                    "first_strict_stage": "none", "trigger": False,
                    "work": None, "fits": [], "nodes": None, "depth": None})
                continue
            raw = runner.records(out / str(seed) / f"{arm}.tsv")
            search = runner.one(raw, "SEARCH")
            cpu_record = runner.one(raw, "CPU")
            work = runner.one(raw, "WORK") if arm != "B" else None
            protected = runner.one(raw, "PROTECTED") if arm != "B" else None
            fit_rows = [r for r in raw if r[0] == "FIT"]
            engine_expr = search[-1]
            engine_score = child_score(binary, seed, engine_expr) if engine_expr != "." else None

            # Evaluate the unmodified public-search return and every frozen
            # postprocessor choice after selection, never inside the search.
            exprs = [("engine_return", engine_expr)]
            for p in raw:
                if p[0] == "PAIR":
                    exprs.append((p[1], p[-1]))
            first = "none"
            for stage, expr in exprs:
                if expr == ".":
                    continue
                res = child_score(binary, seed, expr)
                ok = all(math.isfinite(float(x)) and float(x) <= 1e-24 for x in res[2:5]) and res[0] == "1" and res[1] == "1"
                stage_checks.append({"seed": seed, "arm": arm, "stage": stage,
                    "training": float(res[2]), "interpolation": float(res[3]),
                    "wide": float(res[4]), "valid_axis": res[0] == "1",
                    "valid_corners": res[1] == "1", "strict_hit": ok})
                if ok and first == "none":
                    first = stage

            bounds = [[.02, 2.5]] * 2 if family == "log_radical" else [[-1.44, 1.44]] * 3
            if selected_expr not in (".", ""):
                witness_rows.append(witness_check({"id": f"{seed}/{arm}",
                    "target": row["target"], "expression": selected_expr, "box": bounds}))

            details.append({
                "seed": seed, "family": family, "product": product, "mode": mode,
                "arm": arm, "status": call["status"], "process_cpu": float(call["cpu"]),
                "elapsed": float(call["elapsed"]),
                "search_cpu": float(cpu_record[0]), "screen_cpu": float(cpu_record[1]),
                "post_fit_cpu": max(0.0, float(cpu_record[2])-float(cpu_record[0])-float(cpu_record[1])),
                "published_generations": int(search[1]), "candidate_evaluations": int(search[2]),
                "training_loss_attempts": int(search[3]), "final_fit_starts": int(search[4]),
                "final_fit_loss_attempts": int(search[5]),
                "engine_return_training_mse": float(engine_score[2]) if engine_score else None,
                "engine_return_expression": engine_expr,
                "selected_stage": row["stage"], "selected_training_mse": float(row["train"]) if row["train"] != "." else None,
                "interpolation_mse": float(row["interpolation"]) if row["interpolation"] != "." else None,
                "wide_mse": float(row["wide"]) if row["wide"] != "." else None,
                "axis_valid": row["axis"] == "1", "joint_corners_valid": row["corners"] == "1",
                "expression": selected_expr, "first_strict_stage": first,
                "trigger": bool(int(protected[0])) if protected else False,
                "work": work, "fits": fit_rows,
            })

    node_counts = node_stats(binary, stage_inputs)
    for row in details:
        stats = node_counts.get(f"{row['seed']}/{row['arm']}")
        row["nodes"] = stats[0] if stats else None
        row["depth"] = stats[1] if stats else None

    with draws_path.open(newline="") as stream:
        operator_rows = list(csv.DictReader(stream, delimiter="\t"))
    op = {(int(r["seed"]), r["i"]+r["j"]): r["operator"] for r in operator_rows}
    if len(op) != 288:
        raise ValueError("operator draw matrix incomplete")
    hit = {(int(r["seed"]), r["arm"]): r["status"] == "success" and
        r["axis_valid"] and r["joint_corners_valid"] and
        all(r[k] is not None and math.isfinite(r[k]) and r[k] <= 1e-24 for k in
            ("selected_training_mse", "interpolation_mse", "wide_mse"))
        for r in details}
    groups = {}
    exp_ids = [s for s, (f, _, _) in sched.items() if f == "exp_product3"]
    for product in ("01", "02", "12"):
        ids = [s for s in exp_ids if sched[s][1] == product]
        groups[product] = {"n": len(ids), "random_operator": {}, "P_vs": {}}
        # Explicit keys keep the comparison and direction clear.
        for arm in "BDR":
            groups[product]["P_vs"][arm] = {
                "wins": sum(hit[s, "P"] and not hit[s, arm] for s in ids),
                "losses": sum(hit[s, arm] and not hit[s, "P"] for s in ids),
                "ties": sum(hit[s, arm] == hit[s, "P"] for s in ids)}
        for operator in ("add", "sub", "mul"):
            op_ids = [s for s in ids if op[s, product] == operator]
            groups[product]["random_operator"][operator] = {"n": len(op_ids),
                "R_hits": sum(hit[s, "R"] for s in op_ids),
                "P_hits": sum(hit[s, "P"] for s in op_ids),
                "P_vs_R": {"wins": sum(hit[s, "P"] and not hit[s, "R"] for s in op_ids),
                           "losses": sum(hit[s, "R"] and not hit[s, "P"] for s in op_ids),
                           "ties": sum(hit[s, "R"] == hit[s, "P"] for s in op_ids)}}

    aggregate = {}
    for family in ("exp_product3", "log_radical"):
        aggregate[family] = {}
        for arm in "BDPR":
            subset = [r for r in details if r["family"] == family and r["arm"] == arm]
            aggregate[family][arm] = {
                "n": len(subset),
                "strict_hits": sum(hit[r["seed"], arm] for r in subset),
                "loose_1e-12_hits": sum(r["status"] == "success" and r["axis_valid"] and
                    r["joint_corners_valid"] and all(math.isfinite(r[k]) and r[k] <= 1e-12 for k in
                    ("selected_training_mse", "interpolation_mse", "wide_mse")) for r in subset),
                "invalid_or_missing": sum(not r["axis_valid"] or not r["joint_corners_valid"] or
                    r["selected_training_mse"] is None or any(not math.isfinite(r[k]) for k in
                    ("selected_training_mse", "interpolation_mse", "wide_mse") if r[k] is not None) for r in subset),
                "cpu_sum": sum(r["process_cpu"] for r in subset),
                "cpu_median": statistics.median(r["process_cpu"] for r in subset),
                "train_median": statistics.median(r["selected_training_mse"] for r in subset
                    if r["selected_training_mse"] is not None),
                "interpolation_median": statistics.median(r["interpolation_mse"] for r in subset
                    if r["interpolation_mse"] is not None),
                "wide_finite_median": statistics.median([r["wide_mse"] for r in subset
                    if r["wide_mse"] is not None and math.isfinite(r["wide_mse"])])
                    if any(r["wide_mse"] is not None and math.isfinite(r["wide_mse"]) for r in subset) else None,
                "nodes_median": statistics.median([r["nodes"] for r in subset if r["nodes"] is not None])
                    if any(r["nodes"] is not None for r in subset) else None,
                "triggered": sum(r["trigger"] for r in subset),
                "reserve_fit_starts": sum(sum(f[1] == "reserve" for f in r["fits"]) for r in subset),
                "search_cpu_median": statistics.median(r["search_cpu"] for r in subset),
                "screen_cpu_median": statistics.median(r["screen_cpu"] for r in subset),
                "post_fit_cpu_median": statistics.median(r["post_fit_cpu"] for r in subset),
                "candidate_evaluations": sum(r["candidate_evaluations"] for r in subset),
                "published_generations": sum(r["published_generations"] for r in subset),
                "training_loss_attempts": sum(r["training_loss_attempts"] for r in subset),
                "final_fit_attempts": sum(r["final_fit_loss_attempts"] for r in subset),
            }

    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "per-run-details.jsonl").open("w") as f:
        for r in details:
            f.write(json.dumps(json_safe(r), allow_nan=False, sort_keys=True) + "\n")
    with (destination / "stage-checks.jsonl").open("w") as f:
        for r in stage_checks:
            f.write(json.dumps(json_safe(r), allow_nan=False, sort_keys=True) + "\n")
    with (destination / "wrong-law-controls.tsv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(wrong_rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(wrong_rows)
    with (destination / "interval-witnesses.jsonl").open("w") as f:
        for r in witness_rows:
            f.write(json.dumps(json_safe(r), allow_nan=False, sort_keys=True) + "\n")
    summary = {"by_family_arm": aggregate, "exp_product_location_and_random_operator": groups,
        "witness_dispositions": {s: sum(r["status"] == s for r in witness_rows)
                                  for s in ("disproved", "unresolved")},
        "stage_check_count": len(stage_checks),
        "stage_first_strict_hits": {a: sum(r["arm"] == a and r["strict_hit"] and
                                               next((q["first_strict_stage"] for q in details
                                                     if q["seed"] == r["seed"] and q["arm"] == a), "none") == r["stage"]
                                         for r in stage_checks) for a in "BDPR"},
        "wrong_law_controls": {"count": len(wrong_rows), "strict_hits": sum(
            all(math.isfinite(float(r[k])) and float(r[k]) <= 1e-24 for k in
                ("train", "interpolation", "wide")) and r["axis"] == "1" and r["corners"] == "1"
            for r in wrong_rows)},
        "operator_draw_rows": len(operator_rows)}
    (destination / "details-summary.json").write_text(json.dumps(json_safe(summary), allow_nan=False,
        sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit("usage: postprocess.py BIN OUT SCORES OPERATOR_DRAWS DESTINATION")
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]),
         Path(sys.argv[4]), Path(sys.argv[5]))
