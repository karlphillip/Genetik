#!/usr/bin/env python3
"""One single-core PyOperon search; receives training inputs only."""
import argparse
import json
import re
import time
from pathlib import Path
from runtime_contract import framework_seed

import numpy as np
import pandas as pd
from independent_eval import evaluate as independent_evaluate

parser = argparse.ArgumentParser()
parser.add_argument("--run-id", required=True)
parser.add_argument("--task", required=True)
parser.add_argument("--seed", required=True, type=int)
parser.add_argument("--train", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--seconds", required=True, type=int)
parser.add_argument("--grammar", required=True)
parser.add_argument("--grammar-family", required=True,
                    choices=("historical", "recent", "feynman"))
args = parser.parse_args()

start = time.monotonic()
data = pd.read_csv(args.train)
X = data.drop(columns=["y"])
y = data["y"].to_numpy(dtype=np.float64)
import_start = time.monotonic()
import pyoperon.sklearn as operon_sklearn
from pyoperon.sklearn import SymbolicRegressor
import_seconds = time.monotonic() - import_start

# Scale and intercept are disabled. Upstream overwrites these unused statistics
# with (1, 0), so this compatibility shim avoids work that cannot affect models.
def unused_scale_intercept(left, right):
    del left, right
    return (1.0, 0.0)

operon_sklearn.op.FitLeastSquares = unused_scale_intercept
symbols = args.grammar + ",constant,variable"
model = SymbolicRegressor(
    allowed_symbols=symbols,
    population_size=128, pool_size=128, generations=1_000_000,
    max_evaluations=1_000_000_000, max_time=args.seconds,
    max_length=25, max_depth=8,
    initialization_max_length=10, initialization_max_depth=5,
    objectives=["c2"], model_selection_criterion="mean_squared_error",
    add_model_scale_term=False, add_model_intercept_term=False,
    optimizer="lm", optimizer_iterations=10,
    local_search_probability=1.0, lamarckian_probability=1.0,
    n_threads=1, random_state=framework_seed(args.seed),
)
fit_start = time.monotonic()
model.fit(X, y)
fit_seconds = time.monotonic() - fit_start
if not model.pareto_front_:
    raise RuntimeError("no model returned by the PyOperon Pareto front")
eligible = []
rejections = {}
candidate_trees = [row["tree"] for row in model.pareto_front_]
candidate_trees.extend(individual.Genotype for individual in model.individuals_)
for tree in candidate_trees:
    raw = model.get_model_string(tree, precision=17)
    text = re.sub(r"\bX([1-9][0-9]*)\b", lambda match: f"x{int(match.group(1))-1}", raw)
    try:
        from independent_eval import complexity, validate_expression
        validate_expression(text, args.grammar_family)
        nodes, depth, _ = complexity(text)
        if nodes > 25 or depth > 8:
            rejections["export_complexity_limit"] = rejections.get("export_complexity_limit", 0) + 1
            continue
        predictions = independent_evaluate(text, X.to_numpy(dtype=np.float64))
        mse = float(np.mean(np.square(predictions-y)))
        if not np.isfinite(mse):
            raise ValueError("nonfinite independent training MSE")
        eligible.append((mse, nodes, text,
                         {"tree": tree, "mean_squared_error": mse, "length": nodes},
                         raw, predictions))
    except Exception:
        rejections["invalid_or_unsupported_export"] = rejections.get("invalid_or_unsupported_export", 0) + 1
if not eligible:
    raise RuntimeError(f"no independently valid Pareto candidate under limits; rejected={rejections}")
_, exported_nodes, expression, winner, raw_expression, exported_predictions = min(
    eligible, key=lambda row: (row[0], row[1], row[2]))

# Native predictions are retained on training rows for exact export-parity checks.
matrix = np.asfortranarray(np.column_stack((X.to_numpy(dtype=np.float64), y)))
dataset = operon_sklearn.op.Dataset(matrix)
native_predictions = np.asarray(
    operon_sklearn.op.Evaluate(operon_sklearn.op.DispatchTable(), winner["tree"], dataset,
                               operon_sklearn.op.Range(0, dataset.Rows)), dtype=np.float64)
try:
    parity_abs = np.abs(native_predictions - exported_predictions)
    parity_limit = 2e-7 + 2e-7 * np.abs(native_predictions)
    parity = {
        "status": "match" if np.all(parity_abs <= parity_limit) else "inconsistent",
        "rows": int(len(parity_abs)),
        "mismatches": int(np.count_nonzero(parity_abs > parity_limit)),
        "max_abs_difference": float(np.max(parity_abs)) if len(parity_abs) else 0.0,
        "absolute_tolerance": 2e-7, "relative_tolerance": 2e-7,
    }
except Exception as error:
    parity = {"status": "unverifiable", "rows": int(len(native_predictions)),
              "mismatches": None, "failure": f"{type(error).__name__}: {error}"}
record = {
    "run_id": args.run_id, "framework": "PyOperon", "framework_version": "0.6.2",
    "operon_core_commit": "fad10f087c592812b1a9ecfabce669f37bf459f7",
    "task": args.task, "seed": args.seed,
    "framework_seed": framework_seed(args.seed),
    "framework_seed_mapping": "protocol_seed modulo 2**32",
    "expression": expression,
    "raw_expression": raw_expression,
    "independent_export_mse": float(np.mean(np.square(exported_predictions-y))),
    "independent_export_nodes": exported_nodes,
    "export_filter_rejections": rejections,
    "training_mse_native": float(winner["mean_squared_error"]),
    "complexity_native": int(winner["length"]),
    "native_candidate_evaluations": int(model.stats_["evaluation_count"]),
    "native_generations": int(model.stats_["generations"]),
    "native_residual_evaluations": int(model.stats_["residual_evaluations"]),
    "native_jacobian_evaluations": int(model.stats_["jacobian_evaluations"]),
    "native_training_predictions": native_predictions.tolist(),
    "independent_export_parity": parity,
    "import_startup_seconds": import_seconds,
    "search_and_fit_seconds": fit_seconds,
    "process_elapsed_seconds": time.monotonic() - start,
    "operator_symbols": symbols,
    "candidate_pool": "best reported model plus final public API population",
    "selection": "independent training MSE, then exported node count, then expression text among grammar/limit-valid final population candidates",
}
print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)
