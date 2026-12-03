#!/usr/bin/env python3
"""Read-only verification of the committed PR #94 evidence archive.

Run with --write-manifests only when deliberately updating checksum manifests.
The optional --verify-live-ledger additionally checks the canonical machine
ledger using scripts/research_execution.py; ordinary verification is portable.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "source"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def manifest_files():
    files = set()
    for folder in ("source", "inputs", "rehearsal", "plan", "frozen", "results", "logs"):
        for path in (ROOT / folder).rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in {"results/EVIDENCE-SHA256SUMS", "results/FROZEN-INPUTS.sha256"}:
                continue
            files.add(rel)
    return sorted(files)


def input_files():
    names = ["plan/frozen-study-plan.json", "plan/bounded-program.json", "frozen/program.json",
             "frozen/PROGRAM.sha256", "source/generate_inputs.py"]
    names += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "inputs").glob("*.csv"))]
    return names


def write_manifests():
    (ROOT / "results/EVIDENCE-SHA256SUMS").write_text(
        "".join(f"{sha(ROOT / rel)}  {rel}\n" for rel in manifest_files()), encoding="utf-8")
    (ROOT / "results/FROZEN-INPUTS.sha256").write_text(
        "".join(f"{sha(ROOT / rel)}  {rel}\n" for rel in input_files()), encoding="utf-8")


def verify_manifest(path):
    seen = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        expected, rel = line.split("  ", 1)
        if rel in seen:
            raise AssertionError(f"duplicate manifest entry: {rel}")
        seen.add(rel)
        target = ROOT / rel
        if not target.is_file() or sha(target) != expected:
            raise AssertionError(f"checksum mismatch: {rel}")
    return seen


def check_archived_ledger(protocol_sha):
    folder = ROOT / "results/ledgers/target"
    events = [json.loads(line) for line in (folder / "process-events.jsonl").read_bytes().splitlines()]
    previous = "0" * 64
    for event in events:
        item = dict(event)
        claimed = item.pop("event_sha256")
        if item.get("previous_hash") != previous:
            raise AssertionError("archived ledger previous-hash mismatch")
        actual = hashlib.sha256(json.dumps(item, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if actual != claimed:
            raise AssertionError("archived ledger event hash mismatch")
        previous = claimed
    state = read(folder / "process-budget.json")
    if len(events) != state["event_count"] or previous != state["ledger_head"]:
        raise AssertionError("archived ledger snapshot/head mismatch")
    if state["frozen_protocol_sha256"] != protocol_sha or state["invocations_reserved"] != 21:
        raise AssertionError("archived ledger protocol/invocation count mismatch")
    completed = [e for e in events if e.get("event") == "completed" and e.get("protocol_sha256") == protocol_sha]
    if len(completed) != 21:
        raise AssertionError("archived ledger completed invocation count mismatch")
    receipt_hashes = {}
    for event in completed:
        rid = event["run_id"]
        receipt_path = ROOT / "frozen/runs" / rid / "receipt.json"
        if not receipt_path.is_file() or sha(receipt_path) != event["receipt_sha256"]:
            raise AssertionError(f"archived receipt/ledger mismatch: {rid}")
        receipt = read(receipt_path)
        if receipt.get("status") != "completed" or receipt.get("run_id") != rid:
            raise AssertionError(f"archived receipt status/identity mismatch: {rid}")
        for stream in ("stdout", "stderr"):
            if sha(receipt_path.parent / f"{stream}.bin") != receipt.get(f"{stream}_sha256"):
                raise AssertionError(f"captured {stream} hash mismatch: {rid}")
        receipt_hashes[rid] = event["receipt_sha256"]
    return state, receipt_hashes


def verify_live_ledger():
    # Kept opt-in because it uses the machine's canonical ledger, while the
    # default verifier checks only the committed, checksum-pinned snapshot.
    completed = subprocess.run(
        [sys.executable, str(REPO / "scripts/research_execution.py"), "verify-program",
         "--protocol-dir", str(ROOT / "frozen")], capture_output=True, text=True, check=True)
    payload = json.loads(completed.stdout)
    if payload.get("status") != "valid" or payload.get("invocations_reserved") != 21:
        raise AssertionError("canonical live-ledger verification failed")
    return payload


def verify_evidence(live=False):
    # Integrity manifests are checked before parsing any evidence artifact.
    evidence_manifest = verify_manifest(ROOT / "results/EVIDENCE-SHA256SUMS")
    input_manifest = verify_manifest(ROOT / "results/FROZEN-INPUTS.sha256")
    if evidence_manifest != set(manifest_files()) or input_manifest != set(input_files()):
        raise AssertionError("checksum manifest coverage differs from archived file set")
    # Import assessment logic only after its bytes have been covered by the
    # committed evidence manifest.
    from assessor import assess

    plan = read(ROOT / "plan/frozen-study-plan.json")
    protocol = read(ROOT / "frozen/program.json")
    protocol_sha = sha(ROOT / "frozen/program.json")
    if protocol["source_commit"] != plan["fresh_origin_main_sha"] or plan["fresh_origin_main_sha"] != plan["candidate_sha"]:
        raise AssertionError("study base identity mismatch")
    if (ROOT / "frozen/PROGRAM.sha256").read_text().split()[0] != protocol_sha:
        raise AssertionError("frozen protocol hash mismatch")
    if len([r for r in protocol["runs"] if r["phase_id"] == "campaign"]) != 16 or len(plan["run_order"]) != 16:
        raise AssertionError("expected 16 frozen target searches")

    state, receipt_hashes = check_archived_ledger(protocol_sha)
    bounded = read(ROOT / "results/final-bounded-verification.json")
    if bounded.get("status") != "valid" or bounded.get("invocations_reserved") != 21:
        raise AssertionError("archived bounded verification summary mismatch")
    bounded_receipts = {r["run_id"]: r["receipt_sha256"] for r in bounded["receipts"]}
    if bounded_receipts != receipt_hashes:
        raise AssertionError("archived bounded receipt summary mismatch")

    receipt_index = list(csv.DictReader((ROOT / "results/receipt-index.csv").open(encoding="utf-8")))
    if len(receipt_index) != 21:
        raise AssertionError("receipt index does not contain 21 invocations")
    for row in receipt_index:
        if row["receipt_sha256"] != receipt_hashes.get(row["run_id"]):
            raise AssertionError(f"receipt index mismatch: {row['run_id']}")

    winner_manifest = read(ROOT / "results/frozen-winners/freeze-manifest.json")
    frozen_rows = {r["run_id"]: r for r in winner_manifest["winners"]}
    if len(frozen_rows) != 16:
        raise AssertionError("frozen winner count mismatch")
    score_rows = []
    for task in ("A", "B"):
        score = read(ROOT / f"frozen/runs/score-task-{task}/stdout.bin")
        if score["task"] != task or len(score["rows"]) != 8:
            raise AssertionError(f"scorer rows invalid for task {task}")
        train = ROOT / f"inputs/task-{task}-training.csv"
        heldout = (ROOT / f"inputs/task-{task}-heldout.csv").read_bytes()
        for row in score["rows"]:
            run_id = row["run_id"]
            output_path = ROOT / "frozen/runs" / run_id / "stdout.bin"
            output = read(output_path)
            if output_path.read_bytes() != (ROOT / "results/frozen-winners" / f"{run_id}.json").read_bytes():
                raise AssertionError(f"winner output differs from frozen copy: {run_id}")
            if sha(output_path) != frozen_rows[run_id]["winner_output_sha256"]:
                raise AssertionError(f"frozen winner hash mismatch: {run_id}")
            if row["adapter_exit_code"] != 0 or output["equation"] != row["equation"]:
                raise AssertionError(f"scorer/winner mismatch: {run_id}")
            independent = assess(output["equation"], train, heldout, output.get("public_model_predictions"))
            if not math.isclose(independent["normalized_rmse"], row["normalized_rmse"], rel_tol=0, abs_tol=1e-14):
                raise AssertionError(f"held-out score mismatch: {run_id}")
            if independent["recovered"] is not row["recovered"]:
                raise AssertionError(f"recovery decision mismatch: {run_id}")
            pred = independent["training_prediction_check"]
            if pred["rows_compared"] != 31 or pred["mismatches"] != 0 or pred["maximum_absolute_difference"] != 0:
                raise AssertionError(f"training prediction mismatch: {run_id}")
            score_rows.append(row)
    if len(score_rows) != 16:
        raise AssertionError("score row count mismatch")
    if sum(r["arm"] == "candidate" and r["initializer_offered"] and r["initializer_admitted"] for r in score_rows) != 8:
        raise AssertionError("candidate initializer offer/admission count mismatch")
    if sum(r["arm"] == "baseline" and not r["initializer_offered"] for r in score_rows) != 8:
        raise AssertionError("baseline initializer offer count mismatch")
    if sum(bool(r["recovered"]) for r in score_rows) != 0 or not all(r["candidate_evaluations"] == 120 for r in score_rows):
        raise AssertionError("recovery or search-work totals differ from frozen record")

    post = read(ROOT / "results/postselection-model-assessment.json")
    if not post["heldout_read_after_winner_freeze"] or not post["no_new_search_or_fit"] or len(post["rows"]) != 16:
        raise AssertionError("postselection assessment provenance/count mismatch")
    post_by_id = {r["run_id"]: r for r in post["rows"]}
    for row in score_rows:
        item = post_by_id[row["run_id"]]
        output = read(ROOT / "frozen/runs" / row["run_id"] / "stdout.bin")
        if (item["initializer_equation"] != output.get("initializer_equation")
                or item["initializer_offered"] != output.get("initializer_offered")
                or item["initializer_admitted"] != output.get("admitted")):
            raise AssertionError(f"postselection initializer mismatch: {row['run_id']}")
        if output["initializer_status"] != "resource_limit" or output["initializer_work_units"] != 248:
            raise AssertionError(f"initializer completion/work mismatch: {row['run_id']}")
        if item["initializer_equation"] is not None:
            init = assess(item["initializer_equation"], ROOT / f"inputs/task-{row['task']}-training.csv",
                          (ROOT / f"inputs/task-{row['task']}-heldout.csv").read_bytes())
            if not math.isclose(init["normalized_rmse"], item["initializer_heldout"]["normalized_rmse"], rel_tol=0, abs_tol=1e-14):
                raise AssertionError(f"initializer held-out score mismatch: {row['run_id']}")
            if not math.isclose(init["normalized_rmse"], item["initializer_heldout"]["normalized_rmse"], rel_tol=0, abs_tol=1e-14):
                raise AssertionError(f"initializer recomputation mismatch: {row['run_id']}")
            if item["winner_normalized_rmse"] >= item["initializer_heldout"]["normalized_rmse"]:
                raise AssertionError(f"candidate winner did not improve held-out initializer score: {row['run_id']}")
            match = re.fullmatch(r"\(([-+0-9.eE]+) / 1\.0\)", item["initializer_equation"])
            if not match:
                raise AssertionError(f"candidate initializer is not a constant divided by one: {row['run_id']}")
            with (ROOT / f"inputs/task-{row['task']}-training.csv").open(newline="", encoding="utf-8") as stream:
                values = [float(rec["y"]) for rec in csv.DictReader(stream)]
            mean = math.fsum(values) / len(values)
            if not math.isclose(float(match.group(1)), mean, rel_tol=0, abs_tol=2e-15):
                raise AssertionError(f"candidate initializer differs from training mean: {row['run_id']}")
        elif row["arm"] != "baseline" or item["initializer_heldout"] is not None:
            raise AssertionError(f"unexpected missing initializer: {row['run_id']}")

    aggregate = read(ROOT / "frozen/runs/aggregation/stdout.bin")
    pair_summary = {}
    for task in ("A", "B"):
        outcomes = [p["outcome"] for p in aggregate["pairs"] if p["task"] == task]
        pair_summary[task] = {n: outcomes.count(n) for n in ("candidate_better", "tie", "candidate_worse", "incomplete")}
    if pair_summary != {"A": {"candidate_better": 2, "tie": 1, "candidate_worse": 1, "incomplete": 0},
                        "B": {"candidate_better": 3, "tie": 0, "candidate_worse": 1, "incomplete": 0}}:
        raise AssertionError("frozen paired outcome decisions changed")
    paired_csv = list(csv.DictReader((ROOT / "results/paired-outcomes.csv").open(encoding="utf-8")))
    aggregate_pairs = {(p["task"], int(p["seed"])): p["outcome"] for p in aggregate["pairs"]}
    if len(paired_csv) != 8:
        raise AssertionError("paired outcome table row count mismatch")
    for pair in paired_csv:
        key = (pair["task"], int(pair["seed"]))
        if pair["outcome"] != aggregate_pairs.get(key):
            raise AssertionError(f"paired outcome table differs from frozen aggregate: {key}")

    csv_rows = list(csv.DictReader((ROOT / "results/scorecard.csv").open(encoding="utf-8")))
    if len(csv_rows) != 16 or len({(r["task"], int(r["seed"]), r["arm"]) for r in csv_rows}) != 16:
        raise AssertionError("rendered scorecard row count/key mismatch")
    csv_index = {(r["task"], int(r["seed"]), r["arm"]): r for r in csv_rows}
    for row in score_rows:
        rendered = csv_index[(row["task"], row["seed"], row["arm"])]
        if rendered["equation"] != row["equation"] or not math.isclose(float(rendered["normalized_rmse"]), row["normalized_rmse"], rel_tol=0, abs_tol=1e-14):
            raise AssertionError(f"rendered scorecard mismatch: {row['run_id']}")
    a_seed_pair = (float(csv_index[("A", 202612031, "candidate")]["normalized_rmse"])
                   - float(csv_index[("A", 202612031, "baseline")]["normalized_rmse"]))
    if not 1e-12 < a_seed_pair < 1.2e-12:
        raise AssertionError("A/202612031 precision-sensitive paired difference was lost")

    result = {"status": "valid", "protocol_sha256": protocol_sha,
              "archived_ledger_head": state["ledger_head"], "verified_bounded_invocations": 21,
              "target_searches": 16, "captured_winners": len(frozen_rows), "score_rows": len(score_rows),
              "training_prediction_mismatches": 0, "pair_summary": pair_summary,
              "initializer_offered": {"baseline": 0, "candidate": 8},
              "candidate_initializers_improved_heldout": 8,
              "candidate_initializers_training_mean_over_one": 8,
              "A_202612031_candidate_minus_baseline_error": a_seed_pair,
              "recoveries": {"baseline": 0, "candidate": 0}, "verification_mode": "committed_archive_read_only"}
    if live:
        result["live_canonical_ledger"] = verify_live_ledger()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifests", action="store_true",
                        help="maintenance operation: regenerate both committed checksum manifests")
    parser.add_argument("--verify-live-ledger", action="store_true",
                        help="also invoke the machine's canonical bounded-process ledger verifier")
    args = parser.parse_args()
    if args.write_manifests:
        write_manifests()
        print("checksum manifests updated; run default verification to validate the archive")
        return
    print(json.dumps(verify_evidence(args.verify_live_ledger), sort_keys=True))


if __name__ == "__main__":
    main()
