#!/usr/bin/env python3
"""Frozen lost-candidate and whole-law screen over the archived successor captures."""
import ast
import functools
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import sympy as sp

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/pmlb_external_discovery_20261206"
SCORER_PATH = STUDY / "source/score_frozen_results.py"
TASKS = ("feynman_I_13_12", "feynman_I_12_11")
SEEDS = (202612061, 202612062, 202612063)
THRESHOLD = 1e-3


def load_scorer():
    spec = importlib.util.spec_from_file_location("frozen_observation_scorer", SCORER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def training_rms(scorer, task):
    _, y = scorer.read_csv(STUDY / "inputs/splits" / f"{task}-training.csv")
    return max(1.0, float(np.sqrt(np.mean(y ** 2))))


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def make_whole_law_checker(scorer):
    symbols = sp.symbols("x0:5")
    targets = {task: scorer.TARGETS[task](symbols) for task in TASKS}

    @functools.lru_cache(maxsize=250000)
    def symbolic_equal(task, source):
        try:
            tree = ast.parse(source.replace("^", "**"), mode="eval")
            required = {f"x{i}" for i in range(5)}
            names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
            if not required <= names:
                return "disproved_missing_variable"
            value = scorer.sym_expr(tree, symbols)
            difference_expr = value - targets[task]
            # Use a cheap float pass to find likely witnesses; confirm every
            # witness at high precision before treating it as a disproof.
            for k in (1,):
                values = [sp.Rational(13 + ((k * 17 + j * 11) % 37), 10) for j in range(5)]
                if any(not (1 <= v <= 5) for v in values):
                    continue
                bindings = dict(zip(symbols, values))
                try:
                    xrow = np.asarray([[float(v) for v in values]], dtype=np.float64)
                    if any(not np.isfinite(scorer.evaluate(node.right, xrow)).all() or
                           np.any(scorer.evaluate(node.right, xrow) == 0)
                           for node in ast.walk(tree)
                           if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
                        continue
                    observed = float(np.asarray(scorer.evaluate(tree, xrow)).reshape(-1)[0])
                    x0, x1, x2, x3, x4 = map(float, values)
                    expected = (x4 * x0 * x1 * (1 / x3 - 1 / x2)
                                if task == "feynman_I_13_12"
                                else x0 * (x1 + x2 * x3 * math.sin(x4)))
                    if not math.isfinite(observed) or not math.isfinite(expected) or abs(observed - expected) <= 1e-8 * max(1, abs(expected)):
                        continue
                except Exception:
                    continue
                delta = sp.N(difference_expr.subs(bindings), 80)
                if delta.is_finite and abs(delta) > sp.Float("1e-50"):
                    return "disproved_counterexample"
            difference = sp.trigsimp(sp.cancel(sp.together(value - targets[task])))
            if difference == 0 or difference.equals(0) is True:
                return "proved"
            status = scorer.symbolic_status(task, tree)
            if status == "proved":
                return "proved"
            return "disproved_counterexample" if status == "disproved" else "unresolved"
        except Exception:
            return "unresolved"

    @functools.lru_cache(maxsize=400000)
    def subtree_matches(task, source):
        matches, unresolved, disproved, potential = [], 0, 0, 0
        try:
            root = ast.parse(source.replace("^", "**"), mode="eval")
        except Exception:
            return {"matches": tuple(), "unresolved": 0, "disproved": 0, "potential": 0}
        required = {f"x{i}" for i in range(5)}
        for node in ast.walk(root):
            if not isinstance(node, ast.expr) or node is root.body:
                continue
            names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
            if not required <= names:
                continue  # a subtree cannot equal the law if a required variable is absent
            potential += 1
            rendered = ast.unparse(node)
            comparison = symbolic_equal(task, rendered)
            if comparison == "proved":
                safe, reasons = scorer_divisor_check(node, task, scorer)
                matches.append({"subtree": rendered,
                                "source_divisor_validity": "valid" if safe else "uncertain",
                                "divisor_reasons": reasons})
            elif comparison == "unresolved":
                unresolved += 1
            else:
                disproved += 1
        return {"matches": tuple(matches), "unresolved": unresolved,
                "disproved": disproved, "potential": potential}

    def check(task, source):
        if not isinstance(source, str) or not source:
            return {"status": "missing_expression", "matches": [], "unresolved_comparisons": 0,
                    "disproved_comparisons": 0, "potential_subtrees": 0}
        direct = symbolic_equal(task, source)
        subtree_result = subtree_matches(task, source)
        matches = list(subtree_result["matches"])
        root = ast.parse(source.replace("^", "**"), mode="eval")
        required = {f"x{i}" for i in range(5)}
        potential_subtrees = subtree_result["potential"]
        if direct == "proved" and not any(m["subtree"] == source for m in matches):
            try:
                safe, reasons = scorer_divisor_check(root, task, scorer)
                matches.insert(0, {"subtree": source,
                                   "source_divisor_validity": "valid" if safe else "uncertain",
                                   "divisor_reasons": reasons})
            except Exception:
                matches.insert(0, {"subtree": source, "source_divisor_validity": "unknown",
                                   "divisor_reasons": []})
        result = {"status": "verified_match" if any(m["source_divisor_validity"] == "valid" for m in matches)
                  else ("unresolved_divisor" if matches else "no_match"), "matches": matches}
        result.update({"unresolved_comparisons": int(direct == "unresolved"),
                       "disproved_comparisons": int(direct in {"disproved_missing_variable", "disproved_counterexample"}),
                       "potential_subtrees": potential_subtrees,
                       "unresolved_subtree_comparisons": subtree_result["unresolved"],
                       "disproved_subtree_comparisons": subtree_result["disproved"]})
        return result

    return check


def scorer_divisor_check(node, task, scorer):
    reasons = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Div):
            try:
                lo, hi, uncertain = scorer.interval(sub.right, task)
                if uncertain or lo <= 0 <= hi:
                    reasons.append({"denominator": ast.unparse(sub.right), "range": [lo, hi],
                                    "uncertain": bool(uncertain)})
            except Exception as exc:
                reasons.append({"denominator": ast.unparse(sub.right), "error": str(exc)})
    return not reasons, reasons


def generation_classification(generation, published_generations, attempted_generations):
    """Classify generation IDs; generation zero is the initial snapshot."""
    if not isinstance(generation, int) or generation < 0:
        return "unknown"
    if not isinstance(published_generations, int) or not isinstance(attempted_generations, int):
        return "unknown"
    if generation == 0:
        return "initial_snapshot"
    if generation <= published_generations:
        return "published"
    if generation <= attempted_generations:
        return "unpublished_attempt"
    return "unknown"


def screen_run(package, run_id, scorer, whole_law_check):
    task, seed_text = run_id.rsplit("-", 1)
    seed = int(seed_text)
    score_task = task
    denom = training_rms(scorer, score_task)
    run = package / "runs" / run_id
    observations = []

    def add(source, equation, mse, status=None):
        finite_mse = isinstance(mse, (int, float)) and math.isfinite(float(mse)) and float(mse) >= 0
        nrmse = math.sqrt(float(mse)) / denom if finite_mse else None
        observations.append({"source": source, "equation": equation if isinstance(equation, str) else None,
                             "training_mse": float(mse) if finite_mse else None,
                             "training_nrmse": nrmse, "fitness_status": status,
                             "finite_training_score": bool(finite_mse)})

    for row in jsonl(run / "capture/trace.jsonl"):
        for phase in ("before", "after"):
            add(f"trace_{phase}", row.get(phase + "_equation"), row.get(phase + "_training_mse"),
                row.get(phase + "_status"))
    snapshots = jsonl(run / "capture/snapshots.jsonl")
    for snapshot in snapshots:
        generation = snapshot.get("generation")
        for index, candidate in enumerate(snapshot.get("candidates", [])):
            add("snapshot_candidate", candidate.get("equation"), candidate.get("training_mse"),
                candidate.get("fitness_status"))
        add("snapshot_leader", snapshot.get("best_equation"), snapshot.get("best_training_mse"),
            "leader")

    finite = [o for o in observations if o["finite_training_score"]]
    missing = len(observations) - len(finite)
    hit_indices = [i for i, o in enumerate(observations)
                   if o["training_nrmse"] is not None and o["training_nrmse"] <= THRESHOLD]
    # Symbolic matches are considered independently of numerical score.
    unique_equations = sorted({o["equation"] for o in observations if o["equation"]})
    whole_matches = []
    by_equation = {}
    for equation in unique_equations:
        by_equation[equation] = whole_law_check(score_task, equation)
    for i, observation in enumerate(observations):
        result = by_equation.get(observation["equation"], {"status": "missing_expression", "matches": []})
        if result["status"] in {"verified_match", "unresolved_divisor"}:
            whole_matches.append({"observation_index": i, "source": observation["source"],
                                  "equation": observation["equation"],
                                  "training_nrmse": observation["training_nrmse"], **result})
    symbolic_hit_indices = {m["observation_index"] for m in whole_matches if m["status"] == "verified_match"}
    qualifying = sorted(set(hit_indices) | symbolic_hit_indices)
    signatures = [(o["equation"], o["training_mse"], o["source"]) for o in observations if o["equation"]]
    unique_equation_count = len({o["equation"] for o in observations if o["equation"]})
    equation_observations = sum(o["equation"] is not None for o in observations)

    commits = jsonl(run / "capture/snapshot-commits.jsonl")
    commit_gens = [int(c["generation"]) for c in commits]
    snapshot_gens = [int(s["generation"]) for s in snapshots]
    exported = json.load(open(run / "outputs/candidate_outputs.json"))[0]
    work = exported.get("work", {})
    expected_snapshot_gens = list(range(len(snapshot_gens)))
    coverage = {
        "snapshot_generations": len(snapshot_gens),
        "snapshot_generation_first": min(snapshot_gens) if snapshot_gens else None,
        "snapshot_generation_last": max(snapshot_gens) if snapshot_gens else None,
        "snapshot_generations_contiguous_from_zero": snapshot_gens == expected_snapshot_gens,
        "durable_commit_records": len(commits),
        "commit_generations_match_snapshots": commit_gens == snapshot_gens,
        "commit_generation_first": min(commit_gens) if commit_gens else None,
        "commit_generation_last": max(commit_gens) if commit_gens else None,
        "exported_attempted_generations": work.get("attempted_generations"),
        "exported_published_generations": work.get("published_generations"),
        "durable_snapshots_match_initial_plus_published_ids": (
            isinstance(work.get("published_generations"), int) and
            snapshot_gens == list(range(work["published_generations"] + 1))),
        "durable_commit_ids_match_snapshots": commit_gens == snapshot_gens,
        "final_attempt_generation": work.get("attempted_generations"),
        "final_attempt_is_unpublished": (
            isinstance(work.get("attempted_generations"), int) and
            isinstance(work.get("published_generations"), int) and
            work["attempted_generations"] > work["published_generations"]),
        "generation_zero_is_initial_snapshot": bool(snapshot_gens and min(snapshot_gens) == 0),
        "last_published_generation": work.get("published_generations"),
        "immediately_following_attempt_generation": (
            work.get("published_generations") + 1
            if isinstance(work.get("published_generations"), int) and
            work.get("attempted_generations", 0) > work.get("published_generations", 0)
            else None),
        "last_published_generation_classification": generation_classification(
            work.get("published_generations"), work.get("published_generations"),
            work.get("attempted_generations")),
        "following_attempt_classification": generation_classification(
            work.get("published_generations", -1) + 1,
            work.get("published_generations", -1), work.get("attempted_generations", -1)),
    }
    # A concrete, reproducible witness is retained for each frozen winner.
    candidate = json.load(open(run / "outputs/candidate_outputs.json"))[0]
    winner_tree = ast.parse(candidate["equation"].replace("^", "**"), mode="eval")
    winner_status = scorer.symbolic_status(score_task, winner_tree)
    winner_uncertain_divisor = scorer.interval(winner_tree, score_task)[2]
    witness = None
    symbols = sp.symbols("x0:5")
    try:
        candidate_expr = scorer.sym_expr(winner_tree, symbols)
        target_expr = scorer.TARGETS[score_task](symbols)
        for k in range(1, 12):
            values = [sp.Rational(13 + ((k * 17 + j * 11) % 37), 10) for j in range(5)]
            if any(not (1 <= v <= 5) for v in values):
                continue
            bindings = dict(zip(symbols, values))
            delta = sp.N((candidate_expr - target_expr).subs(bindings), 80)
            if delta.is_finite and abs(delta) > sp.Float("1e-50"):
                witness = {"x": [str(v) for v in values],
                           "candidate_value": str(sp.N(candidate_expr.subs(bindings), 50)),
                           "reference_value": str(sp.N(target_expr.subs(bindings), 50)),
                           "difference": str(delta)}
                break
    except Exception:
        witness = None
    key_trace_record = None
    key_sequence = {"feynman_I_13_12-202612062": 5272,
                    "feynman_I_12_11-202612062": 5272,
                    "feynman_I_12_11-202612063": 6485}.get(run_id)
    if key_sequence is not None:
        trace_record = next(row for row in jsonl(run / "capture/trace.jsonl")
                            if row.get("sequence") == key_sequence)
        gen_snapshot = next((row for row in snapshots
                             if row.get("generation") == trace_record.get("generation")), None)
        matching_candidates = ([row for row in gen_snapshot.get("candidates", [])
                                if row.get("equation") == trace_record.get("after_equation")]
                               if gen_snapshot else [])
        published_generations = work.get("published_generations")
        attempted_generations = work.get("attempted_generations")
        after_mse = trace_record.get("after_training_mse")
        winner_mse = candidate.get("training_mse")
        gen = trace_record.get("generation")
        key_trace_record = {
            "run_id": run_id,
            "task_id": task,
            "sequence": key_sequence,
            "generation": gen,
            "elapsed_seconds": trace_record.get("elapsed_seconds"),
            "fit_completed": trace_record.get("fit_completed"),
            "before_training_mse": trace_record.get("before_training_mse"),
            "after_training_mse": trace_record.get("after_training_mse"),
            "after_equation": trace_record.get("after_equation"),
            "generation_snapshot_durable": bool(gen_snapshot and any(
                row.get("generation") == trace_record.get("generation") for row in commits)),
            "after_equation_matching_snapshot_candidates": len(matching_candidates),
            "after_equation_is_snapshot_leader": bool(gen_snapshot and
                gen_snapshot.get("best_equation") == trace_record.get("after_equation")),
            "generation_snapshot_ids": ([{"run_id": run_id, "generation": gen}]
                                         if gen_snapshot else []),
            "generation_commit_ids": [
                {"run_id": commit.get("run_id"), "generation": commit.get("generation")}
                for commit in commits if commit.get("generation") == gen],
            "exported_winner_training_mse": winner_mse,
            "after_fit_minus_winner_training_mse": (
                after_mse - winner_mse if isinstance(after_mse, (int, float)) and
                isinstance(winner_mse, (int, float)) else None),
            "generation_counter_classification": generation_classification(
                gen, published_generations, attempted_generations),
            "generation_snapshot_present": gen_snapshot is not None,
            "durable_commit_present": bool(gen is not None and gen in commit_gens),
            "published_generations_counter": published_generations,
            "attempted_generations_counter": attempted_generations,
        }
    repeated_exact_records = len(signatures) - len(set(signatures))
    return {
        "run_id": run_id,
        "task_id": score_task,
        "seed": seed,
        "training_score_normalization": "sqrt(training_mse) / max(1, sqrt(mean(training_y^2)))",
        "threshold": THRESHOLD,
        "observation_counts": {
            "trace_before_fit": sum(o["source"] == "trace_before" for o in observations),
            "trace_after_fit": sum(o["source"] == "trace_after" for o in observations),
            "snapshot_candidates": sum(o["source"] == "snapshot_candidate" for o in observations),
            "snapshot_leaders": sum(o["source"] == "snapshot_leader" for o in observations),
            "total": len(observations), "finite": len(finite), "missing_or_nonfinite": missing,
            "qualifying_at_1e_3": len(hit_indices), "symbolic_whole_law_qualifying": len(symbolic_hit_indices),
            "qualifying_union": len(qualifying), "equation_observations": equation_observations,
            "unique_equations": unique_equation_count,
            "repeated_equation_observations": equation_observations - unique_equation_count,
            "repeated_identical_source_score_records": repeated_exact_records,
        },
        "minimum_finite_training_nrmse": min((o["training_nrmse"] for o in finite), default=None),
        "qualifying_observations": [
            {"source": observations[i]["source"], "equation": observations[i]["equation"],
             "training_mse": observations[i]["training_mse"], "training_nrmse": observations[i]["training_nrmse"],
             "whole_law_status": by_equation.get(observations[i]["equation"], {}).get("status", "not_checked")}
            for i in qualifying
        ],
        "whole_law_matches": whole_matches,
        "whole_law_scan": {
            "unique_equations_scanned": len(unique_equations),
            "source_subtrees_scanned_with_all_five_variables": sum(
                by_equation[equation]["potential_subtrees"] for equation in unique_equations),
            "matched_observation_count": len(whole_matches),
            "direct_equations_missing_required_variables": sum(
                1 for eq in unique_equations if not {f"x{i}" for i in range(5)} <=
                {n.id for n in ast.walk(ast.parse(eq.replace("^", "**"), mode="eval")) if isinstance(n, ast.Name)}),
            "direct_equations_with_counterexample": sum(
                1 for eq in unique_equations if by_equation[eq]["disproved_comparisons"] and
                {f"x{i}" for i in range(5)} <=
                {n.id for n in ast.walk(ast.parse(eq.replace("^", "**"), mode="eval")) if isinstance(n, ast.Name)}),
            "direct_equations_unresolved": sum(value["unresolved_comparisons"] for value in by_equation.values()),
            "unresolved_subtree_comparisons": sum(value["unresolved_subtree_comparisons"] for value in by_equation.values()),
            "disproved_subtree_comparisons": sum(value["disproved_subtree_comparisons"] for value in by_equation.values()),
        },
        "selected_winner_whole_law_check": {
            "status": winner_status,
            "source_divisor_validity": "uncertain" if winner_uncertain_divisor else "valid",
            "counterexample": witness,
        },
        "requested_trace_checkpoint": key_trace_record,
        "snapshot_coverage": coverage,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    package = args.package_dir.resolve()
    scorer = load_scorer()
    whole_law_check = make_whole_law_checker(scorer)
    runs = [screen_run(package, f"{task}-{seed}", scorer, whole_law_check)
            for task in TASKS for seed in SEEDS]
    output = {
        "screen": "frozen lost-candidate screen; every saved observation counted, including repetitions",
        "training_score_normalization": "sqrt(training_mse) / max(1, sqrt(mean(training_y^2)))",
        "qualifying_rule": "training NRMSE <= 1e-3 or verified whole-law symbolic match with source divisors valid",
        "runs": runs,
        "aggregate": {
            "finite_observations": sum(r["observation_counts"]["finite"] for r in runs),
            "missing_or_nonfinite_observations": sum(r["observation_counts"]["missing_or_nonfinite"] for r in runs),
            "total_observations": sum(r["observation_counts"]["total"] for r in runs),
            "numerical_hits_at_1e_3": sum(r["observation_counts"]["qualifying_at_1e_3"] for r in runs),
            "verified_whole_law_observations": sum(r["observation_counts"]["symbolic_whole_law_qualifying"] for r in runs),
            "qualifying_observations": sum(r["observation_counts"]["qualifying_union"] for r in runs),
            "repeated_equation_observations": sum(r["observation_counts"]["repeated_equation_observations"] for r in runs),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
