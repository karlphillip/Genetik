#!/usr/bin/env python3
"""One single-core PySR search; receives training inputs only."""
import argparse
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from runtime_contract import framework_seed

import numpy as np
import pandas as pd

parser = argparse.ArgumentParser()
parser.add_argument("--run-id", required=True)
parser.add_argument("--task", required=True)
parser.add_argument("--seed", required=True, type=int)
parser.add_argument("--train", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--seconds", required=True, type=int)
parser.add_argument("--grammar-family", required=True, choices=("historical", "recent", "feynman"))
args = parser.parse_args()

start = time.monotonic()
launch_epoch_ns = time.time_ns()
data = pd.read_csv(args.train)
X = data.drop(columns=["y"])
y = data["y"].to_numpy(dtype=np.float64)
import_start = time.monotonic()
from pysr import PySRRegressor
import_seconds = time.monotonic() - import_start

args.output.mkdir(parents=True, exist_ok=True)
model = PySRRegressor(
    binary_operators=["+", "-", "*", "/"],
    unary_operators=(
        ["sin"] if args.grammar_family in ("historical", "feynman")
        else ["sin", "cos", "exp", "log", "sqrt"]
    ),
    populations=1, population_size=64, niterations=1_000_000,
    maxsize=25, maxdepth=8, warmup_maxsize_by=0.0,
    timeout_in_seconds=args.seconds, elementwise_loss="L2DistLoss()",
    loss_scale="linear", should_optimize_constants=True,
    optimizer_algorithm="BFGS", optimizer_nrestarts=2,
    optimizer_f_calls_limit=10_000, optimize_probability=0.14,
    parsimony=0.0, precision=64, random_state=framework_seed(args.seed),
    parallelism="serial", deterministic=True, run_id=args.run_id,
    output_directory=str(args.output), temp_equation_file=False,
    delete_tempfiles=False, verbosity=0, progress=False,
)
fit_start = time.monotonic()
model.fit(X, y)
fit_seconds = time.monotonic() - fit_start
equations = model.equations_.copy()
equations["_text"] = equations.equation.map(str)
winner = equations.sort_values(["loss", "complexity", "_text"], kind="mergesort").iloc[0]
expression = str(winner.equation)
predictions = None
prediction_error = None
try:
    predictions = np.asarray(model.predict(X, index=int(winner.name)), dtype=np.float64).tolist()
except Exception as error:  # deadline capture below can still use the durable HOF.
    prediction_error = f"{type(error).__name__}: {error}"

record = {
    "run_id": args.run_id, "framework": "PySR", "framework_version": "2.7.2",
    "symbolic_regression_julia_version": "2.7.2", "julia_version": "1.10.3",
    "task": args.task, "seed": args.seed,
    "framework_seed": framework_seed(args.seed),
    "framework_seed_mapping": "protocol_seed modulo 2**32",
    "expression": expression,
    "selected_expression": expression,
    "selected_hall_of_fame_index": int(winner.name),
    "selected_hall_of_fame_row": {"index": int(winner.name), "equation": expression,
                                  "loss": float(winner.loss),
                                  "complexity": int(winner.complexity)},
    "training_mse_native": float(winner.loss), "complexity": int(winner.complexity),
    "candidate_count": int(len(equations)), "candidate_count_status": "HOF rows, not evaluations",
    "native_evaluation_counter": None, "native_counter_status": "not exposed by PySR",
    "native_training_predictions": predictions,
    "native_prediction_error": prediction_error,
    "import_startup_seconds": import_seconds,
    "search_and_fit_seconds": fit_seconds,
    "process_elapsed_seconds": time.monotonic() - start,
    "selection": "training HOF loss, then complexity, then equation text",
    "export_capture": "native return; separate frozen capture handles timeout HOF files",
}
payload = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode()
fd, temp_name = tempfile.mkstemp(prefix=".native-export-", dir=args.output)
with os.fdopen(fd, "wb") as stream:
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())
os.replace(temp_name, args.output / "native-export.json")
directory_fd = os.open(args.output, os.O_RDONLY)
os.fsync(directory_fd)
os.close(directory_fd)
(args.output / "native-export.sha256").write_text(
    hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")
print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)
