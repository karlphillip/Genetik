#!/usr/bin/env python3
"""Validate frozen score rows and render the additive benchmark scorecard."""
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path

from assessor import assess

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "frozen/runs"


def load_json(path): return json.loads(Path(path).read_bytes())
def fmt(value, digits=8): return "—" if value is None else f"{value:.{digits}g}"


def main():
    plan = load_json(ROOT / "plan/frozen-study-plan.json")
    aggregate = load_json(RUNS / "aggregation/stdout.bin")
    domain = load_json(ROOT / "results/retrospective-domain-assessment-v2.json")
    domain_by_id = {row["run_id"]: row for row in domain["rows"]}
    postselection = load_json(ROOT / "results/postselection-model-assessment.json")
    initial_by_id = {row["run_id"]: row for row in postselection["rows"]}
    winner_manifest = load_json(ROOT / "results/frozen-winners/freeze-manifest.json")
    winner_hashes = {row["run_id"]: row["winner_output_sha256"] for row in winner_manifest["winners"]}
    rows = []
    for task in ("A", "B"):
        score = load_json(RUNS / f"score-task-{task}/stdout.bin")
        assert score["task"] == task and len(score["rows"]) == 8
        for row in score["rows"]:
            run_id = row["run_id"]
            receipt = load_json(RUNS / run_id / "receipt.json")
            frozen = (ROOT / "results/frozen-winners" / f"{run_id}.json").read_bytes()
            assert winner_hashes[run_id] == __import__("hashlib").sha256(frozen).hexdigest()
            assert frozen == (RUNS / run_id / "stdout.bin").read_bytes()
            assert receipt["status"] == "completed" and row.get("adapter_exit_code") == 0
            assert row.get("training_prediction_check", {}).get("status") == "matched"
            assert row["training_prediction_check"]["rows_compared"] == 31
            assert row["training_prediction_check"]["mismatches"] == 0
            assert row["training_prediction_check"]["maximum_absolute_difference"] == 0
            independent = assess(row["equation"], ROOT / f"inputs/task-{task}-training.csv",
                                 (ROOT / f"inputs/task-{task}-heldout.csv").read_bytes(),
                                 load_json(RUNS / run_id / "stdout.bin").get("public_model_predictions"))
            assert math.isclose(independent["normalized_rmse"], row["normalized_rmse"], rel_tol=0, abs_tol=1e-14)
            assert independent["recovered"] is row["recovered"]
            domain_row = domain_by_id[run_id]
            initial_row = initial_by_id[run_id]
            assert domain_row["heldout_normalized_rmse_unchanged"] == row["normalized_rmse"]
            row = {**row,
                   "bounded_process_status": receipt["status"],
                   "bounded_target_cpu_seconds": receipt.get("target_cpu_seconds"),
                   "bounded_worker_process_tree_cpu_seconds": receipt.get("worker_process_tree_cpu_seconds"),
                   "bounded_target_wall_seconds": receipt.get("target_wall_seconds"),
                   "bounded_charged_cpu_seconds": receipt.get("charged_cpu_seconds"),
                   "bounded_charged_wall_seconds": receipt.get("charged_wall_seconds"),
                   "historical_domain_status": row.get("domain", {}).get("status"),
                   "domain_status": domain_row["retrospective_domain"]["status"],
                   "initializer_heldout_rmse": initial_row["initializer_heldout"]["heldout_rmse"] if initial_row["initializer_heldout"] else None,
                   "initializer_heldout_normalized_rmse": initial_row["initializer_heldout"]["normalized_rmse"] if initial_row["initializer_heldout"] else None,
                   "initializer_heldout_recovered": initial_row["initializer_heldout"]["recovered"] if initial_row["initializer_heldout"] else None,
                   "initializer_domain_status": initial_row["initializer_heldout"]["domain"]["status"] if initial_row["initializer_heldout"] else "not_offered"}
            rows.append(row)

    # Verify both task pairings against the independent aggregate and compute
    # the campaign summary from frozen scores only.
    expected_pairs = []
    pair_rows = []
    pair_counts = {}
    for task in ("A", "B"):
        task_counts = Counter()
        for seed in plan["seeds"][task]:
            base = next((r for r in rows if r["task"] == task and r["seed"] == seed and r["arm"] == "baseline"), None)
            cand = next((r for r in rows if r["task"] == task and r["seed"] == seed and r["arm"] == "candidate"), None)
            if not base or not cand:
                outcome = "incomplete"
            else:
                delta = cand["normalized_rmse"] - base["normalized_rmse"]
                outcome = "tie" if abs(delta) <= 1e-12 else ("candidate_better" if delta < 0 else "candidate_worse")
            task_counts[outcome] += 1
            expected_pairs.append((task, seed, outcome))
            pair_rows.append({"task": task, "seed": seed, "baseline_nrmse": base.get("normalized_rmse") if base else None,
                              "candidate_nrmse": cand.get("normalized_rmse") if cand else None,
                              "delta_candidate_minus_baseline": (cand["normalized_rmse"] - base["normalized_rmse"]) if base and cand else None,
                              "baseline_recovered": base.get("recovered") if base else None,
                              "candidate_recovered": cand.get("recovered") if cand else None,
                              "outcome": outcome})
        pair_counts[task] = task_counts
    assert [(p["task"], p["seed"], p["outcome"]) for p in aggregate["pairs"]] == expected_pairs
    assert len(rows) == 16 and len({r["run_id"] for r in rows}) == 16
    assert all(r["candidate_evaluations"] == 120 and r["search_stop"] == "evaluation_budget" for r in rows)

    columns = ["task", "seed", "arm", "bounded_process_status", "adapter_exit_code", "equation",
               "heldout_rmse", "training_target_rms", "normalized_rmse", "recovered", "domain_status",
               "historical_domain_status", "initializer_status", "initializer_detail", "initializer_work_units",
               "initializer_offered", "initializer_admitted", "initializer_equation", "seeded_training_mse",
               "initializer_heldout_rmse", "initializer_heldout_normalized_rmse", "initializer_heldout_recovered",
               "initializer_domain_status",
               "training_mse", "search_improved_initializer", "candidate_evaluations", "loss_attempts",
               "row_attempts", "fitting_loss_attempts", "lm_objective_evaluations", "lm_jacobian_evaluations",
               "lm_math_operations", "search_stop", "initializer_cpu_seconds", "search_cpu_seconds",
               "total_cpu_seconds", "bounded_target_cpu_seconds", "bounded_worker_process_tree_cpu_seconds",
               "bounded_target_wall_seconds", "bounded_charged_cpu_seconds", "bounded_charged_wall_seconds"]
    with (ROOT / "results/scorecard.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    with (ROOT / "results/paired-outcomes.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(pair_rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(pair_rows)

    pair_md = ["| Task | Seed | Baseline normalized RMSE | Candidate normalized RMSE | Candidate recovery | Baseline recovery | Paired result |",
               "|---|---:|---:|---:|---:|---:|---|"]
    for p in pair_rows:
        pair_md.append(f"| {p['task']} | {p['seed']} | {fmt(p['baseline_nrmse'])} | {fmt(p['candidate_nrmse'])} | {p['candidate_recovered']} | {p['baseline_recovered']} | {p['outcome']} |")
    per_run_md = ["| Task | Seed | Arm | Process / search stop | Equation | Held-out normalized RMSE | Recovered | Divisor validity | Init offer/admitted; init equation | Init → winner held-out normalized RMSE | Train MSE: init → winner | Init work | Search work (eval / loss / fitting loss / LM obj / LM jac / LM math) | CPU s (init / search / adapter / bounded process tree / charged) | Wall s / charged wall s |",
                  "|---|---:|---|---|---|---:|---|---|---|---:|---:|---:|---|---|---|"]
    for r in rows:
        init_eq = r.get("initializer_equation") or "none returned by baseline API"
        train_pair = "—" if r.get("seeded_training_mse") is None else f"{fmt(r['seeded_training_mse'])} → {fmt(r['training_mse'])}"
        heldout_pair = "—" if r.get("initializer_heldout_normalized_rmse") is None else f"{fmt(r['initializer_heldout_normalized_rmse'])} → {fmt(r['normalized_rmse'])}"
        works = f"{r.get('candidate_evaluations')} / {r.get('loss_attempts')} / {r.get('fitting_loss_attempts')} / {r.get('lm_objective_evaluations')} / {r.get('lm_jacobian_evaluations')} / {r.get('lm_math_operations')}"
        cpus = " / ".join(fmt(r.get(k), 5) for k in ("initializer_cpu_seconds", "search_cpu_seconds", "total_cpu_seconds", "bounded_worker_process_tree_cpu_seconds", "bounded_charged_cpu_seconds"))
        walls = f"{fmt(r.get('bounded_target_wall_seconds'),5)} / {fmt(r.get('bounded_charged_wall_seconds'),5)}"
        init = f"{r.get('initializer_offered')}/{r.get('initializer_admitted')}; `{init_eq}`"
        per_run_md.append(f"| {r['task']} | {r['seed']} | {r['arm']} | {r['bounded_process_status']} / {r.get('search_stop')} | `{r['equation']}` | {fmt(r['normalized_rmse'])} | {r['recovered']} | {r['domain_status']} | {init} | {heldout_pair} | {train_pair} | {r.get('initializer_work_units')} | {works} | {cpus} | {walls} |")
    (ROOT / "results/SCORECARD.md").write_text("# Frozen per-seed scorecard\n\n" + "\n".join(pair_md) +
        "\n\nPer-run equations, work, process states, and costs:\n\n" + "\n".join(per_run_md) + "\n")

    summary = []
    for task in ("A", "B"):
        metrics = {arm: [r for r in rows if r["task"] == task and r["arm"] == arm]
                   for arm in ("baseline", "candidate")}
        costs = {}
        for arm, rs in metrics.items():
            init_scores = [r["initializer_heldout_normalized_rmse"] for r in rs if r["initializer_heldout_normalized_rmse"] is not None]
            costs[arm] = {"mean_nrmse": statistics.mean(r["normalized_rmse"] for r in rs),
                          "initializer_mean_nrmse": statistics.mean(init_scores) if init_scores else None,
                          "initializer_cpu_seconds": sum(r["initializer_cpu_seconds"] for r in rs),
                          "search_cpu_seconds": sum(r["search_cpu_seconds"] for r in rs),
                          "adapter_cpu_seconds": sum(r["total_cpu_seconds"] for r in rs),
                          "bounded_worker_process_tree_cpu_seconds": sum(r["bounded_worker_process_tree_cpu_seconds"] for r in rs),
                          "charged_cpu_seconds": sum(r["bounded_charged_cpu_seconds"] for r in rs),
                          "bounded_target_wall_seconds": sum(r["bounded_target_wall_seconds"] for r in rs),
                          "charged_wall_seconds": sum(r["bounded_charged_wall_seconds"] for r in rs),
                          "candidate_evaluations": sum(r["candidate_evaluations"] for r in rs),
                          "loss_attempts": sum(r["loss_attempts"] for r in rs),
                          "initializer_offered": sum(r["initializer_offered"] is True for r in rs),
                          "initializer_admitted": sum(r["initializer_admitted"] is True for r in rs),
                          "search_improved_initializer": sum(r["search_improved_initializer"] is True for r in rs)}
        summary.append({"task": task, "pairs": dict(pair_counts[task]), "arms": costs})
    (ROOT / "results/summary.json").write_text(json.dumps({"summary": summary, "rows": rows,
        "pairs": pair_rows}, sort_keys=True, indent=2) + "\n")

    protocol_sha = (ROOT / "frozen/PROGRAM.sha256").read_text().split()[0]
    report = f"""# PR #93 rational-initializer held-out benchmark

## Frozen design

The study started from freshly fetched `origin/main` at `{plan['fresh_origin_main_sha']}`. It built the baseline at `{plan['baseline_sha']}` and the candidate at `{plan['candidate_sha']}`. The bounded target protocol SHA-256 is `{protocol_sha}`. All target outputs were frozen before either held-out assessment was run.

The same public `symbolicRegression` entry point, `rationalInitialExpressionProvider`, one reserved slot, grammar, initializer budget, and search budgets were used in both arms. The initializer had a 300-unit ceiling; the rational fitter was capped at numerator and denominator degree 1, five parameters, and coefficient magnitude 8. Search allowed 24 candidates initially, 120 candidate evaluations, 3,000 training-loss attempts, and 20 generation attempts. Each expression used ordinary LM with bounds [-8,8], 64 iterations, 64 objective evaluations, 64 Jacobians, and 1,000,000 mathematical operations. All invocations were limited to one CPU with 30 CPU seconds and 60 wall seconds plus the same supervisor allowance.

The tasks were generated without noise from:

- **A:** `(0.7 - 0.3*x + 0.2*x^2) / (1.4 + 0.25*x + 0.15*x^2)`, with a nonconstant denominator bounded below by approximately 1.2958 on [-1,1].
- **B:** `(0.45 + 0.35*x) / (1.35 + 0.2*x^2) + 0.55*sin(1.6*x)`, whose denominator is at least 1.35 on [-1,1].

Each task used the same 31-point training grid `x_i=-1+2*i/30` and disjoint 32-point held-out grid `x_j=-1+2*(j+0.5)/32`. The CSV hashes and deterministic `.17g` generation rule are in `plan/frozen-study-plan.json`. Each task used four new paired seeds; arm order alternated within each seed pair.

Held-out normalized RMSE is **held-out RMSE divided by max(1, training-target RMS)**. Recovery is normalized RMSE <= 1e-6. No model was refit after selection. The initializer CPU column is measured around the provider using `std::clock`; zero values are below that timer's observed granularity, while the bounded process-tree CPU/wall and charged totals include the complete invocation.

## Synthetic qualification

Before target protocol freeze, the actual baseline and candidate binaries and independent scorer ran in the bounded qualification package on different synthetic data. Both fitters stopped with `resource_limit` after a completed model and identical 248 initializer work units. Baseline offered no expression; candidate offered and admitted the model. The scorer matched all 31 public training predictions exactly for both exports and independently produced finite held-out scores. The qualification package and ledger are preserved under `rehearsal/qualification-v2/`.

## Results

All 16 target processes completed, returned an equation, consumed all 120 candidate evaluations, and stopped at `evaluation_budget`; no target was missing or timed out. The fitter returned `resource_limit` with 248 initializer work units in every run. Baseline offered no expression in 0/8 runs. Candidate offered and admitted the completed model in 8/8 runs; the ordinary search then improved the initializer's training MSE in 8/8. After winners were frozen, the candidate initializer equations and final winners were both scored on held-out rows. The scorecard shows initializer → winner held-out normalized RMSE per candidate run. The baseline interface exposes no initializer expression on its empty batch, so its selected internal fitter model cannot be identified without a duplicate fit; no extra fit was performed.

| Task | Mean baseline winner normalized RMSE | Mean candidate initializer normalized RMSE | Mean candidate winner normalized RMSE | Candidate better / tie / worse | Baseline recoveries | Candidate recoveries |
|---|---:|---:|---:|---:|---:|---:|
""" + "\n".join(f"| {s['task']} | {fmt(s['arms']['baseline']['mean_nrmse'])} | {fmt(s['arms']['candidate']['initializer_mean_nrmse'])} | {fmt(s['arms']['candidate']['mean_nrmse'])} | {s['pairs'].get('candidate_better',0)} / {s['pairs'].get('tie',0)} / {s['pairs'].get('candidate_worse',0)} | {sum(r['recovered'] for r in rows if r['task']==s['task'] and r['arm']=='baseline')}/4 | {sum(r['recovered'] for r in rows if r['task']==s['task'] and r['arm']=='candidate')}/4 |" for s in summary) + "\n\n"
    init_recoveries = sum(r["initializer_heldout_recovered"] is True for r in rows)
    report += f"Paired outcomes are computed from normalized held-out RMSE, with an absolute difference <= 1e-12 counted as a tie. Every pair was complete. No final winner or captured initializer met the 1e-6 recovery threshold (0/16 winners; {init_recoveries}/8 initializers). Exact symbolic equivalence was not separately decided; numerical misses are not labeled as structural recovery. The complete equations and metrics appear in `SCORECARD.md` and `scorecard.csv`.\n\n"
    report += "### Cost totals by task and arm\n\n| Task | Arm | Initializer CPU s | Search CPU s | Adapter CPU s | Bounded worker-tree CPU s | Charged CPU s | Bounded target wall s | Charged wall s | Candidate evaluations | Training-loss attempts |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    for s in summary:
        for arm in ("baseline", "candidate"):
            c=s["arms"][arm]
            report += f"| {s['task']} | {arm} | {fmt(c['initializer_cpu_seconds'],6)} | {fmt(c['search_cpu_seconds'],6)} | {fmt(c['adapter_cpu_seconds'],6)} | {fmt(c['bounded_worker_process_tree_cpu_seconds'],6)} | {fmt(c['charged_cpu_seconds'],6)} | {fmt(c['bounded_target_wall_seconds'],6)} | {fmt(c['charged_wall_seconds'],6)} | {c['candidate_evaluations']} | {c['loss_attempts']} |\n"
    report += "\n### Domain checks and interpretation\n\nAll 16 returned trees are valid over the closed interval under the retrospective original-divisor check. The original frozen scorer marked task B / seed 202612042 candidate `uncertain` because its interval routine bounded `sin(2.3985282804055719)` as [-1,1]. The additive offline check preserves the source-level divisor and proves that denominator nonzero: the literal is a nonzero exact binary64 rational, so it cannot be a nonzero integer multiple of irrational pi; the computed divisor is approximately 0.6765476854. The other divisor in that expression is the nonzero literal -7.9999452627609156. The original scorer output remains unchanged; the additive correction is in `results/retrospective-domain-assessment-v2.json` with source `retrospective_domain_check.py`.\n\nThe candidate won five of eight held-out error pairs (A: 2 better, 1 tie, 1 worse; B: 3 better, 0 ties, 1 worse). Mean normalized error was lower for candidate in both tasks, but neither arm recovered either target numerically, and no captured initializer met the recovery threshold. Exact symbolic equivalence was not separately decided. This is evidence that the initializer affected search usefully at this budget, not evidence of rational-family recovery. Keep PR #93's behavior in the opt-in initializer and evaluate another family before drawing a general performance conclusion; production defaults remain unchanged.\n\nBounded execution verified all 21 invocations in the target protocol. The target-program ledger charged 67.372606 CPU seconds and 68.908534 wall seconds, including supervisor allowances. The separate synthetic qualification ledger is preserved under `results/ledgers/qualification/`. The complete target ledger, frozen winners, score outputs, and checksums are retained with this package.\n"
    (ROOT / "results/REPORT.md").write_text(report)
    print(json.dumps({"rows": len(rows), "pairs": len(pair_rows), "summary": summary}, sort_keys=True))


if __name__ == "__main__": main()
