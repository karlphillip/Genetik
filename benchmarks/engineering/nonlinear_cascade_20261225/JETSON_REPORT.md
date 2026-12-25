# Jetson nonlinear deterministic-first cascade investigation

**Result branch:** `investigation/nonlinear-cascade-results-20261225`  
**Source under test:** [`investigation/nonlinear-cascade-20261225` at `7cc06306108589379749c90c0ca0abad6c337989`](https://github.com/karlphillip/Genetik/tree/7cc06306108589379749c90c0ca0abad6c337989)  
**Reference evidence:** [`investigation/nonlinear-dictionary-results-20261225` at `3295a0f806417f914e044a8e30c0c11522f98c10`](https://github.com/karlphillip/Genetik/tree/3295a0f806417f914e044a8e30c0c11522f98c10)

## Decision

The standalone deterministic cascade **S meets the frozen primary screen** on the six original families. It has 96 strict numerical recoveries versus 49 for the evolutionary hybrid H and 43 for the old dictionary X. It used 30.55 process-CPU seconds across those 108 cases, versus 248.58 for H. The gain is large, paired, and not explained by held-out selection: the solver only received training rows; interpolation and outside-box scores were computed afterward.

This supports prioritizing an **opt-in, bounded deterministic nonlinear fitting API** for further development over additional evolutionary-search tuning on these workloads. It does not establish a general nonlinear solver: S recovered none of either omitted-structure transfer family (`triple_exp`, `trig_times`). The dictionary was designed after observing earlier family results, and two of the three transfer families have structures the current basis cannot compose. Treat API integration as a narrow, explicitly bounded capability with abstention and an expanded independently designed qualification suite, not a replacement for symbolic regression.

The hybrid cascade C does **not** meet its frozen fallback criterion. It gained three net strict hits over S (3 wins, 0 losses, 159 ties) and cost 120.32 additional CPU seconds. C also selected one candidate that was invalid on the scoring domain where S had returned a finite candidate. C therefore violates the “no added invalid outcomes” criterion. Its additional cost bought about one net strict hit per 40.1 extra CPU seconds. Keep H available as a separate user-selected strategy in any later design; do not make deterministic-first fallback the default from this evidence.

## Independent implementation review

I inspected the actual C++ implementation and its CLI data path before execution.

* `expanded.cpp::makeFeatures` constructs single-variable and unordered variable-pair arguments from the fixed Add/Subtract/Multiply set. It applies the declared unary basis and one additional unary layer, with deterministic scales. It does not inspect family names, target expressions, assessment rows, or coefficients.
* `solve` computes each feature’s training predictions once, centers them only for the intercept model, and forms `norm` and `rhs`. For a two-column model, the closed-form normal-equation projection is screened with a relative determinant threshold `det > 1e-10 * norm_i * norm_j`. The intercept is recovered from the response mean and centered feature means. Projection score is a ranking heuristic; a candidate is materialized and scored through Genetik’s ordinary evaluator before it can win.
* Coefficients and intercepts outside the fixed `[-2, 2]` bound are rejected rather than clipped. At most four ranked starts are passed to ordinary LM fitting, each capped at 128 loss attempts. Failed/nonfinite features and invalid probe results are rejected. The `winner.offer`/cascade comparator uses training MSE only and replaces on strict improvement. The `1e-28` cascade stop is also based only on the current training-selected candidate.
* Candidate selection is not a symbolic identity test. It does not use interpolation or outside-box observations. The separate scorer sees the generated target and assessment observations only after each search has exited.
* The source caps the new solver at exactly 128 training rows and two or three variables, 768 features, 31 expression nodes, depth 8, and constant magnitude 2. Each subprocess has a six-second CPU limit. There is no dense pair matrix: pairs are traversed in loops and the best trial per shape pair is retained. The fresh runner measured child process CPU; the source itself has no general memory cap or measured RSS receipt.
* In the zero-intercept solver, `rhs = sum(feature * target)` and the two-column projection are ordinary least-squares normal equations. In the intercept solver, feature vectors are centered; `sum(centered_feature * target)` is equivalent to using centered target because centered features sum to zero. The normal equations can be ill-conditioned despite the determinant screen; the selected starts are re-evaluated and optimized with bounded LM, but this is not a general rank-revealing least-squares guarantee. This limitation matters before exposing a broad public API.

The probe executable receives only generated training rows on stdin. The fixture/scorer is a separate process. The frozen runner verifies each seed, input hash, output hash, stage sequence, search binding, fitting-attempt cap, and training-loss/result pairing. The generated equations are all within the fixture expression limits; failed domain or nonfinite predictions remain misses.

## Archived reproduction

The required source and evidence commits and all supplied SHA manifests verified. Strict release binaries were built on Jetson ARM64 with GCC 13.3.0 and Python 3.12.3, using `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math`.

The archive replay reproduced:

* The exact `routes.tsv` from the reference package.
* The historical 108-case S results: X 40/108, H 50/108, S 91/108; the retrospective C simulation at the frozen `1e-28` trigger is 94/108. These are archived exploratory results, not the fresh panel.
* All 216 archived Z/I standalone selected expressions and training losses exactly on this Jetson build. Their 1e-24 and 1e-12 per-case classifications and `1e-28` routing decisions also matched the retained x86 records.
* All 864 archived and replayed one-sided interval witnesses, with 864 `disproved`, zero `unresolved`, and no proof of equivalence. Training hashes were unchanged. The retained replay audit is `results/jetson-20261225/archive-replay/audit.json`.
* The frozen two-fixture qualification, including both exercised C paths (`X` and `XZIH`), candidate binding, public H search/fitting checks, scorer, and negative cases.

No numerical or route discrepancy blocked the fresh run. The standalone Z/I expressions were exactly equal in this replay, not merely close. Timing values naturally differ by machine and invocation context; the archived exploratory x86 CPU is not added to Jetson CPU or used for a speed claim.

Two local command-wrapper attempts failed before a benchmark process launched: the host has no `/usr/bin/time`, and an initial schedule-check import lacked the package directory on `sys.path`. Neither created a policy call or consumed a scheduled ID. I switched to Bash `time -p` and ran the schedule check from the experiment directory. No scheduled search was retried or substituted.

## Fresh frozen comparison

The schedule generator matched exactly: 162 IDs, 18 fresh datasets per family, 648 calls. Primary means the six original families (108 datasets); the other 54 are a separate transfer screen. Each data set has 128 training rows, 256 interpolation rows and 256 outside-box rows. The target coefficients were independently drawn from `[0.3, 0.9]`; variable locations and input modes rotate by ID. Assessment observations were unavailable to all fitting and selection stages.

* X: original deterministic dictionary.
* H: 20-generation public symbolicRegression search plus its frozen protected primary/reserve post-search fitting.
* S: X, then no-intercept Z, then intercept I on training-only abstention at MSE `> 1e-28`.
* C: the same S path, then the full H path only on training-only abstention.

Each policy call had the frozen six-process-CPU-second cap. The arm orders were balanced/interleaved by the frozen schedule. All 648 calls returned successfully, were bound to the scheduled input, and stayed at or below six CPU seconds. There were no timed-out calls or missing exports.

### Primary six-family result (108 independent datasets)

A strict hit requires MSE `<= 1e-24` on training, interpolation, and outside-box data, plus finite axis and joint-corner probes. Loose uses `1e-12` with the same checks. “Median MSE” is calculated separately for the indicated split over all scheduled cases; domain-invalid values are infinite.

| Arm | Strict | Loose | Process CPU s | Strict hits / CPU s | Median train MSE | Median interpolation MSE | Median outside-box MSE | Invalid outcomes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X | 43/108 | 45/108 | 14.846 | 2.90 | 1.26e-11 | 3.33e-11 | 4.31e-6 | 2 |
| H | 49/108 | 52/108 | 248.583 | 0.197 | 2.90e-13 | 3.20e-12 | 4.29e-9 | 3 |
| S | **96/108** | **98/108** | **30.548** | **3.14** | **6.93e-31** | **1.13e-30** | **1.89e-28** | **0** |
| C | 98/108 | 100/108 | 64.184 | 1.53 | 6.60e-31 | 9.48e-31 | 1.79e-28 | 0 |

S used 12.3% of H’s aggregate process CPU and recovered 47 net additional cases versus H. Its paired outcomes were 49 wins, 2 losses, 57 ties; the exact two-sided paired sign-test p-value was `1.1786e-12`. Versus X, S had 53 wins, 0 losses, 55 ties; p=`2.2204e-16`. Holm correction across these two preregistered primary comparisons gives `1.1786e-12` for S vs H and `4.4409e-16` for S vs X. The net paired recovery differences are +43.5 and +49.1 percentage points. Approximate paired-normal 95% intervals are [+33.5,+53.5] and [+39.6,+58.5] percentage points, respectively; the exact sign tests are the decision tests.

The frozen S acceptance checks all pass:

| Criterion | Result |
|---|---|
| At least +12 strict recoveries vs both H and X | Pass: +47 vs H, +53 vs X |
| Both paired tests significant after Holm at 0.05 | Pass: adjusted p < 1.2e-12 |
| Strict net gain on cosine-product and nested families | Pass: +16 and +16 vs H |
| No family loses more than two strict cases vs H | Pass; log/radical is the only loss, -2 |
| No more invalid outcomes than H | Pass: 0 vs 3 |
| S aggregate CPU <= 50% of H | Pass: 30.55 / 248.58 = 12.3% |

The paired test is across the 108 fresh dataset pairs. Family-specific outcomes below are descriptive, not separately multiplicity-adjusted tests.

### All nine families, including transfer screen

Each row has `n=18`; values are strict recoveries. CPU is summed process CPU seconds for that family. The final three families are held-out structure-transfer diagnostics: `cos_difference` fits the expressed dictionary; `triple_exp` and `trig_times` intentionally require compositions not present in it.

| Family | X | S | H | C | X CPU | S CPU | H CPU | C CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| log/radical | 15 | 15 | 17 | 17 | 1.54 | 2.17 | 35.36 | 8.42 |
| exponential product | 18 | 18 | 18 | 18 | 2.82 | 3.76 | 43.76 | 3.77 |
| sine product | 8 | 11 | 7 | 11 | 2.88 | 6.07 | 38.34 | 19.41 |
| cosine product | 2 | 18 | 2 | 18 | 2.61 | 5.41 | 44.03 | 10.12 |
| exponential sum | 0 | 18 | 5 | 18 | 2.04 | 6.09 | 48.37 | 10.79 |
| nested composition | 0 | 16 | 0 | 16 | 2.96 | 7.05 | 38.73 | 11.68 |
| cosine difference + exponential | 0 | 16 | 7 | 17 | 3.26 | 6.80 | 34.87 | 13.96 |
| three-variable exponential argument | 0 | 0 | 0 | 0 | 3.04 | 7.99 | 30.78 | 38.57 |
| trigonometric product + linear term | 0 | 0 | 0 | 0 | 2.44 | 9.06 | 49.06 | 58.00 |

Loose counts were: X 45, S 114, H 59, C 117 across all 162. Per-family median outside-box errors are in the raw `scores.tsv`; the all-case medians are shown below.

| Arm | Strict / 162 | Loose / 162 | CPU s | Strict / CPU s | Median train MSE | Median interpolation MSE | Median outside-box MSE | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X | 43 | 45 | 23.593 | 1.82 | 1.37e-5 | 2.55e-5 | 7.22e-4 | 2 |
| S | **112** | 114 | **54.401** | **2.06** | 6.00e-30 | 1.33e-29 | 1.00e-27 | 0 |
| H | 56 | 59 | 363.294 | 0.154 | 3.17e-9 | 1.66e-8 | 1.83e-5 | 5 |
| C | 115 | 117 | 174.723 | 0.658 | 5.01e-30 | 1.03e-29 | 8.13e-28 | 1 |

S had 59 wins, 3 losses and 100 ties against H over all 162, net +56; against X it had 69 wins, 0 losses and 93 ties, net +69. The 54-dataset extension is not part of the frozen primary significance test: S scored 16 vs H’s 7, but all 16 S recoveries were in `cos_difference`. Both S and H scored zero on `triple_exp` and `trig_times`. This is evidence for transfer to a covered rearrangement, not broad unseen nonlinear structures.

### How the stages contributed

Among S strict hits on the primary set, the winning stage was X in 39 cases, Z in 34, and I in 23. On all 162, it was X 39, Z 45, I 28. Thus both the existing dictionary and the new expanded deterministic fits contributed; most primary wins over H came from the cosine-product, exponential-sum, and nested families.

The cosine-product improvement is **not explained by intercept handling on these fresh data**: the 18 strict S outputs were 16 Z winners and 2 X winners; I won none. In contrast, I won 9 of 16 nested strict cases and 9 of 18 exponential-sum cases. The arm comparison changes screening and candidate fit paths together, so this is attribution by observed winning stage, not a causal ablation of intercept alone.

C ran H on 57/162 cases. The H fallback stage itself cost 120.323 CPU seconds; C’s total was 174.723 seconds. It won three strict cases and lost none against S, but one selected H output (ID `71850132`, `triple_exp`) was finite on its training rows yet invalid at the frozen held-out/boundary domain (`wide=inf`, axis/corner probes failed). The S output on that ID was finite but inaccurate. This illustrates a genuine training-selection/domain-validation tension. Assessment values did not guide C’s choice. C versus S was 3 wins, 0 losses, 159 ties; exact two-sided p=`0.25`. C’s strict gain is too small to justify the extra fallback here, and it fails the no-added-invalid criterion.

## Mathematical identity and coefficient accuracy

The interval checker found **648/648 selected outputs mathematically disproved**, zero unresolved and zero proved. A `disproved` record is a sound counterexample to equality of the parsed real functions under the checker’s supported operations and domain; it is not a statement about strict binary64 equality at every input. Conversely, a strict MSE hit is not a symbolic identity. The witness details and hexadecimal points are in `fresh/witnesses.jsonl`.

As a separate post-hoc coefficient diagnostic (never used for selection), I normalized the AST by flattening commutative addition/multiplication and ignored only additive constants with magnitude below `1e-12`. For outputs whose normalized operator/variable skeleton matched the target, I compared the multiset of coefficient magnitudes using the best permutation. S/C had 88 such matches among 162, with median maximum relative magnitude mismatch `1.10e-13`, maximum `6.10e-11`; all 88 were within `1e-8`. This is a limited numerical parameter diagnostic, not a proof: it does not preserve coefficient labels or sign/phase correspondence, and it does not override the interval counterexamples. The remaining outputs were structurally different under this normalization or did not yield a compatible coefficient multiset.

## Resource and complexity assessment

For dimension `d`, the implementation creates `d + 3*choose(d,2)` base arguments. `expand` applies four argument shapes (the base plus one unary layer) and each `family` contributes 16 scaled outer unary features. This gives `64*(d + 3*choose(d,2))` candidate columns before invalid/numerically degenerate removal: 320 at d=2 and 768 at d=3. At 128 rows, pair screening visits 51,040 and 294,528 pairs, respectively, and each pair uses a 128-row dot product: approximately 6.53 million and 37.70 million row products per fit stage. Pair enumeration is streaming; it does not allocate a dense matrix of pair results. A bounded map retains the best trial per pair of structural shape IDs, and at most four pair models are fitted.

Each `Feature` contains a fixed 128-double prediction array (~1 KiB) plus an expression tree and statistics. The raw prediction arrays therefore occupy about 0.31 MiB at d=2 and 0.75 MiB at d=3, before vector-capacity slack, expression nodes, map entries, and fitting workspace. Exact peak RSS was not captured by the frozen runner, so these are source-derived lower-bound estimates, not measured process peaks. The solver rejects dimensions outside 2–3 before generating features; support for d>=4 is not measured or implied. If that guard were removed, feature count scales quadratically with d and all-pairs row work roughly quartically. The current bounds are not a safe basis for simply raising the dimensionality limit.

At d=3, screening work is the likely dominant deterministic-solver cost: 37.7 million dot-product row operations per complete solver stage, while each of at most four LM starts has at most 128 objective loss attempts. S may execute X, Z and I; it exits early at the training trigger. This explains why generalizing the feature family or dimensions without a new bounded screening plan could erase the CPU advantage.

## Accounting and reproducibility

Jetson: Linux ARM64 (`aarch64`, Jetson kernel 6.8.12), GCC 13.3.0, Python 3.12.3. Strict flags were `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`.

* Fresh runner: 618.71 CPU seconds / 619.66 internal elapsed seconds; outer Bash `time -p`: 612.57 user + 6.16 sys = 618.73 CPU, 619.80 real. All 648 records are present.
* Scoring and witness pass: 5.35 real seconds (`time -p` 4.04 user + 1.40 sys).
* Archived `replay.py fit`: 32.07 CPU seconds. Standalone replay fit including fixture creation: 33.25 CPU seconds / 33.09 elapsed. Fixture qualification: 10.87 CPU seconds / 10.71 elapsed.
* Compilation and a few small audit/report commands were not separately wrapped by an outer timer. I do not claim a precise whole-assignment total; every timed numerical stage is comfortably below the 4,800 CPU / 6,000 elapsed authorization. The fresh runner itself is also far below its 2,400 / 3,300 limits.

Reproduce the exact archival replay and fresh result checks from a new scratch directory using [`JETSON_REPRODUCE.md`](JETSON_REPRODUCE.md). Original files are under `results/jetson-20261225/`; the input schedule and source are retained next to this report. `JETSON_SHA256SUMS` covers the published source and result package.

## Recommendation

Proceed with a **separate opt-in deterministic solver API design and prototype**, not an evolutionary algorithm change and not an always-on cascade. Preserve the current search defaults. The next qualification should:

1. Keep the two/three-variable, 128-row, 768-feature limits explicit and add rank-revealing/stable projection verification before any production API claim.
2. Define abstention and domain-validation behavior that does not use held-out rows. Include a conservative training-derived domain policy rather than choosing by assessment results.
3. Freeze and test a broader set of independently designed structures, especially nested three-variable arguments and products of nonlinear features, where current S and H both failed.
4. Compare the standalone API and a caller-controlled fallback separately. Do not have a deterministic API silently invoke evolution.
5. Keep mathematical identity disposition separate from numerical fit, and retain strict-FP public-evaluator verification.

Evidence favors deterministic construction for the represented families: substantially more recoveries at much lower CPU and smaller final expressions than H. It does not support claiming that the current dictionary is a general equation-discovery solution. No production source was changed in this investigation.
