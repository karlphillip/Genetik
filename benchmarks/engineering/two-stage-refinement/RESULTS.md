# Two-stage constant refinement benchmark

## Summary

A training-selected final refinement stage recovers already generated structures within the existing 12,000 training-loss-attempt cap. On the original 10 paired seeds, it added 20 numerical recoveries across polynomial, compound and transcendental tasks (1/30 to 21/30), while preserving all per-workload baseline recovery counts. The independent 10-seed confirmation added 15 recoveries (2/30 to 17/30). Compound and transcendental gains replicated. Polynomial confirmation held recovery at 2/10 but had 54.5% higher median test MSE than baseline; this is a material unfavorable case and limits the generalization claim. Numerical recovery is not proof of symbolic equivalence.

Configuration B (extended fitting from observed coefficients) beat the more complex C multi-start comparison: C added 6 starts per run, did not improve on B for the same training selection objective on any difficult-workload pair, and reduced the original transcendental recovery from 8/10 to 7/10 and confirmation compound from 10/10 to 9/10. The maintainable candidate is therefore B only. The improvement is opt-in. Baseline remains unchanged.

## Workloads and settings

All data are deterministic synthetic samples; target equations were used only to generate rows and define the pre-existing recovery metric, never injected into the initializer. Training has 32 rows for linear, 96 otherwise; the held-out independent synthetic grid has 41 rows. Training `x0=-1.5+3i/(n-1)`; polynomial `x1=-1+2*((37i mod n)/(n-1))`. Test uses `x0=-1.47+2.94*(i+0.37)/41`, and polynomial `x1=-0.93+1.86*((19i+7) mod 41)/40`. Targets: `1.5*x0-.75`; `.5*x0^2+1.25*x1-.5`; `(1.7*x0+.7)*(x0-1.2)`; `sin(1.2*x0)+.3`.

Search: population 48, 2 elites, maximum 30 generation attempts / 1,488 candidates, grammar init depth 4, expression limits 31 nodes/depth 6/|constant|≤2; standard `+,-,*`, plus `sin,cos` for the transcendental workload. Generation constant fitting uses coordinate search, bounds [-2,2], 4 sweeps, 64 proposals and 64 loss attempts per fit; implicit defaults are step 1 and minimum step 1e-8. Strict optimized build: GCC 13.3.0, AArch64 Cortex-A78AE Jetson, `-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off`. Recovery means both training and independent test MSE ≤1e-4.

A uses 12,000 search loss attempts. B and C reserve up to 1,200 attempts and run evolution with a 10,800 attempt cap. B selects up to three distinct constant-erased structures from committed populations, ranked by training MSE then structural key; each gets one existing-coefficient start and a deterministic 400-attempt slot (actual usage may stop early). C uses the same evolutionary RNG trajectory and archive; each structure receives observed, all-.5 and alternating ±1 starts with equal deterministic allocation across 1,200. Alternative starts are only an experimental comparator and do not perturb the evolutionary RNG. Both fits use [-2,2], initial step .5, minimum step 1e-10, up to 128 sweeps and 8,192 proposals. This intentionally increases local-optimizer sweep/proposal limits; loss-attempt ceiling remains combined at 12,000. Search stops early when exact-fit/other stopping conditions occur. A zero-training-loss incumbent skips final fitting because prediction losses are nonnegative and no strictly better training score exists.

The 10 original seeds are 61001–61010. Confirmation seeds 61011–61020 were fixed before measurement and used no tuning. Config order alternates ABC/CBA by paired seed. Each run uses the same source, inputs, compiler and flags. Baseline A matches the prior archived baseline outcomes/work/RNG digests; B and C have identical search outcomes/work/RNG through refinement. Diagnostic generation snapshots matched ordinary outcomes and RNG.

## Original paired seed set

| Workload | Recoveries A/B/C | Median test MSE A/B/C | Median CPU ratio A/B (IQR) | Median elapsed ratio A/B (IQR) | B median fit loss attempts | B final fits improving incumbent |
|---|---:|---:|---:|---:|---:|---:|
| Linear | 10/10/10 | 0 / 0 / 0 | 0.972 (0.020) | 0.972 (0.037) | 0 | 0/10 |
| Polynomial | 1/3/3 | 0.1034 / 0.1037 / 0.1037 | 0.989 (0.040) | 1.001 (0.049) | 1126 | 9/10 |
| Compound | 0/10/10 | 0.001966 / 3.879e-19 / 2.473e-07 | 1.009 (0.055) | 1.009 (0.059) | 1200 | 10/10 |
| Transcendental | 0/8/7 | 0.0004938 / 1.413e-21 / 2.436e-09 | 1.038 (0.106) | 1.039 (0.113) | 1124 | 10/10 |

## Independent confirmation set

| Workload | Recoveries A/B/C | Median test MSE A/B/C | Median CPU ratio A/B (IQR) | Median elapsed ratio A/B (IQR) | B median fit loss attempts |
|---|---:|---:|---:|---:|---:|
| Linear | 10/10/10 | 0 / 0 / 0 | 0.960 (0.057) | 0.957 (0.142) | 0 |
| Polynomial | 2/2/2 | 0.06702 / 0.1035 / 0.1035 | 1.001 (0.084) | 1.004 (0.081) | 1006 |
| Compound | 0/10/9 | 0.004047 / 4.798e-18 / 3.125e-07 | 1.020 (0.060) | 1.032 (0.090) | 1200 |
| Transcendental | 0/5/5 | 0.001332 / 7.883e-05 / 8.359e-05 | 0.990 (0.095) | 0.988 (0.096) | 1050 |

Ratio is paired baseline/candidate all-in CPU or wall time, so >1 means faster B. Quartile range is Q3−Q1 across per-seed ratios. CPU/wall time includes scoring final outputs; these small timings vary on the Jetson and are not additive with separate diagnostic timers. B spends near the full 1,200 reserved attempts on difficult workloads, with median actual 1,125–1,200 (original) and 1,006–1,200 (confirmation). Extra stage execution is largely offset by the smaller evolutionary search, producing near-neutral total CPU/elapsed time on hard workloads. Exact-zero loss skips fitting on already-solved linear runs; its paired total-time ratios are also near parity (about 3–4% slower for B in these sets).

B final fitting improved the retained incumbent training loss on 29/30 original hard-workload runs and 29/30 confirmation runs; it never replaces the incumbent with a worse training score. C uses 9 starts versus B’s 3 and consumes all 1,200 loss attempts more often. Yet across 60 paired difficult-workload runs, no C final training result beat B; C produced one fewer recovery on original sine and one fewer on confirmation compound. Search candidates/generations are fewer under B/C because the 1,200 reserve is deducted from the shared cap: median hard-workload candidate evaluations are 658/552/776 on original polynomial/compound/sine, and 665/531/810 on confirmation. Median unpublished generation loss work is 284/657/443 and 703/958/329 respectively. Complete per-run attempted/published generations, candidate evaluations, fitting calls, probes, final expressions, RNG digests, fit stops, Jacobian evaluations and optimizer proposals are in `results/per-seed-final.csv`; raw RUN/WORK/FIT/ARCH records are `results/runs-final.tsv`. These configurations use coordinate fitting, so all Jacobian counts are zero; total proposal/acceptance counts and LM work counters are still recorded. All 240 runs completed without execution failures; unsuccessful recovery outcomes remain in the per-seed rows.

## Phase 1 feasibility evidence

The preserved failure-mode screen selected the lowest-training-loss up to three constant-erased structures from committed snapshots for each baseline-failed seed: 87 structures, each fitted from observed constants, all-.5 and alternating ±1 starts (261 offline fits). Among 29 failed searches, the best training-selected refit reached the existing train-and-test numerical recovery criterion in 20: polynomial 2/9, compound 10/10, sine 8/10. The fitted trial winner used observed constants in 10, all-.5 in 7, and alternating ±1 in 3 of these 20 (the screen-level source count; it demonstrates alternatives help, not that every alternative wins). Successful per-seed fitting required hundreds of objective attempts: median best successful trial counts were about 567 polynomial, 680 compound, 396 sine. The smallest successful trial costs were 416, 313 and 178 attempts respectively. 15/20 successful structures were first visible by 90% of the baseline loss allowance; 5/20 appeared later. Thus an in-budget final stage has a feasible chance, but later structures and limited reserved budget create a tradeoff. Full offline records are retained in `offline-fit.tsv` and `promising.tsv`. No held-out scores chose structures or starts.

## Per-case offline recovery costs

For each baseline-failed seed, the table shows the lowest-training-MSE fit across the preselected three structures and three starting modes. Separately, it lists the lowest-attempt fit whose **training** MSE crossed 1e-4. Both choices use training information only; independent test error is reported afterward, and all 20 listed cases also meet the test threshold. Start 0 is the encountered coefficients, 1 all-.5, 2 alternating ±1. “First visible” is the first committed snapshot containing the training-best structure, not the first time it may have been proposed. Attempts include baseline and probe loss calls.

| Workload | Seed | Training-best start / attempts | Lowest-cost successful start / attempts | Best training MSE | Test MSE (post-selection) | First visible loss attempts |
|---|---:|---|---|---:|---:|---:|
| Polynomial | 61001 | observed / 717 | observed / 717 | 1.1e-21 | 9.51e-22 | 10662 |
| Polynomial | 61002 | observed / 416 | observed / 416 | 4.5e-24 | 4.01e-24 | 10572 |
| Compound | 61001 | all .5 / 1195 | observed / 613 | 1.65e-21 | 1.63e-21 | 9919 |
| Compound | 61002 | all .5 / 703 | observed / 602 | 1.84e-21 | 1.71e-21 | 9203 |
| Compound | 61003 | all .5 / 1161 | alternating ±1 / 906 | 5.29e-22 | 5.44e-22 | 11301 |
| Compound | 61004 | observed / 487 | observed / 320 | 1e-20 | 9.41e-21 | 8854 |
| Compound | 61005 | alternating ±1 / 777 | observed / 466 | 1.35e-21 | 1.15e-21 | 11289 |
| Compound | 61006 | observed / 481 | observed / 361 | 5.05e-21 | 4.45e-21 | 11501 |
| Compound | 61007 | observed / 469 | observed / 469 | 3.24e-21 | 2.98e-21 | 8887 |
| Compound | 61008 | alternating ±1 / 1019 | observed / 469 | 1.84e-21 | 1.71e-21 | 9291 |
| Compound | 61009 | all .5 / 656 | observed / 345 | 1.84e-21 | 1.71e-21 | 11533 |
| Compound | 61010 | all .5 / 476 | observed / 313 | 1.39e-20 | 1.29e-20 | 7563 |
| Transcendental | 61002 | observed / 178 | observed / 178 | 2.39e-21 | 2.38e-21 | 11440 |
| Transcendental | 61003 | all .5 / 430 | observed / 429 | 2.75e-22 | 2.76e-22 | 10722 |
| Transcendental | 61004 | observed / 231 | observed / 231 | 4.1e-22 | 4.08e-22 | 10580 |
| Transcendental | 61005 | observed / 362 | observed / 362 | 4.41e-22 | 4.43e-22 | 7654 |
| Transcendental | 61006 | all .5 / 493 | observed / 409 | 2.26e-22 | 2.25e-22 | 5465 |
| Transcendental | 61007 | alternating ±1 / 453 | all .5 / 333 | 2.37e-22 | 2.37e-22 | 10576 |
| Transcendental | 61009 | observed / 1144 | observed / 1144 | 7.16e-06 | 5.63e-06 | 10413 |
| Transcendental | 61010 | observed / 229 | observed / 229 | 3.58e-22 | 3.59e-22 | 8215 |

The training-best winners came from existing coefficients in 10/20 recoveries, all-.5 in 7/20, and alternating ±1 in 3/20. Fifteen of these training-best structures were committed before the 10,800-attempt / 90% point; five appeared later. This gives a concrete but imperfect feasibility bound for reserving up to 1,200 attempts. The diagnostic fitter was allowed up to 20,000 calls per trial, so it establishes opportunity, not that every successful offline fit is affordable in the proposed phase.

## Correctness, limits and recommendation

Focused tests passed: fitting, rank-aware fitting, symbolic contracts, final-refinement contracts and concurrency contracts. Tests verify opt-in deterministic results, default determinism/disabled behavior, expression/fitness pairing, incumbent fallback, combined objective accounting, reserve validation, and RNG preservation. Diagnostic traces match normal outcomes, work and RNG. Every A run, and every B/C combined search+refinement run, stays ≤12,000 training-loss attempts; fit baselines/probes, invalid fits and uncommitted evolution work are admitted and charged. Public APIs remain unchanged unless final refinement is explicitly configured. B only supports PredictionLoss selection and coordinate fitting; final fitting uses training data. It does not expose a test-selection path.

Recommendation: the extended existing-coefficient strategy merits an opt-in PR for equation searches dominated by poor constants on already discovered structures. The gain is large and repeatable on compound/transcendental tasks with approximately neutral hard-task CPU cost, and multi-start adds cost without observed gains. Keep the option off by default. Confirmation polynomial median test error is materially worse (+54.5%) despite equal recovery count, so do not claim broad generalization or improve all symbolic searches automatically; add future polynomial-focused diagnostic work before widening adoption.

## Post-review budget validation

The original benchmark populated `final.fitting` without overriding its
default `maxLossAttempts=256`; the then-current implementation replaced that
value with each 400-attempt structure slot. The corrected implementation
preserves automatic slot allocation when no final fitting configuration is
supplied and respects a supplied per-fit cap. The harness now explicitly sets
400 per structure, preserving the benchmark's intended allowance, and the
complete 240-run replay was repeated with the same
workloads, seeds, compiler flags, order alternation and recovery criterion.
No seed or workload was retuned. All combined B runs stayed within 12,000
loss attempts; each B fit stayed within 400. The archived and corrected runs
had identical substantive baseline outcomes and identical B/C final outcomes,
expressions, work counters and RNG digests. Corrected B/C evolutionary
trajectories matched on every recorded pre-refinement field. Thus the original
polynomial confirmation regression remains: median test MSE is 0.10354 for B
versus 0.06702 for A (54.5% higher), with 2/10 numerical recoveries under the
1e-4 train-and-test criterion for each.

Fresh paired A/B timing ratios from this replay (ratio greater than one means
B was faster; IQR is the per-seed Q3−Q1) were:

| Workload | Original CPU ratio (IQR) | Original elapsed ratio (IQR) | Confirmation CPU ratio (IQR) | Confirmation elapsed ratio (IQR) |
|---|---:|---:|---:|---:|
| Linear | 0.950 (0.036) | 0.933 (0.049) | 0.975 (0.019) | 0.977 (0.045) |
| Polynomial | 1.008 (0.043) | 1.018 (0.062) | 1.010 (0.022) | 1.011 (0.022) |
| Compound | 1.013 (0.039) | 1.013 (0.046) | 1.007 (0.022) | 1.015 (0.024) |
| Transcendental | 1.020 (0.042) | 1.024 (0.041) | 1.012 (0.065) | 1.011 (0.062) |

There were 180 B structure fits, with a maximum of exactly 400 attempts in a
single fit. Per-seed and raw records are preserved in
`results/per-seed-corrected-budget-400.csv` and
`results/runs-corrected-budget-400.tsv`; the earlier reviewed results remain
unchanged in their original files.

## Reproduction

```sh
g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -I. -Igenetik benchmarks/engineering/two-stage-refinement/experiment.cpp -o build/two_stage
# Paired sets; alternate A/B/C versus C/B/A by seed parity.
for w in 0 1 2 3; do for i in $(seq 1 20); do seed=$((61000+i)); if ((i%2)); then order=ABC; else order=CBA; fi; for ((j=0;j<3;j++)); do mode=${order:j:1}; ./build/two_stage "$w" "$seed" "$mode"; done; done; done
```

Run records are emitted to stdout (`RUN`, `WORK`, `STAGE`, `FIT`, `ARCH`). Preserve all records for analysis. Verbose generation tracing is optional via the final `trace` argument and was not used for headline timing.
