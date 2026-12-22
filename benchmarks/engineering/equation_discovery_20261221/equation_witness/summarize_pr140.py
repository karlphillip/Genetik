"""Summarize archived PR #140 witnesses and joint numerical thresholds."""
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "constructive_resource_qualification_20261221" / "results"
MANUAL = {"C/mixed/142000033", "C/logradical/142040007", "C/logradical/142040011",
          "C/logradical/142040012", "C/logradical/142040021"}


def main():
    raw = []
    for file, allowed in (("fresh_confirmation_10cpu_v2.tsv", {"A", "B"}),
                          ("corrected_c_public_replay.tsv", {"C"})):
        for row in csv.DictReader((BASE / file).open(encoding="utf-8"), delimiter="\t"):
            f = row["result_row"].split("\t")
            if len(f) != 34 or row["error"] != "-":
                raise ValueError(f"bad archived record in {file}")
            if f[1] not in allowed:
                continue
            raw.append((row, f))
    if len(raw) != 510:
        raise ValueError(f"expected 510 selected final candidates, found {len(raw)}")
    final = {}
    for row, f in raw:
        rid = f"{f[1]}/{f[0]}/{f[3]}"
        if rid in final:
            raise ValueError(f"duplicate final record {rid}")
        final[rid] = (row, f)
    if len(final) != 510:
        raise ValueError(f"expected exact 510 final candidates, found {len(final)}")
    witnesses = {r["id"]: r for r in map(json.loads, (Path(__file__).with_name("pr140-witnesses.jsonl")).open())}
    if set(witnesses) != set(final):
        raise ValueError("witness/record identity mismatch")
    by = defaultdict(list)
    for rid, (outer, f) in final.items():
        w = f[0]
        by[(w, f[1])].append((rid, f, witnesses[rid]))
    dest = Path(__file__).resolve().parents[1] / "results" / "pr140_witness_summary.tsv"
    with dest.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["workload", "arm", "n", "checker_proved", "witness_disproved",
                         "checker_unresolved", "manual_real_identity", "joint_1e-4",
                         "joint_1e-6", "joint_1e-8", "joint_1e-12",
                         "median_training_mse", "median_heldout_mse"])
        for (workload, arm), records in sorted(by.items()):
            thresholds = {t: 0 for t in (1e-4, 1e-6, 1e-8, 1e-12)}
            for _, f, _ in records:
                train, heldout = float(f[22]), float(f[23])
                for t in thresholds:
                    thresholds[t] += train <= t and heldout <= t
            disproved = sum(w["status"] == "disproved" for _, _, w in records)
            unresolved = sum(w["status"] == "unresolved" for _, _, w in records)
            manual = sum(rid in MANUAL for rid, _, _ in records)
            if disproved + unresolved != len(records):
                raise ValueError("unexpected checker classification")
            writer.writerow([workload, arm, len(records), 0, disproved, unresolved, manual,
                             *(thresholds[t] for t in thresholds),
                             f"{statistics.median(float(f[22]) for _, f, _ in records):.12g}",
                             f"{statistics.median(float(f[23]) for _, f, _ in records):.12g}"])
    print(f"wrote {dest} for {len(final)} exact archived candidates")


if __name__ == "__main__":
    main()
