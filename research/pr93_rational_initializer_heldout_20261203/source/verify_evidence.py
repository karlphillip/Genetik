#!/usr/bin/env python3
"""Offline integrity and score verification; it never invokes a fitter."""
import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "source"))
from assessor import assess


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path): return json.loads(Path(path).read_bytes())


def receipt_index(program, destination):
    rows = []
    for spec in program["runs"]:
        run_id = spec["run_id"]
        folder = ROOT / "frozen/runs" / run_id
        receipt = read(folder / "receipt.json")
        rows.append({"run_id": run_id, "phase_id": spec["phase_id"], "process_status": receipt["status"],
                     "returncode": receipt.get("returncode"), "cpu_seconds": receipt.get("cpu_seconds"),
                     "worker_tree_cpu_seconds": receipt.get("worker_process_tree_cpu_seconds"),
                     "target_wall_seconds": receipt.get("target_wall_seconds"),
                     "charged_cpu_seconds": receipt.get("charged_cpu_seconds"),
                     "charged_wall_seconds": receipt.get("charged_wall_seconds"),
                     "stdout_sha256": receipt.get("stdout_sha256"),
                     "stderr_sha256": receipt.get("stderr_sha256"),
                     "receipt_sha256": sha(folder / "receipt.json")})
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    return rows


def make_checksum_manifest():
    files = set()
    for folder in ("source", "inputs", "rehearsal", "plan", "frozen", "results", "logs"):
        for path in (ROOT / folder).rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts: continue
            rel = path.relative_to(ROOT).as_posix()
            if rel.endswith(("EVIDENCE-SHA256SUMS", "FROZEN-INPUTS.sha256")): continue
            files.add(rel)
    lines = [f"{sha(ROOT / rel)}  {rel}" for rel in sorted(files)]
    (ROOT / "results/EVIDENCE-SHA256SUMS").write_text("\n".join(lines) + "\n")
    inputs = ["plan/frozen-study-plan.json", "plan/bounded-program.json", "frozen/program.json",
              "frozen/PROGRAM.sha256", "source/generate_inputs.py"]
    inputs += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "inputs").glob("*.csv"))]
    (ROOT / "results/FROZEN-INPUTS.sha256").write_text(
        "\n".join(f"{sha(ROOT / rel)}  {rel}" for rel in inputs) + "\n")


def verify_checksums(path):
    for line in Path(path).read_text().splitlines():
        expected, rel = line.split("  ", 1)
        if sha(ROOT / rel) != expected: raise AssertionError(f"checksum mismatch: {rel}")


def main():
    plan = read(ROOT / "plan/frozen-study-plan.json")
    protocol = read(ROOT / "frozen/program.json")
    frozen_sha = (ROOT / "frozen/PROGRAM.sha256").read_text().split()[0]
    assert protocol["source_commit"] == plan["fresh_origin_main_sha"]
    assert plan["fresh_origin_main_sha"] == plan["candidate_sha"]
    assert frozen_sha == sha(ROOT / "frozen/program.json")
    assert len([r for r in protocol["runs"] if r["phase_id"] == "campaign"]) == 16
    assert len(plan["run_order"]) == 16

    # Verify the bounded pipeline with its pinned runtime. This is a read-only
    # receipt/ledger check and does not execute target processes.
    verified = subprocess.run([sys.executable, str(REPO / "scripts/research_execution.py"),
                               "verify-program", "--protocol-dir", str(ROOT / "frozen")],
                              capture_output=True, text=True, check=True)
    verification = json.loads(verified.stdout)
    assert verification["status"] == "valid" and verification["invocations_reserved"] == 21
    (ROOT / "results/final-bounded-verification.json").write_text(
        json.dumps(verification, sort_keys=True, indent=2) + "\n")

    # Preserve a compact receipt index and independently recalculate every
    # frozen held-out score and public training-prediction vector.
    receipts = receipt_index(protocol, ROOT / "results/receipt-index.csv")
    assert len(receipts) == 21 and all(row["process_status"] == "completed" for row in receipts)
    winner_manifest = read(ROOT / "results/frozen-winners/freeze-manifest.json")
    frozen_rows = {r["run_id"]: r for r in winner_manifest["winners"]}
    score_rows = []
    for task in ("A", "B"):
        score = read(ROOT / f"frozen/runs/score-task-{task}/stdout.bin")
        assert score["task"] == task and len(score["rows"]) == 8
        train = ROOT / f"inputs/task-{task}-training.csv"
        heldout = (ROOT / f"inputs/task-{task}-heldout.csv").read_bytes()
        for row in score["rows"]:
            run_id = row["run_id"]
            output_path = ROOT / f"frozen/runs/{run_id}/stdout.bin"
            output = read(output_path)
            assert output_path.read_bytes() == (ROOT / f"results/frozen-winners/{run_id}.json").read_bytes()
            assert sha(output_path) == frozen_rows[run_id]["winner_output_sha256"]
            assert row["adapter_exit_code"] == 0 and output["equation"] == row["equation"]
            independently_scored = assess(output["equation"], train, heldout,
                                           output.get("public_model_predictions"))
            assert math.isclose(independently_scored["normalized_rmse"], row["normalized_rmse"],
                                rel_tol=0, abs_tol=1e-14)
            assert independently_scored["recovered"] is row["recovered"]
            check = independently_scored["training_prediction_check"]
            assert check["rows_compared"] == 31 and check["mismatches"] == 0
            assert check["maximum_absolute_difference"] == 0
            score_rows.append(row)
    assert len(score_rows) == 16
    assert sum(r["arm"] == "candidate" and r["initializer_offered"] is True and r["initializer_admitted"] is True for r in score_rows) == 8
    assert sum(r["arm"] == "baseline" and r["initializer_offered"] is False for r in score_rows) == 8
    assert sum(bool(r["recovered"]) for r in score_rows) == 0
    assert all(r["candidate_evaluations"] == 120 for r in score_rows)

    # Verify the separate post-selection scoring of each available initializer.
    post = read(ROOT / "results/postselection-model-assessment.json")
    assert post["heldout_read_after_winner_freeze"] is True and post["no_new_search_or_fit"] is True
    assert len(post["rows"]) == 16
    post_by_id = {r["run_id"]: r for r in post["rows"]}
    for row in score_rows:
        item = post_by_id[row["run_id"]]
        output = read(ROOT / f"frozen/runs/{row['run_id']}/stdout.bin")
        assert item["initializer_equation"] == output.get("initializer_equation")
        assert item["initializer_offered"] == output.get("initializer_offered")
        assert item["initializer_admitted"] == output.get("admitted")
        if item["initializer_equation"] is not None:
            init = assess(item["initializer_equation"], ROOT / f"inputs/task-{row['task']}-training.csv",
                          (ROOT / f"inputs/task-{row['task']}-heldout.csv").read_bytes())
            assert math.isclose(init["normalized_rmse"], item["initializer_heldout"]["normalized_rmse"],
                                rel_tol=0, abs_tol=1e-14)
            assert init["recovered"] is item["initializer_heldout"]["recovered"]
        else:
            assert row["arm"] == "baseline" and item["initializer_heldout"] is None

    aggregate = read(ROOT / "frozen/runs/aggregation/stdout.bin")
    pair_summary = {}
    for task in ("A", "B"):
        outcomes = [p["outcome"] for p in aggregate["pairs"] if p["task"] == task]
        pair_summary[task] = {name: outcomes.count(name) for name in
                              ("candidate_better", "tie", "candidate_worse", "incomplete")}
    assert pair_summary["A"] == {"candidate_better": 2, "tie": 1, "candidate_worse": 1, "incomplete": 0}
    assert pair_summary["B"] == {"candidate_better": 3, "tie": 0, "candidate_worse": 1, "incomplete": 0}

    # The rendered CSV remains a one-to-one projection of frozen scorer rows.
    csv_rows = list(csv.DictReader((ROOT / "results/scorecard.csv").open(encoding="utf-8")))
    assert len(csv_rows) == 16
    csv_index = {(r["task"], int(r["seed"]), r["arm"]): r for r in csv_rows}
    assert len(csv_index) == 16
    for row in score_rows:
        rendered = csv_index[(row["task"], row["seed"], row["arm"])]
        assert rendered["equation"] == row["equation"]
        assert math.isclose(float(rendered["normalized_rmse"]), row["normalized_rmse"], rel_tol=0, abs_tol=1e-14)
        assert int(rendered["candidate_evaluations"]) == row["candidate_evaluations"]
    scorecard = (ROOT / "results/SCORECARD.md").read_text()
    for row in score_rows:
        assert f"| {row['task']} | {row['seed']} | {row['arm']} |" in scorecard
        assert f"`{row['equation']}`" in scorecard

    make_checksum_manifest()
    verify_checksums(ROOT / "results/EVIDENCE-SHA256SUMS")
    verify_checksums(ROOT / "results/FROZEN-INPUTS.sha256")
    result = {"status": "valid", "protocol_sha256": frozen_sha,
              "verified_bounded_invocations": 21, "target_searches": 16,
              "captured_winners": len(frozen_rows), "score_rows": len(score_rows),
              "training_prediction_mismatches": 0, "pair_summary": pair_summary,
              "recoveries": {"baseline": 0, "candidate": 0},
              "checksum_files": ["results/EVIDENCE-SHA256SUMS", "results/FROZEN-INPUTS.sha256"]}
    (ROOT / "results/offline-verification.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    make_checksum_manifest()
    verify_checksums(ROOT / "results/EVIDENCE-SHA256SUMS")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__": main()
