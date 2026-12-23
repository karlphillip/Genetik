# Compact constructor and independent polynomial challenger

## Scope and reproducibility

This is a synthetic engineering investigation. The published handoff branch `codex/polynomial-challenger-20261222` at `3f9c12d47574809d9248687d0ce730c9bb490540` was checked out unchanged in a detached reference worktree. New work is on `investigation/polynomial-challenger-20261222`, based on `origin/main` `af87452c95fe24a72ca93553be9a00dd29b75bac8`. Production code, defaults and resource limits were not changed.

The preserved compact experiment is at local commit `12c3ba4145f953e43b0b5234cd570182444d0d6d`. Its frozen report, plan and raw records were independently copied and reanalyzed here. The original 10-second primary comparison has 12 workloads × 20 dataset seeds × 5 arms = **1,200 rows**. The repeated 3-second measurements are development screens, not a second confirmation budget; they reuse workload families and are not pooled with the 10-second set. The archived 10-second primary table retains generation-zero and raw-initializer columns; separate detailed generation-zero/stage-trace aggregate files are header-only because trace mode was disabled. Thus rejected-proposal ancestry is not available, although generation-zero best and raw supplied expressions are. The prior compact investigation's separate final 3-second development file has 60 rows (12 workloads × one dataset × five arms; 144.73 CPU seconds of its 180-second nominal allowance). This branch's new public-API screen has 14 workloads (the 12 archived definitions plus two polynomial equations) × 5 paired datasets × 5 arms = **350 rows at 10 seconds**, plus **70 rows at 3 seconds** (one paired dataset per workload). It is development evidence only; five datasets per workload are not a confirmation sample.

Toolchain for the new screen: Jetson Orin NX, aarch64, GCC 13.3, C++20, `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`. Run rows include process CPU and elapsed time, initializer status/work, candidate evaluations, generations, training-loss and final-refinement attempts, stage-zero and final RNG hashes, and the final equation. Training-only operations include initialization, coefficient fitting, search and selection. Interpolation and domain-valid extrapolation rows are only scored after search returns.

Reproduce the 10-second public-API screen from the repository root:

```sh
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik benchmarks/engineering/polynomial_challenger_20261222/polynomial_challenger_probe.cpp \
  -o /tmp/polynomial_challenger_probe
python3 -B benchmarks/engineering/polynomial_challenger_20261222/run_screen.py \
  --driver /tmp/polynomial_challenger_probe \
  --output /tmp/development_10s.tsv --budget 10 --replicates 5 \
  --dataset-base 2042129007 --search-base 2042130009
python3 -B benchmarks/engineering/polynomial_challenger_20261222/analyze_development.py \
  /tmp/development_10s.tsv
python3 -B benchmarks/engineering/polynomial_challenger_20261222/polynomial_identity.py \
  /tmp/development_10s.tsv
```

The three-second pilot uses `--budget 3 --replicates 1 --dataset-base 2041129007 --search-base 2041130009`. The scripts enforce unique complete pairs and emit per-run data; results stored in this branch are the exact inputs used for the summaries below. Arm order rotates within each workload. The new data/search seed ranges are disjoint from the archived confirmation seeds.

## Reconciliation of the original five-arm comparison

Joint numerical recovery means both training and interpolation MSE are at or below the threshold. Aggregate counts from all five arms are:

| Arm | 1e-4 | 1e-6 | 1e-8 | 1e-12 | Process CPU total (s) | Median CPU/run (s) | Recovery / CPU-second |
|---|---:|---:|---:|---:|---:|---:|---:|
| A ordinary + final reserve configured | 101 | 33 | 29 | 27 | 2276.03 | 9.470 | .0444 |
| B released initializer + final refinement | 99 | 34 | 30 | 27 | 2248.45 | 9.469 | .0440 |
| C compact quadratic constructor + final refinement | 187 | 91 | 66 | 57 | 2154.85 | 9.437 | .0868 |
| D released/compact split + final refinement | 190 | 89 | 67 | 59 | 2131.06 | 9.436 | .0892 |
| E random quadratic feature control + final refinement | 169 | 79 | 54 | 46 | 2207.47 | 9.460 | .0766 |

All 1,200 primary rows are 10-second-budget runs. There is no 20-per-workload 3-second confirmation set. The archived 3-second rows are development-only and are retained separately in the source experiment. One E process-CPU measurement was 10.0418 seconds, a 41.8 ms cap overshoot; all other archived runs were below 10 seconds. Work counts differ between arms: median loss attempts were A 196,781, B 195,494.5, C 211,563, D 207,129.5, E 192,539; median candidate evaluations were A 6,192, B 6,096, C 6,192, D 5,952, E 4,920. Thus the CPU ceilings were similar, but the arms did not perform identical amounts of Genetik objective work.

D must not be interpreted as a successful heterogeneous portfolio. Its released-provider half returned `resource_limit` in **all 240** runs. The compact half succeeded in all 240, so D effectively ran one compact candidate in its two-slot initializer. D gained 3 more 1e-4 recoveries than C overall, but had fewer 1e-6 recoveries (89 vs 91) and did not clear the frozen held-out guardrail: median Feynman interpolation MSE was `1.1148e-4`, versus B `4.2765e-5` and E `1.0102e-4`; D was 10.4% worse than E. Therefore it failed the original maximum 10% held-out regression criterion. C also failed that criterion: its Feynman median `1.1694e-4` was 2.73× B and 16% above E; nested composition C was 23.7% worse than E. Recovery gains do not override those failures.

C versus A/B/E 1e-4 paired wins/losses/ties were respectively `90/4/146`, `93/5/142`, and `25/7/208`; two-sided exact McNemar p-values were `3.219e-22`, `4.524e-22`, and `.002102`. The frozen Holm family was C-vs-A/B/E; adjusted p-values were `9.657e-22`, `9.657e-22`, `.002102`. Dataset-paired bootstrap recovery-difference 95% intervals were C−A `[.300,.417]`, C−B `[.308,.425]`, C−E `[.033,.121]`. D comparisons were exploratory and were not part of that multiplicity family. D vs C at 1e-4 was `13/10/217`, p `.678`; D's three-count aggregate edge over C is not a reliable improvement.

Per-workload 1e-4 recovery counts (A/B/C/D/E):

| Workload | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| exp_product3 | 6 | 6 | 20 | 20 | 17 |
| feynman5 | 12 | 12 | 10 | 10 | 9 |
| lograd2 | 11 | 9 | 20 | 20 | 14 |
| nested3 | 1 | 1 | 4 | 4 | 5 |
| outclass3 | 6 | 6 | 20 | 20 | 20 |
| poly2 | 14 | 14 | 18 | 18 | 18 |
| poly3_correlated | 12 | 12 | 20 | 18 | 17 |
| poly3_sparse | 8 | 8 | 11 | 14 | 12 |
| poly5_sparse | 7 | 7 | 15 | 17 | 14 |
| rational3 | 10 | 10 | 20 | 20 | 19 |
| sparsepoly8 | 5 | 5 | 13 | 13 | 10 |
| trig3 | 9 | 9 | 16 | 16 | 14 |

The old random control E sampled features with replacement from C's quadratic basis and used the same beam, fitting and two-slot structure. It was matched in broad policy and slots, but not identical work or sampled basis multiplicity: with-replacement duplicates changed the feature input and candidate throughput. The archive's median total CPU was within 2.5% between C and E (E used 52.6 more CPU seconds total), but median losses and candidate evaluations differed as above. E is therefore a useful cost-comparable random-feature control, not a same-work clone of C.

### Exact polynomial and stage attribution

Across the 100 archived polynomial cases, the saved raw `polynomial_support_match`/`exact_binary64_literal_polynomial` flags sum to A 8/0, B 9/3, C 47/32, D 53/35, E 30/12. The earlier prose report said D support 55; that figure does not match the retained per-run flags, so this report uses the raw count 53 and records the discrepancy. An independent exact-rational expansion of the final expressions classifies C as 32 exact real-polynomial equalities, 16 with the same nonzero monomial support but coefficient differences, 37 with missing/different/extra support, and 15 unresolved non-polynomial forms. The expanded-support count is 48, one above the archived support flag (one factored constant-division expression was not counted by that flag). The exact coefficient count 32 agrees with the archive. For D the independent expansion finds 36 real-polynomial equalities; one has an extra `0 / constant` term and is not set by the archive's stricter binary64-literal identity flag, which remains 35. These are supplementary real-algebra classifications, not claims of bitwise binary64 identity. Across C's 240 archived final expressions, the interval witness classified 32 polynomial expressions as exact real-polynomial equality, 207 as disproved, and one unresolved. This is separate from binary64 evaluation identity.

For C, exact coefficients appear in 35 raw constructor outputs, 28 best generation-zero expressions, and 32 final results. Raw/final exact overlap is 27: 8 raw-only and 5 final-without-raw. Generation-zero-best/final exact overlap is 24. Available records do not include complete parent edges or an unrefined terminal incumbent, so those five final expressions cannot be causally assigned to ordinary evolution versus final refinement. Candidate rejection and abandoned unpublished proposals are also not fully observable through the public callbacks. The 3-second trace records show lower unique structural keys for C than A/B (median 1,375 vs 1,585), despite C's accuracy gains; structure counts do not establish ancestry or mathematical distinction.

For the five-variable Feynman-shaped case, the source-form target has 18 nodes/depth 7 and is rejected by the configured depth 6; a balanced equivalent tree has 18 nodes/depth 6 and evaluates to training MSE `6.17e-35`, so the law is representable under the limits. C's Feynman held-out regression therefore does not demonstrate a representation impossibility. Raw initial candidates and stage records are retained for further analysis.

## RNG alignment and structural exploration

The handoff's supplied alignment program was independently compiled and replayed on the Jetson against its retained x86-64 TSV; the output matched byte-for-byte (SHA-256 `0dd9075d6cf11fc93c092e9e6aaf6794add0f49ed674a9d16a6062c495f47729`). It covers 20 seeds × 2 dimensions (three and five variables):

- Empty/fallback provider: raw and prepared expressions and complete engine state equal ordinary initialization in 40/40.
- Two inserted candidates without draw compensation: remaining ordinary slots equal baseline slots 0–45, while engine state differs in 40/40.
- Two complete ordinary initializations consumed before replacement: remaining slots match baseline slots 2–47 and full engine state matches in 40/40.
- Replaying the two consumed ordinary expressions restores all raw/prepared expressions and the complete engine state in 40/40.

This confirms that provider slot count changes stream position unless complete initialization calls are consumed. It does **not** explain C-vs-E: those arms both supplied two expressions. The development P/R driver uses the consume-and-replace alignment to make generation-zero engine hashes match B. On the 70 10-second pairs, P and R each matched B's generation-zero engine hash 70/70. After variation, final engine hashes matched B in only 1/70 and final equations in 2/70. Altering the population changes fitness, selection and later draw paths even when the RNG state at generation zero is identical. This is evidence that initialization content affects subsequent structural exploration; it is not evidence that every later divergence is caused only by random-stream position. Repeated same-seed replay matched the stored initial proposal and generation-zero state; final work counters can vary slightly because a process-CPU callback stops the search near a time boundary.

## Independent polynomial challenger development screen

The new arms are A ordinary, B released constructor, C current compact constructor, P polynomial challenger + B, and R random-basis challenger + B. Each gets the same public `symbolicRegression()` API and 10-second process-CPU cap. P forms an affine design from the full training-only quadratic monomial basis, solves it with existing Householder least squares, ranks terms using the predeclared coefficient-magnitude × feature-RMS score, and materializes one legal bounded expression with ±1 coefficient scaffolds. The ordinary Genetik fit/search then decides whether it survives. R uses an equal-size random sample without replacement from degree 1–3 monomials, and runs the same solver, support scoring, materializer, caps and search. Neither sees held-out rows. The P/R operation itself is benchmark-only; no production API or algorithm was edited.

The 10-second development screen produced:

| Arm | joint 1e-4 | 1e-6 | 1e-8 | 1e-12 | CPU total (s) | median interpolation MSE | median extrapolation MSE | median nodes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 20/70 | 5 | 5 | 1 | 658.96 | `4.37e-4` | `1.52e-3` | 23 |
| B | 23/70 | 6 | 5 | 2 | 650.77 | `4.37e-4` | `1.65e-3` | 23 |
| C | 23/70 | 6 | 5 | 2 | 650.11 | `4.37e-4` | `1.65e-3` | 23 |
| P | 49/70 | 9 | 5 | 2 | 651.17 | `5.24e-5` | `1.78e-4` | 29 |
| R | 39/70 | 9 | 5 | 3 | 651.47 | `6.57e-5` | `3.14e-4` | 27.5 |

At joint 1e-4, paired wins/losses/ties were P-vs-A `29/0/41`, P-vs-B `27/1/42`, P-vs-C `27/1/42`, P-vs-R `11/1/58`. Exact paired p-values were `3.73e-9`, `2.16e-7`, `2.16e-7`, and `.00635`, respectively. These are exploratory small-screen tests across 14 deliberately varied workloads and do not substitute for fresh confirmation. On the seven polynomial-family definitions (35 pairs), recoveries were A/B/C/P/R `12/12/12/25/16`; on the seven non-polynomial workloads they were `8/11/11/24/23`. P therefore has a promising signal beyond the polynomial-labelled group, but it does not support a family-general claim with only five seed groups per workload.

Per-workload 1e-4 counts in A/B/C/P/R order are stored in `results/development_summary.tsv`. Notable cases: P was `5/5` on `poly2`, `poly3_correlated`, `outclass3`, `rational3`, and `trig3`, while each of A/B/C was 0–3/5 on those; P was only `2/5` on the two added polynomial targets (`poly3_cubic`, `poly5_interactions`), same as baseline; and P did not improve the Feynman count (2/5 for all). R reached `5/5` for `outclass3` and `rational3` but did not match P's aggregate. At 1e-6 P and R each had 9/70, only three or four more than A/B/C. The principal benefit here is moderate numerical fit, not very accurate equation recovery. Median expression size rose from 23 nodes for A/B/C to 29 for P; this is a material complexity cost, not a free gain.

All 70 P and 70 R challenger proposals were legal and returned `success` within the combined 64 MiB/100M caps. Maximum proposal workspace estimate was 304,112 bytes, maximum proposal work 431,020 units, and maximum combined provider work 94,686,877 units. Proposal CPU median/max was 12.1/190.5 ms for P and 12.0/189.8 ms for R; total 10-second process CPU was nearly equal across all arms. P/R median candidate evaluations were 4,008/4,368 and median training+refinement loss attempts 172,157/181,158. The challenger uses real CPU and reduces evolution opportunities within the same cap; proposal generation was not free. The strict run was public-API work and returns its own final equations, but it is a five-seed-per-workload exploratory screen rather than a confirmatory result.

At three seconds (one dataset per workload, 14 paired groups), joint 1e-4 counts were A/B/C/P/R `1/1/1/8/5`; no arm achieved 1e-6. This is only a single paired seed per workload and cannot establish generalization or an optimal small-budget policy.

The exact real-polynomial checker classifies the 35 polynomial-workload final candidates per arm. P has 1 exact polynomial equality, 14 with target support but coefficient differences, 2 missing-support, 4 different-support, and 14 unresolved (non-polynomial expressions); R has 1 exact, 4 matching support/coefficient-different, 4 missing, 2 different, 1 extra-term and 23 unresolved. Of the 70 raw P proposals, none is an exact equality: 30 have the correct monomial support with coefficient differences, 5 have different support and 35 are unresolved non-polynomial forms. R raw proposals have 0 exact, 3 same-support coefficient differences, 30 different-support and 37 unresolved. P generation-zero bests include one exact equation and 16 with correct support but coefficient error; those are prepared population incumbents after the ordinary objective, not proof the raw proposal supplied the exact model. The checker converts decimal/binary64 literals to exact rationals and expands only safe polynomial operations; it proves equality of the represented real polynomials, not identical binary64 evaluation. These dispositions reinforce that a 1e-4 “recovery” is often an approximation.

The single replay of a P record reproduced its exact target, proposal expressions and generation-zero RNG hash. Final candidate counts, work and ending RNG can differ in a later replay because the time-bounded stop is driven by CPU callbacks, not a deterministic fixed-work boundary. Do not claim exact final-run replay from a wall/CPU-limited run.

## Decision

The archived compact constructor is a strong synthetic numerical-recovery initializer, especially on polynomial families, but it failed its frozen held-out guardrail and is not qualified for integration. Portfolio D does not rescue that result: its released side always fell back, and it also failed the held-out criterion. E is cost-comparable but does not have identical work or sampling multiplicity.

The polynomial challenger is the strongest signal in the new feasibility screen: it preserves ordinary generation-zero RNG state, beats both B and the matched random-basis R control in numerical recovery at 1e-4, and uses small measured workspace. It also grows expressions, mostly gains no 1e-6 recoveries, has limited support on the two added polynomial equations, and has only five datasets per workload. No fresh confirmation was run; the evidence is not sufficient for a production optimization. The next step, if separately authorized, is a preregistered fresh-dataset confirmation of P versus B and R with a complexity guardrail, exact polynomial support and independent domain-valid scoring. Do not start constant-fitting optimization before this feasibility signal is either confirmed or rejected.

## Evidence index

- `results/archived_confirmation_metrics.tsv`: all 1,200 historical primary records.
- `results/archived_raw_initializers.tsv`, `archived_generation_zero.tsv`, `archived_stage_metrics.tsv`, `archived_symbolic_dispositions.tsv`, `archived_feynman_representation.tsv`: retained stage/candidate evidence.
- `results/archived_recomputed_summary.tsv`: independent five-arm recomputation.
- `results/offline_train_selected.tsv`: retrospective, explicitly cost-excluded training-only selection between archived B final and raw C candidates (see caveat below).
- `results/pilot_3s.tsv`, `results/development_10s.tsv`: new 70/350 public-API records.
- `results/development_summary.tsv`, `pilot_3s_summary.tsv`: reproducible aggregate summaries.
- `results/development_polynomial_identity.tsv`, `development_raw_proposal_identity.tsv`: exact real-polynomial classification of generation-zero/final models and raw P/R proposals.
- `recompute_archived.py`, `analyze_development.py`, `polynomial_identity.py`: standalone analysis.
- `compact_api_probe_reference.cpp`, `polynomial_challenger_probe.cpp`, `run_screen.py`: standalone source/driver.
- `initialization_alignment.cpp`, `results/alignment_x86_64.tsv`: RNG alignment program and independently reproduced expected output.

The retrospective `offline_train_selected.tsv` chose between each archived B final and raw C candidates using training loss, then deterministic node-count/string ties. It selected a raw C candidate on 178/240 cases and had 169/240 1e-4 train+interpolation recoveries versus 99/240 for B final. This is an upper-bound diagnostic that excludes the extra candidate scoring/fitting CPU and is not a matched-budget or deployable result. It cannot be used to claim that adding initializer candidates was free.

All evidence is synthetic and sanitized. No sealed or competitive assessment data was used. No production integration PR is proposed in this assignment.
