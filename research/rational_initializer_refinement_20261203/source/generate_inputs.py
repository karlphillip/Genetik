#!/usr/bin/env python3
"""Generate the published #96 rational fixtures and disjoint grids only."""
import csv
import math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def target(task: str, x: float) -> float:
    rational = (0.8 - 0.3*x + 0.2*x*x) / (1.0 + 0.25*x)
    if task == "A":
        return rational
    if task == "B":
        return rational + 0.2 * math.sin(2.0*x)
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
if __name__ == "__main__": main()
