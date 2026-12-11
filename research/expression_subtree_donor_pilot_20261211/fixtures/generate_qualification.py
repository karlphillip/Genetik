#!/usr/bin/env python3
"""Generate the fixed, nonconstant one-variable subtree-donor qualification data."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for name, values in (("qualification.csv", [-2.0 + .5 * i for i in range(9)]),
                     ("qualification-heldout.csv", [-1.75 + .5 * i for i in range(8)])):
    with (ROOT / name).open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["x0", "y"])
        for x in values:
            writer.writerow([format(x, ".17g"), format(x * x + 2.0 * x + 1.25, ".17g")])
