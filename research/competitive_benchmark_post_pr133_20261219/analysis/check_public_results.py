"""Recompute the reported counts and descriptive diagnostics from public rows.

This reads only the sanitized CSV files. It cannot authenticate private receipts
or recompute predictions on held-out data. No frozen result is rewritten.
"""
import ast
import csv
import math
from pathlib import Path
from statistics import median

RESULTS = Path(__file__).resolve().parent / "results"
CONFIGS = ("A", "B", "C", "PySR", "PyOperon")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(name):
    with (RESULTS / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def recovered(row, nrmse_limit=1e-6):
    if row["heldout_status"] != "scored":
        return False
    if row["task_family"] == "recent":
        return float(row["heldout_mse"]) <= 1e-4
    require(row["task_family"] in {"historical", "feynman"}, row["task_family"])
    return float(row["normalized_rmse"]) <= nrmse_limit


def size(node, signed_literal=False):
    """Count the expression tree without evaluating or simplifying it."""
    if isinstance(node, (ast.Name, ast.Constant)):
        return 1, 1
    if isinstance(node, ast.UnaryOp):
        if (signed_literal and isinstance(node.op, (ast.UAdd, ast.USub))
                and isinstance(node.operand, ast.Constant)
                and type(node.operand.value) in (float, int)):
            return 1, 1
        children = [node.operand]
    elif isinstance(node, ast.BinOp):
        children = [node.left, node.right]
    elif isinstance(node, ast.Call) and len(node.args) == 1:
        children = node.args
    else:
        raise ValueError("unexpected expression syntax")
    counts, depths = zip(*(size(child, signed_literal) for child in children))
    return 1 + sum(counts), 1 + max(depths)


def main():
    rows = read("per-run-results.csv")
    require(len(rows) == 255, "incomplete matrix")
    for field in ("run_id", "receipt_sha256", "candidate_output_sha256"):
        require(len({r[field] for r in rows if r[field]}) == 255, field)
    paired = {c: {} for c in CONFIGS}
    invalid, within = 0, 0
    for row in rows:
        key = row["task"], row["seed"]
        group = paired[row["configuration"]]
        require(key not in group, key)
        group[key] = row
        require(str(recovered(row)) == row["primary_recovery"], row["run_id"])
        cpu = float(row["process_tree_cpu_seconds"])
        require(math.isfinite(cpu) and cpu > 0, row["run_id"])
        tree = ast.parse(row["expression"].replace("^", "**"), mode="eval").body
        require(size(tree) == (int(row["nodes"]), int(row["depth"])), row["run_id"])
        if row["verification_status"] == "invalid_export":
            invalid += 1
            require(int(row["nodes"]) > 25 or int(row["depth"]) > 8, row["run_id"])
            nodes, depth = size(tree, True)
            within += int(nodes <= 25 and depth <= 8)

    keys = paired["A"].keys()
    require(len(keys) == 51 and len({task for task, _ in keys}) == 15, "matrix shape")
    cards = read("scorecard.csv")
    expected = {(c, task) for c in CONFIGS for task, _ in keys}
    require(len(cards) == len(expected), "scorecard length")
    for card in cards:
        c, task = card["configuration"], card["task"]
        expected.remove((c, task))
        subset = [r for (t, _), r in paired[c].items() if t == task]
        scored = sum(r["heldout_status"] == "scored" for r in subset)
        require(len(subset) == int(card["scheduled"]), (c, task, "scheduled"))
        require(scored == int(card["scored"]), (c, task, "scored"))
        require(sum(map(recovered, subset)) == int(card["primary_recoveries"]),
                (c, task, "recoveries"))
        cpu = math.fsum(float(r["process_tree_cpu_seconds"]) for r in subset)
        require(math.isclose(cpu, float(card["total_process_tree_cpu_seconds"]), rel_tol=1e-12),
                (c, task, "CPU"))

    for c, group in paired.items():
        require(group.keys() == keys, c)
        wins = sum(recovered(group[k]) and not recovered(paired["A"][k]) for k in keys)
        losses = sum(not recovered(group[k]) and recovered(paired["A"][k]) for k in keys)
        n = wins + losses
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)
        runs = list(group.values())
        print(c, "recoveries", sum(map(recovered, runs)), "scored",
              sum(r["heldout_status"] == "scored" for r in runs),
              "CPU", round(math.fsum(float(r["process_tree_cpu_seconds"]) for r in runs), 6),
              "W/L/T vs A", wins, losses, 51 - n, "p", p,
              "sensitivity only at NRMSE 1e-4", sum(recovered(r, 1e-4) for r in runs))

    active, fallback, ratios = 0, 0, []
    for key in keys:
        b, c = paired["B"][key], paired["C"][key]
        if c["initializer_status"] == "success":
            active += 1
            require(c["task_family"] == "historical" and c["constructed_expressions"] == "2", key)
            if b["heldout_status"] == c["heldout_status"] == "scored":
                ratios.append(float(c["heldout_mse"]) / float(b["heldout_mse"]))
        else:
            fallback += 1
            require(c["initializer_status"] == "resource_limit" and c["constructed_expressions"] == "0", key)
            require(all(b[f] == c[f] for f in ("expression", "candidate_evaluations",
                    "published_generations", "training_mse", "heldout_mse", "heldout_status")), key)
    require((active, fallback, len(ratios)) == (15, 36, 13), "initializer pair counts")
    require(all(r < 1 for r in ratios), "paired error comparison")
    require(invalid == within == 29, "signed literal recount")
    print("C active", active, "fallback identical on checked fields", fallback,
          "lower paired MSE", sum(r < 1 for r in ratios), "of", len(ratios),
          "median C/B MSE ratio", median(ratios))
    print("Invalid exports within size limits counting signed literals once", within, "of", invalid)


if __name__ == "__main__":
    main()
