#!/usr/bin/env python3
"""Target-only deterministic data generator; never imported by the search runner."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def target_a(x):
    return (1.0 + 0.6*x) / (2.0 + 0.4*x)

def target_b(x):
    return math.sin(1.2*x) + (1.0 + 0.6*x) / (2.0 + 0.4*x*x)

def emit(task, split, xs, fn):
    path = ROOT / "inputs" / f"{task}-{split}.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("x0", "y"))
        for x in xs:
            writer.writerow((format(x, ".17g"), format(fn(x), ".17g")))

train = [-1.0 + 2.0*(i + 0.25)/20.0 for i in range(20)]
held = [-1.0 + 2.0*(i + 0.75)/20.0 for i in range(20)]
for task, fn in (("task_A", target_a), ("task_B", target_b)):
    emit(task, "training", train, fn)
    emit(task, "assessment", held, fn)
