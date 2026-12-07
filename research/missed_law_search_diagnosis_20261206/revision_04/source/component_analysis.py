#!/usr/bin/env python3
"""Reanalyze only the six archived captures with divisor-safe components."""
import ast
import importlib.util
import json
from functools import lru_cache
from pathlib import Path

import sympy as sp

ROOT = Path(__file__).resolve().parents[4]
CAPTURES = ROOT / "research/missed_law_search_diagnosis_20261206/revision_03/outputs/target-captures"
OUT = Path(__file__).resolve().parents[1] / "outputs/component-results.json"
DOMAIN_TASK = {"I.13.12": "feynman_I_13_12", "I.12.11": "feynman_I_12_11"}
X = sp.symbols("x0:5")
SCORE = ROOT / "research/pmlb_external_discovery_20261206/source/score_frozen_results.py"
_score_spec = importlib.util.spec_from_file_location("frozen_score_for_component", SCORE)
_score = importlib.util.module_from_spec(_score_spec)
_score_spec.loader.exec_module(_score)


def parse(text):
    return ast.parse(text.replace("^", "**"), mode="eval")


def expr(node):
    if isinstance(node, ast.Expression):
        return expr(node.body)
    if isinstance(node, ast.Name) and node.id in {f"x{i}" for i in range(5)}:
        return X[int(node.id[1:])]
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return sp.Rational(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = expr(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp):
        a, b = expr(node.left), expr(node.right)
        ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b,
               ast.Mult: lambda: a * b, ast.Div: lambda: a / b}
        if type(node.op) in ops:
            return ops[type(node.op)]()
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin" and len(node.args) == 1:
        return sp.sin(expr(node.args[0]))
    raise ValueError(f"unsupported subtree: {ast.dump(node)}")


def divisor_check(node):
    """Check every original division denominator on the frozen [1,5]^5 box."""
    task = "feynman_I_13_12"
    reasons = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Div):
            try:
                lo, hi, uncertain = _score.interval(sub.right, task)
                if uncertain or lo <= 0 <= hi:
                    reasons.append({"denominator": ast.unparse(sub.right), "range": [lo, hi], "uncertain": uncertain})
            except Exception as e:
                reasons.append({"denominator": ast.unparse(sub.right), "error": str(e)})
    return not reasons, reasons


def simplify(value, trig=False):
    value = sp.cancel(sp.together(value))
    return sp.trigsimp(value) if trig else value


def component_targets(law):
    if law == "I.13.12":
        return {
            "prefactor_x4_x0_x1": X[4] * X[0] * X[1],
            "reciprocal_x3": 1 / X[3],
            "reciprocal_x2": 1 / X[2],
            "ordered_inverse_difference": 1 / X[3] - 1 / X[2],
        }
    return {
        "outer_x0": X[0],
        "x1": X[1],
        "sin_x4": sp.sin(X[4]),
        "product_x2_x3_sin_x4": X[2] * X[3] * sp.sin(X[4]),
        "sum_x1_plus_product": X[1] + X[2] * X[3] * sp.sin(X[4]),
    }


def loose_shapes(root, law):
    """AST-shape evidence only; never promoted to an exact component match."""
    nodes = list(ast.walk(root))
    out = []
    def is_name(node, name): return isinstance(node, ast.Name) and node.id == name
    def is_sin_x4(node):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin"
                and len(node.args) == 1 and is_name(node.args[0], "x4"))
    def mul_leaves(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            return mul_leaves(node.left) + mul_leaves(node.right)
        return [node]
    if law == "I.13.12":
        for n in nodes:
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Sub):
                if any(isinstance(q, ast.BinOp) and isinstance(q.op, ast.Div) and isinstance(q.left, ast.Constant) and q.left.value == 1 and isinstance(q.right, ast.Name) and q.right.id in {"x2", "x3"} for q in (n.left, n.right)):
                    out.append("inverse_difference_shape")
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mult):
                factors = [q.id for q in ast.walk(n) if isinstance(q, ast.Name)]
                if all(v in factors for v in ("x4", "x0", "x1")):
                    out.append("prefactor_factors_with_possible_extras")
        for n in nodes:
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Name) and n.right.id in {"x2", "x3"}:
                out.append("reciprocal_denominator_shape")
    else:
        for n in nodes:
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mult):
                if ((is_name(n.left,"x0") and isinstance(n.right,ast.BinOp) and isinstance(n.right.op,ast.Add)) or
                    (is_name(n.right,"x0") and isinstance(n.left,ast.BinOp) and isinstance(n.left.op,ast.Add))):
                    out.append("x0_times_additive_body_shape")
                leaves=mul_leaves(n)
                if (any(is_name(q,"x2") for q in leaves) and any(is_name(q,"x3") for q in leaves)
                        and any(is_sin_x4(q) for q in leaves)):
                    out.append("x2_x3_sin_x4_product_shape_with_possible_extra_factors")
    return sorted(set(out))


@lru_cache(maxsize=60000)
def match_expression(text, law):
    root = parse(text)
    targets = component_targets(law)
    matched, supports, all_subtree_matches = [], {}, []
    metadata = {}
    def meta(node):
        children = [meta(c) for c in ast.iter_child_nodes(node)]
        names = set().union(*(c[0] for c in children)) if children else set()
        if isinstance(node, ast.Name) and node.id.startswith("x"):
            names.add(node.id)
        ops = set().union(*(c[2] for c in children)) if children else set()
        if isinstance(node, ast.BinOp): ops.add(type(node.op))
        calls = set().union(*(c[3] for c in children)) if children else set()
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name): calls.add(node.func.id)
        size = 1 + sum(c[1] for c in children)
        metadata[id(node)] = (names, size, ops, calls)
        return metadata[id(node)]
    meta(root)

    def possible(node, name):
        names, size, ops, calls = metadata[id(node)]
        if law == "I.13.12":
            if name == "prefactor_x4_x0_x1": return names == {"x4", "x0", "x1"} and size <= 10 and ops <= {ast.Mult}
            if name == "reciprocal_x3": return "x3" in names and names <= {"x2", "x3"} and size <= 16 and ast.Div in ops
            if name == "reciprocal_x2": return "x2" in names and names <= {"x2", "x3"} and size <= 16 and ast.Div in ops
            if name == "ordered_inverse_difference": return names <= {"x2", "x3"} and names == {"x2", "x3"} and size <= 17 and ast.Div in ops and (ast.Sub in ops or ast.Add in ops)
        else:
            if name == "outer_x0": return isinstance(node, ast.Name) and node.id == "x0"
            if name == "x1": return isinstance(node, ast.Name) and node.id == "x1"
            if name == "sin_x4": return "sin" in calls and names <= {"x4"} and names == {"x4"} and size <= 8
            if name == "product_x2_x3_sin_x4": return names == {"x2", "x3", "x4"} and "sin" in calls and ast.Mult in ops and size <= 14
            if name == "sum_x1_plus_product": return names == {"x1", "x2", "x3", "x4"} and "sin" in calls and ast.Add in ops and size <= 20
        return False

    for node in ast.walk(root):
        for name, target in targets.items():
            if not possible(node, name):
                continue
            try:
                value = expr(node)
                equal = value == target
                if not equal:
                    # Treat sin terms as symbolic atoms here. Rational
                    # cancellation handles algebraic rearrangement without
                    # asking general trig simplification to expand identities.
                    equal = sp.cancel(sp.together(value - target)) == 0
            except Exception:
                equal = False
            if equal:
                safe, reasons = divisor_check(node)
                all_subtree_matches.append({"component": name, "subtree": ast.unparse(node),
                                            "source_divisors": "valid" if safe else "invalid_or_uncertain",
                                            "divisor_details": reasons})
                if safe:
                    matched.append(name)
                    supports.setdefault(name, ast.unparse(node))
    return {"exact_components": sorted(set(matched)), "exact_support_subtrees": supports,
            "unsafe_simplified_component_subtrees": all_subtree_matches,
            "loose_structural_shapes": loose_shapes(root, law)}


def observations(folder, law):
    rows = []
    for line in (folder / "trace.jsonl").read_text().splitlines():
        row = json.loads(line)
        for phase_rank, phase in enumerate(("before", "after")):
            rows.append({"elapsed_seconds": row["elapsed_seconds"], "kind": "trace_" + phase,
                         "phase_rank": phase_rank, "sequence": row["sequence"],
                         "generation": row.get("generation"), "equation": row.get(phase + "_equation"),
                         "training_mse": row.get(phase + "_training_mse"), "status": row.get(phase + "_status")})
    for row in map(json.loads, (folder / "snapshots.jsonl").read_text().splitlines()):
        for index, candidate in enumerate(row.get("candidates", [])):
            rows.append({"elapsed_seconds": row["elapsed_seconds"], "kind": "snapshot_candidate",
                         "phase_rank": 2, "sequence": None, "generation": row["generation"],
                         "candidate_index": index, "equation": candidate.get("equation"),
                         "training_mse": candidate.get("training_mse"), "status": candidate.get("fitness_status")})
        rows.append({"elapsed_seconds": row["elapsed_seconds"], "kind": "snapshot_leader",
                     "phase_rank": 3, "sequence": None, "generation": row["generation"],
                     "candidate_index": -1, "equation": row.get("best_equation"),
                     "training_mse": row.get("best_training_mse"), "status": "snapshot_leader"})
    # Equal-time order: trace-before, trace-after, snapshot candidates, then
    # snapshot leader; within each class use sequence/generation/index.
    return sort_observations(rows)


def sort_observations(rows):
    """Recorded elapsed time, then trace before/after, snapshots, sequence/generation/index."""
    return sorted(rows, key=lambda r: (r["elapsed_seconds"], r["phase_rank"],
                                       r["sequence"] if r["sequence"] is not None else -1,
                                       r.get("generation", -1), r.get("candidate_index", -1)))


def main():
    result = {"method": {"exact": "simplified symbolic equality of an observed subtree, admitted only when all divisions in that original subtree have denominator intervals excluding zero on [1,5]^5",
                         "ordering": "elapsed_seconds ascending; ties trace_before, trace_after, snapshot_candidate, snapshot_leader; then sequence, generation, candidate index",
                         "loose_shapes": "separately labeled AST structure; never counted as exact"}, "runs": []}
    previous_path = ROOT / "research/missed_law_search_diagnosis_20261206/revision_03/outputs/corrected-analysis.json"
    previous = {r["run_id"]: r for r in json.loads(previous_path.read_text())["runs"]}
    for law, task in DOMAIN_TASK.items():
        for seed in (202612061, 202612062, 202612063):
            rid = f"feynman_{law.replace('.', '_')}-{seed}"
            folder = CAPTURES / rid
            timeline = observations(folder, law)
            first = {}
            loose_first = {}
            unsafe_matches = []
            cooccurrence = {}
            for obs in timeline:
                if not obs.get("equation"):
                    continue
                match = match_expression(obs["equation"], law)
                obs["matches"] = match
                for shape in match["loose_structural_shapes"]:
                    loose_first.setdefault(shape, obs)
                unsafe_matches.extend(x for x in match["unsafe_simplified_component_subtrees"]
                                      if x["source_divisors"] != "valid")
                if obs.get("status") not in (None, "valid", "snapshot_leader"):
                    continue
                for component in match["exact_components"]:
                    first.setdefault(component, obs)
                components = match["exact_components"]
                if len(components) >= 2:
                    key = "+".join(components)
                    cooccurrence.setdefault(key, obs)
            counts = {"observations": len(timeline), "valid_equations": sum(bool(o.get("equation")) and o.get("status") in (None,"valid","snapshot_leader") for o in timeline)}
            trace_sequences = [json.loads(s)["sequence"] for s in (folder / "trace.jsonl").read_text().splitlines()]
            generations = [json.loads(s)["generation"] for s in (folder / "snapshots.jsonl").read_text().splitlines()]
            old = previous[rid]
            result["runs"].append({"law": law, "task": task, "seed": seed, "run_id": rid,
                "components_appeared_anywhere": sorted(first),
                "earliest_support_by_component": {k: v for k,v in sorted(first.items())},
                "loose_structural_shapes_anywhere": sorted(loose_first),
                "earliest_support_by_loose_shape": {k:v for k,v in sorted(loose_first.items())},
                "symbolically_matching_subtrees_rejected_by_source_divisor_check": {
                    "count": len(unsafe_matches), "examples": unsafe_matches[:10]},
                "components_together_in_one_expression": list(cooccurrence.values()),
                "earliest_cooccurrence_by_exact_component_set": cooccurrence,
                "observations": counts,
                "accurate_candidate_count_at_frozen_1e-3_nRMSE_threshold": old["accurate_candidate_count"],
                "verified_whole_law_accurate_candidates": old["whole_law_verified_candidates"],
                "snapshot_leader_whole_law_comparison": old["snapshot_leader_symbolic_comparison"],
                "trace_dropped_records": "unknown (formal failed receipt has no terminal counter)",
                "trace_coverage": {"first_sequence": min(trace_sequences), "last_sequence": max(trace_sequences),
                                   "contiguous": trace_sequences == list(range(min(trace_sequences), max(trace_sequences)+1)),
                                   "tail_after_capture": "unknown; supervisor terminated before terminal counter"},
                "snapshot_coverage": {"first_generation": min(generations), "last_generation": max(generations),
                                      "contiguous": generations == list(range(min(generations), max(generations)+1)),
                                      "tail_after_capture": "unknown; supervisor terminated before terminal counter"}})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(OUT)


if __name__ == "__main__":
    main()
