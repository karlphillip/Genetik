#!/usr/bin/env python3
"""Correct only the family label in completed selection records from schedule.tsv."""
import argparse
import csv
from pathlib import Path


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def correct(selection_path, schedule_path, out_path):
    selected = read(selection_path)
    schedule = read(schedule_path)
    mapping = {int(r["seed"]): "log_radical" if int(r["family"]) == 0 else "exp_product3"
               for r in schedule}
    if len(mapping) != len(schedule) or len({int(r["seed"]) for r in selected}) != len(selected):
        raise ValueError("duplicate seed in selection or frozen schedule")
    if set(mapping) != {int(r["seed"]) for r in selected}:
        raise ValueError("selection/schedule seed mismatch")
    for row in selected:
        row["family"] = mapping[int(row["seed"])]
    with out_path.open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=selected[0].keys(), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(selected)
    return selected


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("selection", type=Path)
    p.add_argument("schedule", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    correct(a.selection, a.schedule, a.output)
