#!/usr/bin/env python3
"""Recount the Jetson records and compare them with the retained x86 panel."""
import gzip
import hashlib
import json
import subprocess
import statistics
import argparse
from pathlib import Path

from analyze import identity, proved
from proposals import proposals
from runner import PANEL, POLICIES, digest, encode, parse_fit, require, select

HERE = Path(__file__).resolve().parent
ARM = HERE / "results" / "arm64"


def load_arm(root, schedule, fixtures=None):
    freeze = json.loads((root / "freeze.json").read_bytes())
    binary = freeze["binary"]
    ledger = (root / "training.jsonl").read_bytes()
    decisions = [json.loads(line) for line in ledger.splitlines()]
    rows = [json.loads(line) for line in (root / "per_id.jsonl").read_bytes().splitlines()]
    require([d["id"] for d in decisions] == list(schedule), "bad ARM decision schedule")
    require([r["id"] for r in rows] == list(schedule), "bad ARM assessment schedule")
    require(freeze == {"binary": binary, "training": digest(ledger), "count": len(schedule)},
            "bad ARM freeze")
    if fixtures is not None:
        require(hashlib.sha256(fixtures.read_bytes()).hexdigest() == binary, "fixture binary mismatch")
    for d, row in zip(decisions, rows, strict=True):
        case = d["id"]
        directory = root / str(case)
        request = json.loads((directory / "request.json").read_bytes())
        receipt_bytes = (directory / "fit.json").read_bytes()
        receipt = json.loads(receipt_bytes)
        require(request == {"id": case, "binary": binary,
                            "training_sha256": request["training_sha256"]}, "bad request")
        require(receipt["id"] == case and receipt["binary"] == binary and
                receipt["training_sha256"] == request["training_sha256"], "receipt binding")
        if fixtures is not None:
            generated = subprocess.run([str(fixtures), "train", str(case), "-"],
                                       check=True, capture_output=True).stdout
            require(digest(generated) == request["training_sha256"], "training input hash mismatch")
        require(d["receipt"] == row["receipt"] == digest(receipt_bytes), "receipt digest")
        require((directory / "decision.json").read_bytes() == encode(d), "decision file mismatch")
        require(parse_fit(receipt) == (d["status"], d["work"], d["expression"]), "fit replay mismatch")
        base = d["expression"]
        for arm in "AZRD":
            choice, scored = d["arms"][arm], row["arms"][arm]
            trials = choice["candidates"]
            expected = list(proposals(base, POLICIES[arm])) if base and arm != "A" else []
            require([(t["radius"], t["expression"]) for t in trials] == expected, "proposal mismatch")
            chosen = select(base, d["base"], trials)
            require(chosen == choice["selected"] == scored["expression"], "selection mismatch")
            check = (identity(row["target"], chosen, row["family"], f"{case}/{arm}")
                     if chosen else {"status": "no_candidate"})
            require(check == scored["identity"], "identity/witness mismatch")
    return decisions, rows


def pooled(decision):
    """Strict training-L2 improvement, R then D, with earliest exact tie."""
    if not decision["expression"]:
        return None
    best = decision["base"]["l2"]
    arm = "A"
    for candidate_arm in "RD":
        for trial in decision["arms"][candidate_arm]["candidates"]:
            if trial["status"] == "admitted" and trial["l2"] < best:
                best, arm = trial["l2"], candidate_arm
    return arm


def compare_x86(arm_root, arm_decisions, arm_rows, schedule):
    archive = json.loads(gzip.decompress((HERE / "evidence" / "primary.json.gz").read_bytes()))
    x_decisions = [json.loads(line) for line in archive["training"].splitlines()]
    x_rows = [json.loads(line) for line in archive["per_id"].splitlines()]
    x_requests = [json.loads(line) for line in archive["requests"]]
    require([d["id"] for d in x_decisions] == list(schedule), "bad x86 schedule")
    differing = {"training_input_hash": 0, "fit_status": 0, "fit_expression": 0,
                 "selected_expression": 0, "identity_disposition": 0,
                 "assessment_record": 0}
    winners = []
    x_winners = []
    for ad, ar, xd, xr, xreq in zip(arm_decisions, arm_rows, x_decisions, x_rows,
                                     x_requests, strict=True):
        aid = ad["id"]
        areq = json.loads((arm_root / "primary" / str(aid) / "request.json").read_bytes())
        differing["training_input_hash"] += areq["training_sha256"] != xreq["training_sha256"]
        differing["fit_status"] += ad["status"] != xd["status"]
        differing["fit_expression"] += ad["expression"] != xd["expression"]
        for arm in "AZRD":
            a, x = ar["arms"][arm], xr["arms"][arm]
            differing["selected_expression"] += a["expression"] != x["expression"]
            differing["identity_disposition"] += a["identity"]["status"] != x["identity"]["status"]
            differing["assessment_record"] += a["assessment"] != x["assessment"]
        winners.append(pooled(ad))
        x_winners.append(pooled(xd))
    return dict(differences=differing,
                arm_winner_counts={arm: winners.count(arm) for arm in "ARD"},
                x86_winner_counts={arm: x_winners.count(arm) for arm in "ARD"},
                pooled_winner_id_changes=sum(a != b for a, b in zip(winners, x_winners, strict=True)),
                arm_pooled_proofs=sum(arm is not None and proved(row["arms"][arm])
                                      for arm, row in zip(winners, arm_rows, strict=True)),
                x86_pooled_proofs=sum(arm is not None and proved(row["arms"][arm])
                                      for arm, row in zip(x_winners, x_rows, strict=True)))


def compare_control_x86(arm_root, arm_decisions, arm_rows, schedule):
    archive = json.loads(gzip.decompress((HERE / "evidence" / "control.json.gz").read_bytes()))
    x_decisions = [json.loads(line) for line in archive["training"].splitlines()]
    x_rows = [json.loads(line) for line in archive["per_id"].splitlines()]
    x_requests = [json.loads(line) for line in archive["requests"]]
    require([d["id"] for d in x_decisions] == list(schedule), "bad x86 control schedule")
    differing = {"training_input_hash": 0, "fit_status": 0, "fit_expression": 0,
                 "selected_expression": 0, "identity_disposition": 0,
                 "assessment_record": 0}
    for ad, ar, xd, xr, xreq in zip(arm_decisions, arm_rows, x_decisions, x_rows,
                                     x_requests, strict=True):
        areq = json.loads((arm_root / "control" / str(ad["id"]) / "request.json").read_bytes())
        differing["training_input_hash"] += areq["training_sha256"] != xreq["training_sha256"]
        differing["fit_status"] += ad["status"] != xd["status"]
        differing["fit_expression"] += ad["expression"] != xd["expression"]
        for arm in "AZRD":
            a, x = ar["arms"][arm], xr["arms"][arm]
            differing["selected_expression"] += a["expression"] != x["expression"]
            differing["identity_disposition"] += a["identity"]["status"] != x["identity"]["status"]
            differing["assessment_record"] += a["assessment"] != x["assessment"]
    return differing


def pooled_summary(rows, winners):
    picked = [row["arms"][arm] for arm, row in zip(winners, rows, strict=True) if arm]
    assessments = [item for item in picked if item["assessment"]]
    return dict(n=len(rows), candidates=len(picked), proved=sum(proved(item) for item in picked),
                disproved=sum(item["identity"]["status"] == "disproved" for item in picked),
                no_candidate=len(rows)-len(picked),
                hits={tolerance: sum(all(item["assessment"][key] is not None and
                                         item["assessment"][key] <= float(tolerance)
                                         for key in ("train_mse", "interpolation_mse", "outside_mse"))
                                     for item in assessments)
                      for tolerance in ("1e-24", "1e-12")},
                bitwise_rows=[sum(item["assessment"]["bitwise_equal_rows"][i] == count for item in assessments)
                              for i, count in enumerate((128, 256, 256))],
                bitwise_all=sum(item["assessment"]["bitwise_equal_rows"] == [128, 256, 256]
                                for item in assessments),
                median={key: statistics.median(item["assessment"][key] for item in assessments
                                               if item["assessment"][key] is not None)
                        for key in ("train_mse", "interpolation_mse", "outside_mse", "nodes", "depth")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary", type=Path, default=ARM / "primary")
    parser.add_argument("--control", type=Path, default=ARM / "control")
    parser.add_argument("--primary-fixtures", type=Path)
    parser.add_argument("--control-fixtures", type=Path)
    args = parser.parse_args()
    arm_root = args.primary.parent
    require(args.primary.name == "primary" and args.control.name == "control" and
            args.primary.parent == args.control.parent, "primary/control directories must share a parent")
    decisions, rows = load_arm(args.primary, PANEL, args.primary_fixtures)
    control_ids = tuple(98000000 + 40 * family + 32 + replicate
                        for family in range(6) for replicate in range(8))
    control_decisions, control_rows = load_arm(args.control, control_ids, args.control_fixtures)
    policy_proofs = {arm: sum(proved(row["arms"][arm]) for row in rows) for arm in "AZRD"}
    family = {}
    regime = {}
    for row in rows:
        family.setdefault(row["family"], {arm: 0 for arm in "AZRD"})
        regime.setdefault(row["regime"], {arm: 0 for arm in "AZRD"})
        for arm in "AZRD":
            family[row["family"]][arm] += proved(row["arms"][arm])
            regime[row["regime"]][arm] += proved(row["arms"][arm])
    winners = [pooled(d) for d in decisions]
    pooled_proofs = sum(arm is not None and proved(row["arms"][arm])
                        for arm, row in zip(winners, rows, strict=True))
    csummary = json.loads((args.control / "control.json").read_bytes())
    result = dict(primary=dict(n=len(rows), proofs=policy_proofs,
                               family_proofs=family, regime_proofs=regime,
                               pooled_winners={arm: winners.count(arm) for arm in "ARD"},
                               pooled_proofs=pooled_proofs,
                               fit_status={status: sum(d["status"] == status for d in decisions)
                                           for status in sorted({d["status"] for d in decisions})},
                               paired= json.loads((args.primary / "summary.json").read_bytes())[
                                   "primary_R_vs"],
                               secondary_R_D=json.loads((args.primary / "summary.json").read_bytes())[
                                   "secondary_R_vs_D"],
                               cpu=json.loads((args.primary / "summary.json").read_bytes())["cpu_seconds"],
                               pooled_summary=pooled_summary(rows, winners)),
                  control=dict(n=len(control_rows),
                               fit_status={status: sum(d["status"] == status for d in control_decisions)
                                           for status in sorted({d["status"] for d in control_decisions})},
                               summary=csummary,
                               cross_host_differences=compare_control_x86(arm_root, control_decisions,
                                                                          control_rows, control_ids)),
                  cross_host=compare_x86(arm_root, decisions, rows, PANEL))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
