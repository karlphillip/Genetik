#!/usr/bin/env python3
"""Recompute prior strategy overlap and training-only retrospective choice."""
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parent / "prior" / "results"

def load(name, target_workload):
    path = ROOT / name
    current = None
    rows = {}
    for line in path.open():
        fields = line.rstrip("\n").split("\t")
        if fields[0] == "DATASET":
            current = (fields[1], fields[2], fields[3])
        elif fields[0] == "SET" and current and int(fields[1]) == target_workload:
            rows[current] = {"train": float(fields[17]), "test": float(fields[18]),
                             "nodes": int(fields[19]), "expression": fields[33]}
    return rows

def summarize(label, rows):
    paired = []
    for (dataset, seed, arm), a in rows.items():
        if arm != "A": continue
        f = rows[(dataset, seed, "F")]
        good = lambda r: r["train"] <= 1e-4 and r["test"] <= 1e-4
        selected = min((a, f), key=lambda r: (r["train"], r["nodes"], r["expression"]))
        paired.append((dataset, good(a), good(f), good(selected)))
    both = sum(a and f for _, a, f, _ in paired)
    a_only = sum(a and not f for _, a, f, _ in paired)
    f_only = sum(f and not a for _, a, f, _ in paired)
    neither = sum(not a and not f for _, a, f, _ in paired)
    either = sum(a or f for _, a, f, _ in paired)
    selected = sum(s for *_, s in paired)
    print(f"{label}: n={len(paired)} both={both} ordinary_only={a_only} constructor_only={f_only} neither={neither} union={either} training_selected_union={selected}")

def fixed_grid():
    path = ROOT / "confirm-cpu-D.tsv"
    hs = None
    rows = {}
    for line in path.open():
        if line.startswith("COLUMNS_SET\t"):
            hs = line.rstrip().split("\t")[1:]
        elif line.startswith("SET\t") and hs:
            fields = line.rstrip().split("\t")[1:]
            if len(fields) != len(hs): continue
            r = dict(zip(hs, fields))
            if r["loss_ceiling"] != "204000" or r["arm"] not in ("A", "F"): continue
            rows[(r["workload"], r["group_seed"], r["arm"])] = {
                "train": float(r["selected_training_mse"]),
                "test": float(r["selected_test_mse"]),
                "nodes": int(r["selected_nodes"]),
                "expression": r["selected_expression"],
            }
    for workload in sorted({k[0] for k in rows}, key=int):
        pairs = []
        for (w, seed, arm), a in rows.items():
            if w != workload or arm != "A": continue
            f = rows[(w, seed, "F")]
            good = lambda x: x["train"] <= 1e-4 and x["test"] <= 1e-4
            selected = min((a, f), key=lambda x: (x["train"], x["nodes"], x["expression"]))
            pairs.append((good(a), good(f), good(selected)))
        both = sum(a and f for a, f, _ in pairs)
        only_a = sum(a and not f for a, f, _ in pairs)
        only_f = sum(f and not a for a, f, _ in pairs)
        neither = sum(not a and not f for a, f, _ in pairs)
        union = sum(a or f for a, f, _ in pairs)
        selected = sum(s for _, _, s in pairs)
        print(f"fixed17x workload {workload}: n={len(pairs)} both={both} ordinary_only={only_a} constructor_only={only_f} neither={neither} union={union} training_selected_union={selected}")

if __name__ == "__main__":
    summarize("mixed independent datasets", load("independent-datasets-D-cpu17-mixed.tsv", 4))
    summarize("nested independent datasets", load("independent-datasets-D-cpu17-nested.tsv", 5))
    fixed_grid()
