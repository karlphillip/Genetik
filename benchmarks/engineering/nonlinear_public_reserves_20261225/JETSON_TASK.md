# Proposed public search comparison

Only run on Karl's new prospective approval. Fetch the supplied investigation branch and investigation/nonlinear-reserved-starts-results-20261225 at 429d8b5f339577f6634e24c33730a7810e1e97a4 directly from karlphillip/Genetik. Keep both unchanged. Publish a new, sanitized results branch from current origin/main. No PR, merge, production edits, changes to services, formal campaigns or real assessment data.

## Before execution

Read README.md and reproduce all its checks. Use the supplied branch's unmodified Genetik headers from 28e9be6b5f930e6ea876e6fa4800df934cc769fb. Verify the header tree. Preserve the earlier evidence. Verify the 360-row recount, the corner failures, and the seeded random-control draw table. If feasible, cross-check the actual supplemental operator records in the old screens archive. No need to rerun earlier research.

Inspect the supplied code and independently qualify the harness. Exercise the runner and scoring join on disposable non-schedule fixtures, including an over-limit case and a nonfinite prediction. Check that the ordinary B comparator actually enters final refinement on a non-exact fixture. Check numerical equality between emitted training MSE and native rescoring, exact protected D/P/R agreement, malformed input failure, and accounting. Correct routine tooling defects before the schedule. Record changes. Freeze a local plan and source hashes before issuing any fresh training ID. Do not select settings from fresh outcomes.

## Fixed comparison

Use schedule.tsv as supplied. Verify no study-ID or split-seed collision with earlier comparisons. The 96 exponential-product datasets balance the three variable pairs and the 24 log/radical cases are guardrails. Input columns are ordinary numeric values. The trial executable must not see the target expression, family label, product location or held-out rows. The scorer runs only after all selection outputs are frozen.

Run B/D/P/R in the scheduled order in four separate CLI processes per ID. B uses the released search and final refinement, ending evolution through the phase maximum near 5.55 process seconds. D/P/R use independent 20-generation public searches, the same released final refinement and a guarded training-only postprocessor on committed populations. P and R preserve D and may use up to two reserve fits at 128 attempts each. F is for the fixed-work contract only. Never substitute archived proposal traces. Do not reuse a search across arms. Keep every failure in the denominator. Preserve the native search incumbent, engine, protected choice, fit history, selected expression, work and timing records.

Proposed total allowance is 3,200 local CPU-seconds and 4,500 elapsed seconds for all numerical work, including verification, failed attempts, timing, scoring and analysis. Compilation and source preparation are separate. At most 120 new datasets and 480 scheduled searches, no retries. Track total process-tree CPU and elapsed with an outer meter. Bound the runner to the smaller of 3,000 CPU / 4,100 elapsed and the remaining authorization after reserving 100 CPU / 180 elapsed for completion. Allow for supervisor overhead. Do not launch partial blocks if the reserve cannot be met. No new system infrastructure.

Use absolute paths. D is this directory, B the verified binary directory, O a new output directory and S an absent score file outside it. Set CPU and WALL to the computed runner limits.

~~~bash
python3 -B "$D/runner.py" run --bin "$B" --out "$O" --cpu "$CPU" --wall "$WALL"
python3 -B "$D/runner.py" score --bin "$B" --out "$O" --scores "$S"
python3 -B "$D/analysis.py" "$S" > "$B/summary.json"
~~~

Record elapsed and actual user plus system CPU per arm, and process-tree totals. The common six-second CPU ceiling includes startup, input, GA, all fitting, screening and output. Data generation, independent scoring and reporting are chargeable to the outer allowance. Enforce all recorded CPU limits. If operationally incomplete, retain all evidence and make no pass claim. Never replay a completed scientific ID to fix reporting.

## Decision

A hit requires all three MSEs at most 1e-24, finite values, valid axis and joint-corner probes and completion within six CPU seconds. Report 1e-12 too. Primary comparisons on exponential products are P versus B, D and R, two-sided exact sign tests with Holm correction across all three. Require positive gains and adjusted p below 0.05 for each, at least eight net wins versus D, no loss of any D qualified 1e-12 hit, no newly invalid winner versus D, log/radical count at least as high as each comparator, complete runs and aggregate P CPU no more than 1.15 times D. Recompute independently and reconcile analysis.py. Do not count invalid scores as zero error.

Add paired dataset-bootstrap intervals, disagreements by product location and random operator, actual trigger and reserve rates, overhead and work per stage, nodes, error distributions and invalid-output details. Separately report unmodified B versus the pre-postprocessing search incumbents. Check wrong-law controls and apply the existing one-sided interval witness checker to selected expressions within the correct boxes. Record target strings using the assigned input permutation. Numerical fit and mathematical identity must remain separate.

Return the branch name, full SHA, reproducible commands, checksums, retained raw outcomes and recommendation. Even a pass warrants review of the public API design before any production change.
