"""Offline selection sensitivity using retained scores. No new search or reranking on test data."""
import csv
import hashlib
import sys
from pathlib import Path


def load(path, digest=None):
    if digest and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"unrecognized input {path.name}")
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def key(row):
    return row["workload"], row["dataset_seed"]


def exact(target, candidate):
    return target is not None and parse_polynomial(candidate, 8) == target


folder, archive, smoke = map(Path, sys.argv[1:])
sys.path.insert(0, str(folder / "reference"))
from polynomial_identity import parse_polynomial, classify

rows = load(folder / "results/archived_q_replay.tsv",
            "1bbd2a41542c09a3559b4e3716687280f553693576fad72545ea125f4d4851fe")
old = load(archive, "f3ce3cd7ea33a98e60f83a600b10808c807b7521fbe5297ba337a67c9acaf09b")
q = {key(r): r for r in old if r["arm"] == "Q"}
if len(rows) != 280 or len(q) != 280 or set(q) != {key(r) for r in rows}:
    raise ValueError("archive key mismatch")

print("Series\taccepted\tproved")
for status, expr in [("plain_status", "plain_expression"), ("status", "expression")]:
    ok = [r for r in rows if r[status] == "success"]
    print(status, len(ok), sum(exact(parse_polynomial(r["target_equation"], 8), r[expr]) for r in ok),
          sep="\t")

print("workload\tseed\tfactored\tproposal_class\twould_select\tincumbent_proved\told_Q_proved\tprojected_proved")
for row in rows:
    saved = q[key(row)]
    if saved["target_equation"] != row["target_equation"]:
        raise ValueError("target mismatch")
    if row["plain_status"] == "success" and row["expression"] != row["plain_expression"]:
        raise ValueError("existing accepted expression changed")
    if row["status"] != "success":
        continue
    mse = float(row["train_mse"])
    take = mse <= 1e-12 and mse < float(saved["baseline_final_train_mse"])
    base = saved["baseline_final_expression"]
    chosen = row["expression"] if take else base
    t = parse_polynomial(row["target_equation"], 8)
    print(*key(row), row["factored"], classify(t, parse_polynomial(row["expression"], 8)),
          int(take), int(exact(t, base)), int(exact(t, saved["selected_expression"])),
          int(exact(t, chosen)), sep="\t")

cases = load(smoke)
if len(cases) != 14 or len({r["workload"] for r in cases}) != 14:
    raise ValueError("incomplete public smoke")
print("smoke_workload\tselected\tbase_class\tchosen_class")
for r in cases:
    if int(r["init_work"]) + int(r["proposal_work"]) > 100_000_000:
        raise ValueError("work overflow")
    if int(r["selected"]):
        if float(r["chosen_train"]) >= float(r["base_train"]) or float(r["chosen_train"]) > 1e-12:
            raise ValueError("inadmissible proposal")
    elif r["chosen"] != r["baseline"]:
        raise ValueError("unexpected replacement")
    t = parse_polynomial(r["target"], 8)
    print(r["workload"], r["selected"], classify(t, parse_polynomial(r["baseline"], 8)),
          classify(t, parse_polynomial(r["chosen"], 8)), sep="\t")
