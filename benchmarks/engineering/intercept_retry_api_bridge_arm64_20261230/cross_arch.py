#!/usr/bin/env python3
"""Compare saved ARM64 bridge outputs to the published x86-64 engineering outputs."""
import argparse
import gzip
import json
from pathlib import Path


def records(path):
    with gzip.open(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def output_parts(text):
    rows = [line.split("\t") for line in text.splitlines()]
    peak = rows.pop() if rows and rows[-1][0] == "peakrss_kib" else None
    starts = [row for row in rows if row[0] == "start"]
    profile = [row for row in rows if row[0] == "profile"]
    final = [row for row in rows if row[0] == "final"]
    if len(final) != 1:
        raise ValueError("bad final row")
    return starts, profile, final[0], peak


def compare(arm, x86):
    exact_text = same_discrete_starts = same_source_slots = same_winner = 0
    same_counters = same_expression = 0
    float_fields = float_different = 0
    max_abs = max_rel = 0.0
    max_rss_arm = max_rss_x86 = 0
    for key in sorted(arm):
        a, b = arm[key], x86[key]
        if a["training_sha256"] != b["training_sha256"]:
            raise ValueError(f"training digest differs for {key}")
        ap, bp = output_parts(a["stdout"]), output_parts(b["stdout"])
        if ap[3] is None or bp[3] is None:
            raise ValueError(f"missing RSS for {key}")
        max_rss_arm = max(max_rss_arm, int(ap[3][1]))
        max_rss_x86 = max(max_rss_x86, int(bp[3][1]))
        if len(ap[0]) != len(bp[0]) or len(ap[1]) != len(bp[1]):
            raise ValueError(f"row count differs for {key}")
        discrete = source_slots = counters = True
        for ar, br in zip(ap[0], bp[0], strict=True):
            # start-kind, source slot, feature-pair id, affine rank, attempts,
            # and reconstruction evaluation count.
            if [*ar[1:6], ar[8]] != [*br[1:6], br[8]]:
                discrete = False
            if ar[1:3] != br[1:3]:
                source_slots = False
            if ar[5] != br[5] or ar[8] != br[8]:
                counters = False
            for i in (6, 7):
                float_fields += 1
                av, bv = float(ar[i]), float(br[i])
                if av != bv:
                    float_different += 1
                    d = abs(av - bv)
                    max_abs = max(max_abs, d)
                    max_rel = max(max_rel, d / max(abs(bv), 1e-300))
        if ap[1] != bp[1]:
            counters = False
        af, bf = ap[2], bp[2]
        if af[1:5] != bf[1:5]:
            counters = False
        if af[5] == bf[5]:
            same_winner += 1
        else:
            discrete = False
        if af[6:] == bf[6:]:
            same_expression += 1
        else:
            discrete = False
        same_discrete_starts += int(discrete)
        same_source_slots += int(source_slots)
        same_counters += int(counters)
        exact_text += int(a["stdout"].splitlines()[:-1] == b["stdout"].splitlines()[:-1])
    return {
        "outputs": len(arm),
        "matching_training_digests": len(arm),
        "same_discrete_start_structure_and_final_winner_expression": same_discrete_starts,
        "same_start_kind_and_source_slots": same_source_slots,
        "same_final_winner_index": same_winner,
        "same_profile_and_work_counters": same_counters,
        "same_final_expression_or_refusal": same_expression,
        "exact_textual_output_excluding_peak_rss": exact_text,
        "floating_score_values_compared": float_fields,
        "floating_score_values_different": float_different,
        "maximum_absolute_score_difference": max_abs,
        "maximum_relative_score_difference": max_rel,
        "max_rss_kib_arm64": max_rss_arm,
        "max_rss_kib_x86_64": max_rss_x86,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm64", type=Path)
    p.add_argument("x86", type=Path)
    args = p.parse_args()
    result = {}
    for suite in ("smoke", "extra"):
        arm_rows = records(args.arm64 / suite / "records.jsonl.gz")
        x86_rows = records(args.x86 / suite / "records.jsonl.gz")
        arm = {(r["case"], r["policy"]): r for r in arm_rows if r["build"] == "candidate"}
        x86 = {(r["case"], r["policy"]): r for r in x86_rows if r["build"] == "candidate"}
        if set(arm) != set(x86):
            raise ValueError(f"coverage differs in {suite}")
        result[suite] = compare(arm, x86)
        for host, records_dir in (("arm64", args.arm64), ("x86_64", args.x86)):
            summary = json.loads((records_dir / suite / "summary.json").read_text())
            result[suite][host + "_cpu_seconds"] = summary["cpu_seconds"]
            result[suite][host + "_elapsed_seconds"] = summary["elapsed_seconds"]
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
