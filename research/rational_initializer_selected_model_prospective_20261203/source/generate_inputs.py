#!/usr/bin/env python3
"""Generate the frozen new prospective tasks (data only; no model fitting)."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def target(task: str, x: float) -> float:
    if task == "A":
        return (0.71 - 0.23*x + 0.17*x*x) / (1.65 + 0.28*x - 0.11*x*x)
    if task == "B":
        return ((0.42 + 0.13*x - 0.07*x*x) / (1.8 + 0.18*x + 0.12*x*x)
                + 0.29*math.sin(1.35*x + 0.2))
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
              [-1.0 + 2.0*i/30.0 for i in range(31)], task)
        write(ROOT / "inputs" / f"task-{task}-heldout.csv",
              [-1.0 + 2.0*(i+0.5)/32.0 for i in range(32)], task)

if __name__ == "__main__":
    main()
