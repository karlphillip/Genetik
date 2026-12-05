#!/usr/bin/env python3
"""Read-only additive v4 verifier for the archived accuracy-selection study."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STUDY = HERE.parent.parent
ROOT = STUDY.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import assess_select_v4 as assessor
import assess_select_v2 as prior_assessor
import test_assess_select_sound_domain_v4 as domain_regression

OLD_MANIFEST = STUDY / "results/evidence-manifest.json"
PRIOR_ADDENDUM_MANIFEST = STUDY / "results/v3/evidence-manifest.json"
ADDENDUM_MANIFEST = STUDY / "results/v4/evidence-manifest.json"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_old_manifest():
    records = json.loads(OLD_MANIFEST.read_text())["files"]
    for relative, expected in records.items():
        path = STUDY / relative
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"historical frozen input changed: {relative}")
    return len(records)


def additive_files():
    return sorted(p for p in (STUDY / "results/v4").rglob("*") if p.is_file()
                  and p != ADDENDUM_MANIFEST and "__pycache__" not in p.parts
                  and p.suffix != ".pyc") + sorted(p for p in HERE.rglob("*.py") if p.is_file())


def write_manifest():
    records = {p.relative_to(ROOT).as_posix(): sha(p) for p in additive_files()}
    ADDENDUM_MANIFEST.write_text(json.dumps({"algorithm": "sha256", "files": records},
                                             sort_keys=True, indent=2) + "\n")
    return len(records)


def verify_addendum_manifest():
    records = json.loads(ADDENDUM_MANIFEST.read_text())["files"]
    actual = {relative: sha(ROOT / relative) for relative in records}
    if actual != records:
        changed = sorted(k for k in records if actual.get(k) != records[k])
        raise ValueError(f"additive manifest mismatch: {changed}")
    expected_paths = {p.relative_to(ROOT).as_posix() for p in additive_files()}
    if expected_paths != set(records):
        raise ValueError("additive manifest file set differs")
    return len(records)


def verify_v3_manifest():
    records = json.loads(PRIOR_ADDENDUM_MANIFEST.read_text())["files"]
    for relative, expected in records.items():
        path = ROOT / relative
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"prior additive evidence changed: {relative}")
    return len(records)


def verify_assessment():
    plan = json.loads((STUDY / "plan/study-plan.json").read_text())["balanced_run_order"]
    selectors = json.loads((STUDY / "results/v3/frozen-selectors.json").read_text())["runs"]
    rows = json.loads((STUDY / "results/v3/assessment.json").read_text())["rows"]
    candidates = json.loads((STUDY / "results/v3/candidate-assessments.json").read_text())
    aggregate = json.loads((STUDY / "results/v3/aggregate.json").read_text())
    historical_assessment = json.loads((STUDY / "results/assessment.json").read_text())["rows"]
    historical_aggregate = json.loads((STUDY / "results/aggregate.json").read_text())
    if len(plan) != 8 or len(selectors) != 8 or len(rows) != 24 or len(candidates["runs"]) != 8:
        raise ValueError("expected eight frozen sets and 24 selector rows")
    selector_names = ("ordinary_lowest_training_loss", "simplest_train_0_01", "simplest_train_1e_6")
    recomputed_rows = {}
    total_candidates = 0
    changed_eligibility = 0
    changed_domain_status = 0
    score_differences = 0
    for item in plan:
        rid, task = item["run_id"], item["task"]
        train = STUDY / f"inputs/task-{task}-training.csv"
        held = STUDY / f"inputs/task-{task}-heldout.csv"
        captured = json.loads((STUDY / f"results/frozen-v1/runs/{rid}/stdout.bin").read_text())
        selected = assessor.select(captured, str(train), task)
        saved = next(r for r in selectors if r["run_id"] == rid)
        for name in ("selector_candidate_count", *selector_names):
            if selected.get(name) != saved.get(name):
                raise ValueError(f"{rid} {name}: v3 selection mismatch")
        saved_candidates = next(r for r in candidates["runs"] if r["run_id"] == rid)
        unique = {c["equation"]: c for c in captured.get("selector_candidates", [])}
        if len(saved_candidates["candidates"]) != len(unique):
            raise ValueError(f"{rid}: candidate assessment coverage mismatch")
        total_candidates += len(unique)
        train_rows = assessor.rows(str(train))
        prior_train_rows = prior_assessor.rows(str(train))
        candidate_map = {c["equation"]: c for c in saved_candidates["candidates"]}
        for equation, candidate in unique.items():
            observed = assessor.candidate_report(candidate, train_rows)
            prior = prior_assessor.candidate_report(candidate, prior_train_rows)
            archived = candidate_map.get(equation)
            if archived is None or observed["domain"] != archived["new_domain"]:
                raise ValueError(f"{rid}: source-divisor recheck mismatch")
            if prior["domain"]["status"] != archived["old_domain_status"]:
                raise ValueError(f"{rid}: historical source-domain label mismatch")
            changed_domain_status += prior["domain"]["status"] != observed["domain"]["status"]
            for threshold in (0.01, 1e-6):
                eligible = observed["domain"]["status"] == "valid_proven" and observed["training_normalized_rmse"] <= threshold
                prior_eligible = prior["domain"]["status"] == "valid_proven" and prior["training_normalized_rmse"] <= threshold
                if archived["new_eligible"][str(threshold)] != eligible:
                    raise ValueError(f"{rid}: candidate threshold eligibility mismatch")
                if archived["old_eligible"][str(threshold)] != prior_eligible:
                    raise ValueError(f"{rid}: historical candidate eligibility mismatch")
                if prior_eligible != eligible:
                    changed_eligibility += 1
        for name in selector_names:
            model = selected[name]
            saved_row = next((r for r in rows if r["run_id"] == rid and r["selector"] == name), None)
            if saved_row is None or saved_row["model_available"] != (model is not None):
                raise ValueError(f"{rid} {name}: assessment availability mismatch")
            if model is None:
                continue
            score = assessor.score(model["equation"], str(train), str(held))
            if model["equation"] != saved_row["equation"] or model["nodes"] != saved_row["nodes"]:
                raise ValueError(f"{rid} {name}: saved selected equation mismatch")
            for key in ("heldout_rmse", "normalized_rmse"):
                if not math.isclose(score[key], saved_row[key], rel_tol=1e-12, abs_tol=1e-15):
                    raise ValueError(f"{rid} {name}: {key} mismatch")
            if score["recovered"] != saved_row["recovered"] or score["domain"] != saved_row["domain"]:
                raise ValueError(f"{rid} {name}: recovery or domain mismatch")
            historical = next((r for r in historical_assessment if r["run_id"] == rid and r["selector"] == name), None)
            if historical is None:
                raise ValueError(f"{rid} {name}: missing historical assessment row")
            for key in ("equation", "nodes", "heldout_rmse", "normalized_rmse", "recovered"):
                if historical.get(key) != saved_row.get(key):
                    score_differences += 1
            recomputed_rows[(rid, name)] = saved_row
    if total_candidates != candidates["candidate_total"] or total_candidates != 160:
        raise ValueError("candidate total mismatch")
    if changed_eligibility or changed_domain_status or candidates["changed_eligibility_count"] != 0:
        raise ValueError("eligibility changed under corrected assessor")
    pairs = []
    for item in plan:
        rid = item["run_id"]
        low = recomputed_rows[(rid, selector_names[0])]
        strict = next((r for r in rows if r["run_id"] == rid and r["selector"] == selector_names[2]), None)
        if strict is None:
            raise ValueError(f"{rid}: missing strict assessment")
        if not strict["model_available"]:
            outcome, fewer, recovered = "incomplete_missing_model", None, None
        else:
            fewer, recovered = strict["nodes"] < low["nodes"], bool(strict["recovered"])
            outcome = ("strict_smaller_and_recovered" if fewer and recovered else
                       "strict_recovered_not_smaller" if recovered else
                       "strict_smaller_only" if fewer else "neither")
        pairs.append({"task": item["task"], "seed": item["seed"], "lowest_nodes": low["nodes"],
                      "lowest_error": low["normalized_rmse"], "lowest_recovered": low["recovered"],
                      "strict_nodes": strict.get("nodes"), "strict_error": strict.get("normalized_rmse"),
                      "strict_recovered": strict.get("recovered"), "strict_fewer_nodes": fewer,
                      "outcome": outcome})
    if pairs != aggregate["pairs"]:
        raise ValueError("paired outcomes differ from recomputed scores")
    historical_pairs = {(p["task"], p["seed"]): p["outcome"] for p in historical_aggregate["pairs"]}
    if any(historical_pairs.get((p["task"], p["seed"])) != p["outcome"] for p in pairs):
        raise ValueError("paired outcomes differ from the historical assessment")
    if score_differences:
        raise ValueError("equations, held-out scores, or recovery decisions changed")
    if aggregate["selected_equation_or_availability_changes"]:
        raise ValueError("corrected assessment changed a selected equation or availability")
    domain_regression.test_exact_cancellation_hole_and_positive_control()
    domain_regression.test_rounded_ast_equal_but_exact_literals_differ()
    return {"frozen_sets": len(plan), "candidates": total_candidates,
            "selector_rows": len(rows), "paired_rows": len(pairs),
            "eligibility_changes": changed_eligibility, "domain_status_changes": changed_domain_status,
            "historical_score_changes": score_differences,
            "selected_changes": len(aggregate["selected_equation_or_availability_changes"]),
            "strict_smaller_and_recovered": sum(p["outcome"] == "strict_smaller_and_recovered" for p in pairs)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-manifest", action="store_true", help="maintenance: write the additive v4 checksum manifest")
    args = parser.parse_args()
    if args.write_manifest:
        print(json.dumps({"manifest_written": str(ADDENDUM_MANIFEST.relative_to(ROOT)),
                          "files": write_manifest()}, sort_keys=True))
        return
    old_count = verify_old_manifest()
    prior_additive_count = verify_v3_manifest()
    additive_count = verify_addendum_manifest()
    scores = verify_assessment()
    print(json.dumps({"status": "verified", "historical_manifest_files": old_count,
                      "prior_additive_manifest_files": prior_additive_count,
                      "additive_manifest_files": additive_count, **scores}, sort_keys=True))


if __name__ == "__main__":
    main()
