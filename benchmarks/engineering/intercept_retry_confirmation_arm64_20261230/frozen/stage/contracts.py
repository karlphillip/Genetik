"""Parser and invariants shared by training validation and tests."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Parsed:
    policy: str
    rows: tuple[tuple[str, ...], ...]
    trials: tuple[tuple[str, ...], ...]
    routes: tuple[tuple[str, ...], ...]
    pwork: tuple[tuple[str, ...], ...]
    final: tuple[str, ...]
    peakrss_kib: int


def parse_output(raw: str, policy: str) -> Parsed:
    if policy not in ("N", "S", "U"):
        raise ValueError("unknown policy")
    fields = tuple(tuple(line.split("\t")) for line in raw.splitlines() if line)
    trials = tuple(r for r in fields if r[0] == "trial")
    finals = tuple(r for r in fields if r[0] == "final")
    routes = tuple(r for r in fields if r[0] == "route")
    pwork = tuple(r for r in fields if r[0] == "pwork")
    rss = tuple(r for r in fields if r[0] == "peakrss_kib")
    pools = tuple(r for r in fields if r[0] == "pool")
    if len(finals) != 1 or len(rss) != 1:
        raise ValueError("missing or duplicate final/RSS record")
    if any(len(r) != 15 for r in trials):
        raise ValueError("malformed trial record")
    if any(len(r) != 4 for r in routes):
        raise ValueError("malformed route record")
    if any(len(r) != 17 for r in pwork):
        raise ValueError("malformed pwork record")
    if len(pools) != 2 or any(r[0] != "pool" for r in pools):
        raise ValueError("expected two pool records")
    final = finals[0]
    if len(final) != 11:
        raise ValueError("malformed final record")
    attempts = sum(int(t[5]) for t in trials)
    if attempts != int(final[3]) or attempts > 1152:
        raise ValueError("fit attempt accounting mismatch/cap")
    max_starts = 9 if policy == "N" else 10
    if not 1 <= len(trials) <= max_starts:
        raise ValueError("start count outside policy limit")
    if any(not (0 < int(t[5]) <= int(t[13]) <= 128) for t in trials):
        raise ValueError("per-start attempt cap violated")
    if int(rss[0][1]) < 0:
        raise ValueError("invalid RSS")
    for t in trials:
        for idx in (6, 7, 8):
            value = float(t[idx])
            if not math.isfinite(value) or value < 0:
                raise ValueError("invalid training score")
    return Parsed(policy, pools, trials, routes, pwork, final, int(rss[0][1]))


def validate_hybrid(n: Parsed, hybrid: Parsed, draw: int) -> dict[str, Any]:
    if n.policy != "N" or hybrid.policy not in ("S", "U"):
        raise ValueError("invalid policy pair")
    if not 0 <= draw < 840:
        raise ValueError("draw out of range")
    if n.rows != hybrid.rows:
        raise ValueError("changed pool order")
    if hybrid.trials[: len(n.trials)] != n.trials:
        raise ValueError("hybrid changed N trial prefix")
    if hybrid.final[8:11] != n.final[8:11]:
        raise ValueError("hybrid changed eight-start winner")
    if len(hybrid.routes) != 1:
        raise ValueError("missing/duplicate route record")
    route = hybrid.routes[0]
    if int(route[1]) != len(n.trials) or int(route[2]) != int(n.final[3]):
        raise ValueError("route does not bind to N prefix")
    eligible = [i for i, t in enumerate(n.trials[:8]) if int(t[5]) == 128 and
                math.isfinite(float(t[7])) and float(t[7]) >= 0]
    admitted = n.final[5] != "."
    spent = int(n.final[3])
    if admitted or spent > 1024 or not eligible:
        expected = -1
    elif hybrid.policy == "S":
        expected = min(eligible, key=lambda i: (float(n.trials[i][7]), i))
    else:
        expected = eligible[draw % len(eligible)]
    if int(route[3]) != expected:
        raise ValueError("wrong ranked/random retry selection")
    if expected < 0:
        if hybrid.trials != n.trials or hybrid.final[3] != n.final[3] or hybrid.final[5] != n.final[5]:
            raise ValueError("non-retry path changed N incumbent or work")
        if hybrid.pwork:
            raise ValueError("profiled fit recorded without retry")
    else:
        if len(hybrid.trials) != len(n.trials) + 1:
            raise ValueError("retry did not append exactly one fit")
        retry = hybrid.trials[-1]
        if retry[1] != n.trials[expected][1] or int(retry[13]) != 128:
            raise ValueError("retry did not reuse eligible N start")
        if len(hybrid.pwork) != 1 or int(hybrid.pwork[0][1]) != len(n.trials):
            raise ValueError("profile work is not bound to final retry")
        if int(hybrid.final[3]) > 1152:
            raise ValueError("hybrid total attempt cap")
    if admitted and (hybrid.final[5] != n.final[5] or hybrid.final[3] != n.final[3]):
        raise ValueError("admitted N result was not preserved")
    return {"eligible_slots_zero_based": eligible, "selected_slot_zero_based": expected,
            "n_admitted": admitted, "n_prefix_attempts": spent,
            "hybrid_attempts": int(hybrid.final[3]),
            "retry_attempts": int(hybrid.trials[-1][5]) if expected >= 0 else 0}


def validate_winner(parsed: Parsed) -> None:
    accepted = [t for t in parsed.trials if float(t[7]) <= 1e-12]
    if not accepted:
        if parsed.final[5] != ".":
            raise ValueError("winner exists without admitted reconstructed candidate")
        return
    best = min(accepted, key=lambda t: (float(t[8]), parsed.trials.index(t)))
    if parsed.final[5] != best[12]:
        raise ValueError("final model does not match training-only ordering")


def exact_records(expected: set[tuple[int, str]], records: list[dict], key_fields=("case", "policy")) -> dict[tuple[int, str], dict]:
    found = {}
    for record in records:
        key = (int(record[key_fields[0]]), str(record[key_fields[1]]))
        if key in found:
            raise ValueError(f"duplicate record identity {key}")
        found[key] = record
    if set(found) != expected:
        missing, extra = expected - set(found), set(found) - expected
        raise ValueError(f"record identity mismatch: missing={sorted(missing)[:3]} extra={sorted(extra)[:3]}")
    return found


def validate_split_hashes(hashes: dict[str, str], seen_training: set[str],
                          seen_assessment: set[str]) -> None:
    """Reject training reuse/leakage while allowing repeated fixed assessment.

    Boundary samples are deliberately the same 27 coordinates for each law.
    Distinct cases can have the same generating equation, so their serialized
    boundary rows can legitimately be identical. That is not train/test
    leakage and does not influence candidate selection.
    """
    if set(hashes) != {"train", "interpolation", "outside", "boundary"}:
        raise ValueError("unexpected split identity set")
    values = tuple(hashes.values())
    if any(not isinstance(value, str) or len(value) != 64 for value in values):
        raise ValueError("missing/malformed split hash")
    if len(set(values)) != 4:
        raise ValueError("split artifacts are identical within a case")
    train = hashes["train"]
    assessment = {hashes[name] for name in ("interpolation", "outside", "boundary")}
    if train in seen_training or train in seen_assessment:
        raise ValueError("training artifact reused or overlaps assessment")
    if assessment & seen_training:
        raise ValueError("assessment artifact overlaps training")
    seen_training.add(train)
    seen_assessment.update(assessment)


def validate_run_bindings(schedule: list[dict], records: list[dict]) -> dict[tuple[int, str], dict]:
    expected = {(int(plan["case"]), policy) for plan in schedule for policy in "NSU"}
    found = exact_records(expected, records)
    plan_by_case = {int(plan["case"]): plan for plan in schedule}
    hashes_by_case = {}
    for (case, policy), record in found.items():
        plan = plan_by_case[case]
        digest = record.get("train_sha256")
        if not isinstance(digest, str) or len(digest) != 64:
            raise ValueError("missing/malformed training hash")
        hashes_by_case.setdefault(case, set()).add(digest)
        if record.get("family") != plan["family"] or bool(record.get("grid")) != bool(plan["grid"]):
            raise ValueError("run workload association mismatch")
        if int(record.get("draw", -1)) != int(plan["draw"]) or record.get("arm_order") != plan["order"]:
            raise ValueError("run seed/order association mismatch")
        if record.get("policy") != policy or record.get("returncode") != 0 or record.get("failure"):
            raise ValueError("run did not complete successfully")
    if any(len(values) != 1 for values in hashes_by_case.values()):
        raise ValueError("policy training hashes disagree")
    return found


def validate_score_bindings(schedule: list[dict], training: list[dict], scored: list[dict]) -> dict[tuple[int, str], dict]:
    run_records = [r for r in training if r.get("type") == "run"]
    runs = validate_run_bindings(schedule, run_records)
    score_records = [r for r in scored if r.get("case") is not None]
    expected = {(int(plan["case"]), policy) for plan in schedule for policy in ("N", "S", "U", "N_prefix8")}
    scores = exact_records(expected, score_records)
    for key, record in scores.items():
        case, policy = key
        source = runs[(case, "N" if policy == "N_prefix8" else policy)]
        expected_expression = source.get("prefix_expression") if policy == "N_prefix8" else source.get("expression")
        if record.get("expression", ".") != expected_expression:
            raise ValueError(f"candidate hash/identity mismatch for {key}")
        if record.get("train_sha256") != source.get("train_sha256"):
            raise ValueError(f"training artifact mismatch for {key}")
        if record.get("status") not in ("scored", "refused", "scorer_failure", "scoring_budget_exhausted"):
            raise ValueError(f"invalid scoring disposition for {key}")
        if record.get("target") is None and record.get("status") == "scored":
            raise ValueError(f"missing scoring target for {key}")
        if record.get("status") == "scored" and record.get("restricted_identity") != bool(record.get("restricted_identity")):
            raise ValueError(f"malformed identity result for {key}")
    return scores
