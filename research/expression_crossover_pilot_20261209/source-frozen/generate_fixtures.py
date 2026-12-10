#!/usr/bin/env python3
"""Deterministically emit the frozen crossover pilot train/held-out CSVs."""
import csv
import hashlib
import math
import random
from pathlib import Path

TASKS = {
    "t01": (2, lambda x: x[0] + 2.0 * x[1]),
    "t02": (3, lambda x: x[0] * x[1] + x[2]),
    "t03": (3, lambda x: (x[0] - x[1]) * x[2]),
    "t04": (4, lambda x: x[0] * x[1] + x[2] * x[3]),
    "t05": (4, lambda x: (x[0] + x[1]) * (x[2] - x[3])),
    "t06": (4, lambda x: x[0] * x[1] * x[2] + x[3]),
}
ROOT = Path(__file__).resolve().parent / "fixtures"


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for task_index, (task, (dimensions, target)) in enumerate(TASKS.items()):
        rng = random.Random(202612100 + task_index)
        tuples = set()
        rows = []
        while len(rows) < 2560:
            inputs = tuple(rng.uniform(-2.0, 2.0) for _ in range(5))
            if inputs in tuples:
                continue
            tuples.add(inputs)
            y = target(inputs[:dimensions])
            rows.append((*inputs, y))
        for split, selection in (("train", rows[:512]), ("heldout", rows[512:])):
            path = ROOT / f"{task}-{split}.csv"
            with path.open("w", newline="", encoding="ascii") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow([*(f"x{i}" for i in range(5)), "y"])
                writer.writerows([[format(v, ".17g") for v in row] for row in selection])
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest.append(f"{digest}  fixtures/{path.name}")
    (ROOT.parent / "FIXTURES.SHA256").write_text("\n".join(manifest) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
