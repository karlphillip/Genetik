"""Evaluate the frozen confirmation only after score, analysis and audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from prepare import DIGEST, PRIOR


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def paired_p(wins, losses):
    n = wins + losses
    return min(
        1.0, sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) * 2 / 2**n
    )


def gates(vs_n, vs_u, offset_net, ratio):
    raw = {"S_vs_N": paired_p(*vs_n), "S_vs_U": paired_p(*vs_u)}
    first, second = sorted(raw, key=raw.get)
    least = min(1, raw[first] * 2)
    adj = {first: least, second: max(least, raw[second])}
    criteria = {
        "proof_gain_vs_N": vs_n[0] - vs_n[1] >= 12,
        "proof_gain_vs_U": vs_u[0] - vs_u[1] >= 9,
        "holm_both": max(adj.values()) <= 0.05,
        "nonzero_offset_strict_gain_vs_N": offset_net >= 12,
        "worker_CPU": 0 < ratio <= 1.15,
    }
    return {
        "status": "pass" if all(criteria.values()) else "fail",
        "checks": criteria,
        "holm": adj,
    }


def check_summary(summary, audit):
    t = summary["training_measurement"]
    s = summary["scoring_measurement"]
    panel = summary["panel"]
    for row in (t, s, panel):
        require(
            row["disposable"] is False and row["incomplete"] is False, "ineligible run"
        )
    require(t["schedule_sha256"] == audit["schedule_sha256"] == DIGEST, "wrong panel")
    require(
        t["scheduled_calls"] == t["actual_calls"] == audit["run_calls"] == 2304, "calls"
    )
    require(
        panel["cases"] == t["training_cases"] == s["cases"] == audit["cases"] == 768,
        "cases",
    )
    require(
        s["policy_rows"] == audit["score_rows"] == 3072 and s["threshold"] == 1e-24,
        "scores",
    )
    require(
        t["outer_cpu_limit_seconds"] == 900
        and t["outer_elapsed_limit_seconds"] == 1350,
        "changed training limits",
    )
    require(
        0 < t["process_tree_cpu_seconds"] <= 900 and 0 < t["elapsed_seconds"] <= 1350,
        "training usage",
    )
    require(
        t["child_cpu_limit_seconds"] == 3
        and t["child_elapsed_limit_seconds"] == 10
        and t["address_space_limit_bytes"] == 512 * 1024**2,
        "worker limits",
    )
    require(
        audit["all_prefixes_preserved"]
        and audit["all_training_and_score_bindings_valid"]
        and audit["attempt_cap_violations"] == 0,
        "audit failed",
    )
    require(
        audit["retry_counts"]["S"] == audit["retry_counts"]["U"], "unequal retry counts"
    )
    for p in "SU":
        r = summary["preservation"][p]
        require(
            r["all_prefixes_intact"]
            and r["lost_N_proofs"] == r["lost_N_strict"] == r["new_invalid_rows"] == 0,
            f"{p} broke preservation",
        )
    for p in "NSU":
        require(summary["counts"][p]["invalid_rows"] == 0, "invalid predictions")
    pairs = []
    for p in "NU":
        key = f"S_vs_{p}_proof"
        r = audit["paired"][key]
        require(r == summary["paired"][key], key)
        w, l = r["wins"], r["losses"]
        require(
            min(w, l, r["ties"]) >= 0
            and w + l + r["ties"] == 768
            and w - l == r["net"],
            key,
        )
        pairs.append((w, l))
    offset = audit["genuine_nonzero_root_offset"]
    require(
        offset["S_vs_N_strict"] == summary["genuine_nonzero_root_offset"]["S_vs_N"],
        "offset mismatch",
    )
    ratio = audit["S_over_N_cpu"]
    require(
        math.isclose(ratio, summary["cpu"]["ratios"]["S_over_N"], rel_tol=1e-12),
        "CPU ratio",
    )
    verdict = gates(*pairs, offset["S_vs_N_strict"]["net"], ratio)
    require(
        verdict["holm"] == summary["holm_proof_p_values_S_comparisons"], "Holm mismatch"
    )
    return verdict


def check_records(records, scores, schedule, prior):
    runs = [r for r in records if r["type"] == "run"]
    require(
        [(r["case"], r["policy"]) for r in runs]
        == [(r["case"], p) for r in schedule for p in r["order"]],
        "dispatch order",
    )
    hashes = {r["train_sha256"] for r in runs}
    require(len(hashes) == len(schedule) and hashes.isdisjoint(prior), "input reuse")
    for r in runs:
        require(
            0 <= r["process_cpu_seconds"] <= 3 and 0 <= r["elapsed_seconds"] <= 10,
            "worker usage",
        )
    slots = []
    for v in records:
        if v["type"] == "case_validation":
            a, b = [v[p]["selected_slot_zero_based"] for p in "SU"]
            require((a < 0) == (b < 0), "unequal eligibility")
            if a >= 0:
                slots.append((a, b))
    for row in scores:
        if row.get("status") == "scored":
            require(
                all(
                    isinstance(row["mse"][split], (float, int))
                    and math.isfinite(row["mse"][split])
                    and row["mse"][split] >= 0
                    for split in ("train", "interpolation", "outside", "boundary")
                ),
                "non-finite or negative score",
            )
            strict = all(
                0 <= row["mse"][split] <= 1e-24
                for split in ("train", "interpolation", "outside")
            )
            require(strict == row["strict_numerical_recovery"], "strict label")
    return {"retries": len(slots), "same_slot": sum(a == b for a, b in slots)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    prior = (args.stage / "prior_training_hashes.txt").read_bytes()
    plan = (args.stage / "schedule.json").read_bytes()
    require(
        hashlib.sha256(prior).hexdigest() == PRIOR
        and hashlib.sha256(plan).hexdigest() == DIGEST,
        "input digest",
    )
    out = args.results
    summary = json.loads((out / "summary.json").read_text())
    audit = json.loads((out / "verification.json").read_text())
    verdict = check_summary(summary, audit)

    def read(name):
        return [json.loads(r) for r in (out / name).read_bytes().splitlines()]

    stats = check_records(
        read("training.jsonl"),
        read("scores.jsonl"),
        json.loads(plan),
        set(prior.decode().splitlines()),
    )
    require(stats["retries"] == audit["retry_counts"]["S"], "retry count")
    verdict["slots"] = stats
    # Covers score through independent audit. Inspect the external commands' timing records too.
    cost = json.loads((out / "postprocess.json").read_text())
    require(
        0 < cost["cpu_seconds"] <= 360 and 0 < cost["elapsed_seconds"] <= 540,
        "postprocessing limit",
    )
    with (out / "decision.json").open("x") as f:
        json.dump(verdict, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(verdict, sort_keys=True))


if __name__ == "__main__":
    main()
