#!/usr/bin/env python3
"""Create the deterministic non-target fixture for the bounded synthetic rehearsal."""
import argparse
import csv
import math
from pathlib import Path


def row(index):
    x = [(((index * (j + 3) + 19 * j) % 521) - 260) / 80.0 for j in range(5)]
    y = 0.37 * x[0] - 0.23 * x[1] * x[2] + math.sin(x[3]) + 0.11 * x[4]
    return [*x, y]


def write(path, indexes):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite synthetic fixture: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow([*(f"x{i}" for i in range(5)), "y"])
        writer.writerows(row(index) for index in indexes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parents[1] / "inputs")
    args = parser.parse_args()
    write(args.directory / "synthetic-train.csv", range(512))
    write(args.directory / "synthetic-assessment.csv", range(1024, 1280))


if __name__ == "__main__":
    main()
