#!/usr/bin/env python3
"""Independent identity, cap, prefix and outcome audit of the fixed panel."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import algebra
from contracts import parse_output, validate_hybrid, validate_run_bindings, validate_score_bindings
import witness


def mcnemar(wins: int, losses: int) -> float:
    n = wins + losses
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / (2**n))


def paired(rows, left: str, right: str, field: str) -> dict:
    wins = sum(bool(r[left][field]) and not bool(r[right][field]) for r in rows)
    losses = sum(bool(r[right][field]) and not bool(r[left][field]) for r in rows)
    return {"wins": wins, "losses": losses, "ties": len(rows)-wins-losses,
            "net": wins-losses, "exact_two_sided_mcnemar_p": mcnemar(wins, losses)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("schedule", type=Path)
    ap.add_argument("training", type=Path)
    ap.add_argument("scores", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--prior-scores", type=Path,
                    help="completed pre-metadata-correction scoring pass to compare")
    args = ap.parse_args()
    schedule_bytes = args.schedule.read_bytes()
    schedule = json.loads(schedule_bytes)
    assert len(schedule) == 768
    assert hashlib.sha256(schedule_bytes).hexdigest() == "e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62"
    train_records = [json.loads(x) for x in args.training.read_text().splitlines()]
    score_records = [json.loads(x) for x in args.scores.read_text().splitlines()]
    runs = [r for r in train_records if r.get("type") == "run"]
    validations = [r for r in train_records if r.get("type") == "case_validation"]
    tmeta = [r for r in train_records if r.get("type") == "metadata"]
    smeta = [r for r in score_records if r.get("type") == "metadata"]
    assert len(runs) == 2304 and len(validations) == 768 and len(tmeta) == len(smeta) == 1
    assert tmeta[0]["actual_calls"] == 2304 and not tmeta[0]["incomplete"]
    assert smeta[0]["policy_rows"] == 3072 and not smeta[0]["incomplete"]
    run_map = validate_run_bindings(schedule, runs)
    score_map = validate_score_bindings(schedule, runs, score_records)
    prior_decisions_unchanged = None
    if args.prior_scores:
        prior_records = [json.loads(x) for x in args.prior_scores.read_text().splitlines()]
        prior = {(int(r["case"]), r["policy"]): r for r in prior_records if r.get("case") is not None}
        assert set(prior) == set(score_map)
        stable_fields = ("status", "expression", "target", "train_sha256", "split_sha256",
                         "mse", "binary64_equal_rows", "binary64_unequal_valid_rows",
                         "invalid_rows", "nodes", "depth", "strict_numerical_recovery",
                         "restricted_identity", "mathematical_disposition", "interval_witness")
        for key, current in score_map.items():
            old = prior[key]
            for field in stable_fields:
                if field == "target" and old.get("target") is None and old["status"] == "refused":
                    continue
                if field == "interval_witness" and old.get("interval_witness") is None and old["status"] == "refused":
                    continue
                assert old.get(field) == current.get(field), (key, field)
        prior_decisions_unchanged = True
    assert all(r.get("valid") is True for r in validations)
    assert len({r["train_sha256"] for r in runs if r["policy"] == "N"}) == 768
    assert all(r["returncode"] == 0 and not r.get("failure") for r in runs)
    assert all(r.get("attempts", 0) <= 1152 for r in runs)
    assert all(r.get("starts", 0) <= (9 if r["policy"] == "N" else 10) for r in runs)
    assert {family: sum(p["family"] == family for p in schedule)
            for family in {p["family"] for p in schedule}} == {family: 96 for family in {p["family"] for p in schedule}}
    assert all(sum(p["family"] == family and bool(p["grid"]) == grid for p in schedule) == (72 if grid else 24)
               for family in {p["family"] for p in schedule} for grid in (True, False))
    retry_counts = {"S": 0, "U": 0}
    for plan in schedule:
        case = int(plan["case"])
        parsed = {p: parse_output(run_map[(case, p)]["stdout"], p) for p in "NSU"}
        scheck = validate_hybrid(parsed["N"], parsed["S"], int(plan["draw"]))
        ucheck = validate_hybrid(parsed["N"], parsed["U"], int(plan["draw"]))
        retry_counts["S"] += int(scheck["selected_slot_zero_based"] >= 0)
        retry_counts["U"] += int(ucheck["selected_slot_zero_based"] >= 0)
        assert scheck["selected_slot_zero_based"] == next((r.get("S", {}).get("selected_slot_zero_based") for r in validations if r["case"] == case), None)
        assert ucheck["selected_slot_zero_based"] == next((r.get("U", {}).get("selected_slot_zero_based") for r in validations if r["case"] == case), None)
    rows = []
    root_offsets = set()
    witness_rechecks = {"proved": 0, "disproved": 0, "unresolved": 0, "refused": 0}
    for (case, policy), record in score_map.items():
        expected_offset = bool(dict(algebra.canonical(record["target"])).get((), 0))
        assert bool(record["nonzero_root_offset"]) == expected_offset
        if record["status"] != "scored":
            witness_rechecks["refused"] += 1
            continue
        proven = algebra.identity(record["expression"], record["target"])
        assert proven == bool(record["restricted_identity"])
        if proven:
            assert record["mathematical_disposition"] == "proved"
            witness_rechecks["proved"] += 1
        else:
            checked = witness.check({"id": f"{case}_{policy}",
                                     "target": record["target"],
                                     "expression": record["expression"],
                                     "box": [[-1.4, 1.4]] * 3})
            assert checked["status"] == record["mathematical_disposition"]
            witness_rechecks[checked["status"]] += 1
    for case in sorted({k[0] for k in score_map}):
        by = {p: score_map[(case, p)] for p in ("N", "S", "U", "N_prefix8")}
        offsets = {bool(r["nonzero_root_offset"]) for r in by.values()}
        assert len(offsets) == 1
        root = offsets.pop()
        root_offsets.add(root)
        row = {p: {"proof": bool(by[p].get("restricted_identity", False)),
                   "strict": bool(by[p].get("strict_numerical_recovery", False)),
                   "returned": by[p]["status"] == "scored"} for p in "NSU"}
        row["nonzero_root_offset"] = root
        rows.append(row)
    assert len(rows) == 768 and root_offsets == {False, True}
    counts = {p: {key: sum(r[p][key] for r in rows) for key in ("returned", "strict", "proof")} for p in "NSU"}
    assert all(not (r["N"]["proof"] and not r["S"]["proof"]) and
               not (r["N"]["strict"] and not r["S"]["strict"]) for r in rows)
    assert all(not sum(r.get("invalid_rows", {}).values()) for r in score_map.values()
               if isinstance(r.get("invalid_rows", {}), dict))
    comparisons = {f"{a}_vs_{b}_{m}": paired(rows, a, b, m)
                   for a, b in (("S", "N"), ("S", "U")) for m in ("proof", "strict", "returned")}
    genuine = [r for r in rows if r["nonzero_root_offset"]]
    zero = [r for r in rows if not r["nonzero_root_offset"]]
    cpu = {p: sum(float(r["process_cpu_seconds"]) for r in runs if r["policy"] == p) for p in "NSU"}
    result = {
        "schedule_sha256": hashlib.sha256(schedule_bytes).hexdigest(),
        "cases": len(rows), "run_calls": len(runs), "score_rows": len(score_map),
        "scored_decisions_unchanged_from_pre_root_offset_metadata_pass": prior_decisions_unchanged,
        "independent_identity_and_witness_rechecks": witness_rechecks,
        "all_training_and_score_bindings_valid": True,
        "all_prefixes_preserved": True,
        "attempt_cap_violations": 0,
        "counts": counts, "paired": comparisons,
        "genuine_nonzero_root_offset": {"cases": len(genuine),
            "strict": {p: sum(r[p]["strict"] for r in genuine) for p in "NSU"},
            "proofs": {p: sum(r[p]["proof"] for r in genuine) for p in "NSU"},
            "S_vs_N_strict": paired(genuine, "S", "N", "strict")},
        "zero_root_offset": {"cases": len(zero),
            "strict": {p: sum(r[p]["strict"] for r in zero) for p in "NSU"},
            "proofs": {p: sum(r[p]["proof"] for r in zero) for p in "NSU"}},
        "worker_process_cpu_seconds": cpu,
        "retry_counts": retry_counts,
        "S_over_N_cpu": cpu["S"] / cpu["N"],
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result["counts"], sort_keys=True))
    print(json.dumps(result["paired"], sort_keys=True))


if __name__ == "__main__":
    main()
