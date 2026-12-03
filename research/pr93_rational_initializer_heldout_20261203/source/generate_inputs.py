#!/usr/bin/env python3
"""Generate the frozen training and held-out rows for this study."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def target(task: str, x: float) -> float:
    if task == "A":
        return (0.7 - 0.3 * x + 0.2 * x * x) / (1.4 + 0.25 * x + 0.15 * x * x)
    if task == "B":
        return (0.45 + 0.35 * x) / (1.35 + 0.2 * x * x) + 0.55 * math.sin(1.6 * x)
    if task == "synthetic":
        return (0.32 + 0.41 * x + 0.09 * x * x) / (1.7 + 0.13 * x + 0.07 * x * x) + 0.11 * math.sin(0.9 * x)
    raise ValueError(task)


def write(path: Path, xs: list[float], task: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["x0", "y"])
        for x in xs:
            writer.writerow([format(x, ".17g"), format(target(task, x), ".17g")])


def main() -> None:
    for task in ("A", "B"):
        write(ROOT / "inputs" / f"task-{task}-training.csv",
              [-1.0 + 2.0 * i / 30.0 for i in range(31)], task)
        write(ROOT / "inputs" / f"task-{task}-heldout.csv",
              [-1.0 + 2.0 * (i + 0.5) / 32.0 for i in range(32)], task)
    write(ROOT / "rehearsal" / "synthetic-training.csv",
          [-1.0 + 2.0 * i / 30.0 for i in range(31)], "synthetic")
    write(ROOT / "rehearsal" / "synthetic-heldout.csv",
          [-1.0 + 2.0 * (i + 0.5) / 16.0 for i in range(16)], "synthetic")


if __name__ == "__main__":
    main()
