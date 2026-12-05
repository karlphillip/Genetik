#!/usr/bin/env python3
"""Generate noiseless training and disjoint assessment inputs for the study."""
import argparse
import csv
import hashlib
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def values(task, x0, x1=None):
    if task in ("A", "synthetic_A"):
        if task == "synthetic_A":
            return 0.3 + 0.4*x0 + 0.2*x0*x0
        return 0.6 + 1.1 * x0 / (1.0 + 0.2 * x0) + 0.35 * math.sin(2.0 * x0 + 0.25)
    if task == "B":
        return 0.45 * x0 * x1 + 0.6 * math.sin(x0) + 0.25 * x1 * x1
    if task == "synthetic_B":
        return 0.3*x0*x1 + 0.2*math.sin(1.5*x0) + 0.1*x1*x1
    raise ValueError(f"unknown task {task}")


def write_rows(path, task, rows):
    fields = ["x0", "y"] if task in ("A", "synthetic_A") else ["x0", "x1", "y"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for coordinates in rows:
            x0 = coordinates[0]
            row = {"x0": format(x0, ".17g")}
            if task in ("B", "synthetic_B"):
                row["x1"] = format(coordinates[1], ".17g")
            row["y"] = format(values(task, *coordinates), ".17g")
            writer.writerow(row)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_rehearsal(destination):
    """Unrelated synthetic controls: quadratic and interaction-plus-sine."""
    destination.mkdir(parents=True, exist_ok=False)
    generated = {}
    for task in ("synthetic_A", "synthetic_B"):
        if task == "synthetic_A":
            training = [(-0.9 + 1.8*i/30,) for i in range(31)]
            heldout = [(-0.875 + 1.75*(i+0.5)/24,) for i in range(24)]
        else:
            training = [(-0.8 + 0.4*i, -0.75 + 0.5*j) for i in range(5) for j in range(5)]
            heldout = [(-0.84 + 1.68*(i+0.5)/6, -0.88 + 1.76*(j+0.5)/6)
                       for i in range(6) for j in range(6)]
        for role, coordinates in (("training", training), ("heldout", heldout)):
            path = destination / f"task-{task}-{role}.csv"
            write_rows(path, task, coordinates)
            generated[path.name] = {"sha256": sha(path), "rows": len(coordinates)}
    return generated


def generate_targets(destination):
    destination.mkdir(parents=True, exist_ok=False)
    generated = {}
    for task in ("A", "B"):
        if task == "A":
            training = [(-0.96 + 1.92 * i / 40,) for i in range(41)]
            heldout = [(-0.94 + 1.88 * (i + 0.5) / 32,) for i in range(32)]
        else:
            training = [(-0.9 + 0.3 * i, -0.84 + 0.28 * j)
                        for i in range(7) for j in range(7)]
            heldout = [(-0.91 + 1.82 * (i + 0.5) / 8,
                        -0.87 + 1.74 * (j + 0.5) / 8)
                       for i in range(8) for j in range(8)]
        if set(training) & set(heldout):
            raise RuntimeError(f"task {task} training and heldout designs overlap")
        for role, coordinates in (("training", training), ("heldout", heldout)):
            path = destination / f"task-{task}-{role}.csv"
            write_rows(path, task, coordinates)
            generated[path.name] = {"sha256": sha(path), "rows": len(coordinates)}
    return generated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("rehearsal", "targets"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or (ROOT / ("rehearsal/inputs" if args.mode == "rehearsal" else "inputs"))
    if args.mode == "rehearsal":
        result = generate_rehearsal(output)
    else:
        result = generate_targets(output)
    for name in sorted(result):
        print(name, result[name])


if __name__ == "__main__":
    main()
