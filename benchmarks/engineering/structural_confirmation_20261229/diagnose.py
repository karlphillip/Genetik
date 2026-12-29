"""Descriptive decomposition of the fixed panel. No fits or policy changes."""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from analyze import arms_match, decode, identity, shape
from fixtures import FAMILIES
from run import check, final, result


def trials(run):
    return [s.split("\t") for s in run["raw"].splitlines()[2:-1]]


def inspect(panel, audit):
    with (audit / "per_case.csv").open() as f:
        rows = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(f)}
    lib = decode(gzip.decompress((panel / "library.tsv.gz").read_bytes()).decode())
    data = [
        json.loads(s) for s in gzip.decompress((panel / "runs.jsonl.gz").read_bytes()).splitlines()
    ]
    check(len(data) == 272 and len(rows) == 272 * 6, "coverage")
    count = Counter()
    capped = []
    ranking = []
    work = Counter()
    rescue = Counter()
    winners = Counter()
    losses = []
    offset_losses = []
    rank_positions = Counter()
    ever_before = Counter()
    ever_after = Counter()
    before = Counter()
    selected_after = Counter()
    for r in data:
        case, name, model, records = r["case"], r["name"], r["target"], r["runs"]
        if name not in FAMILIES[:6] + FAMILIES[10:]:
            continue

        def yes(arm, metric, case=case):
            return int(rows[case, arm][metric])

        shifted = name in FAMILIES[10:]
        if "T" not in records:
            count["shared_B"] += 1
            continue
        arms_match(records)
        t, z = trials(records["T"]), trials(records["Z"])
        slot_h = int(result(records["H"])[4])
        group = "offset" if shifted else "primary"
        origin = (
            "refused"
            if slot_h < 0
            else ("solo" if slot_h < 2 else ("free" if slot_h < 5 else "zero"))
        )
        winners[group + "_" + origin] += 1
        if shifted:
            if yes("T", "strict") and not yes("H", "strict"):
                offset_losses.append(
                    {"case": case, "family": name, "T_slot": int(result(records["T"])[4])}
                )
            continue
        for arm in "ATRZH":
            work[arm] += int(result(records[arm])[3])
            attempted = trials(records[arm])
            ever_before[arm] += any(identity(t0[11], model) for t0 in attempted)
            ever_after[arm] += any(identity(t0[12], model) for t0 in attempted)
            before[arm] += yes(arm, "before_proof")
            selected_after[arm] += yes(arm, "proof")
            if yes(arm, "proof"):
                rescue[arm] += 1 - yes(arm, "before_proof")
        if yes("T", "proof") != yes("A", "proof"):
            pick = "T" if yes("T", "proof") else "A"
            win = trials(records[pick])[int(result(records[pick])[4])]
            ranking.append(
                {
                    "case": case,
                    "family": name,
                    "winner": pick,
                    "affine_rank": int(win[2]),
                    "id": int(win[1]),
                }
            )
        if yes("T", "strict") and not yes("H", "strict"):
            losses.append({"case": case, "family": name, "T_slot": int(result(records["T"])[4])})
        matches = [i for i, y in enumerate(t) if lib[int(y[1])] == shape(model)]
        first = next((i - 2 for i in matches if i >= 2), None)
        if name != "mixed_argument":
            rank_positions["no_pair" if first is None else str(first + 1)] += 1
        if final(records["T"]) == ".":
            count["T_refusal"] += 1
            if not matches:
                count["no_compatible_slot"] += 1
            elif all(int(t[i][5]) == 128 for i in matches):
                count["all_compatible_capped"] += 1
            else:
                count["other_compatible_miss"] += 1
        for i in matches:
            if i < 2 or int(t[i][5]) != 128:
                continue
            capped.append(
                {
                    "case": case,
                    "family": name,
                    "grid": r["grid"],
                    "slot": i,
                    "t_refused": final(records["T"]) == ".",
                    "t_eligible": float(t[i][7]) <= 1.0e-12,
                    "z_attempts": int(z[i][5]),
                    "z_eligible": float(z[i][7]) <= 1.0e-12,
                    "z_slot_proof": identity(z[i][12], model),
                    "z_strict": yes("Z", "strict"),
                    "h_strict": yes("H", "strict"),
                    "z_proof": yes("Z", "proof"),
                    "h_proof": yes("H", "proof"),
                }
            )
    cases = {r["case"]: r for r in capped if r["t_refused"]}
    return {
        "T_misses": count,
        "T_first_compatible_pair_position_excluding_single_family": rank_positions,
        "primary_identity_stages": {
            "any_fit": ever_before,
            "any_reconstruction": ever_after,
            "chosen_fit": before,
            "chosen_reconstruction": selected_after,
        },
        "H_offset_strict_losses_vs_T": offset_losses,
        "T_capped_pair_trials": capped,
        "T_capped_refused_cases": len(cases),
        "rescued_cases": {
            key: sum(r[key] for r in cases.values())
            for key in ("z_strict", "h_strict", "z_proof", "h_proof")
        },
        "Z_matched_median_attempts": median(r["z_attempts"] for r in capped) if capped else None,
        "ranking_changes": ranking,
        "primary_refit_attempts": work,
        "proofs_after_reconstruction_only": rescue,
        "H_source": winners,
        "H_strict_losses_vs_T": losses,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            inspect(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True, allow_nan=False
        )
    )
