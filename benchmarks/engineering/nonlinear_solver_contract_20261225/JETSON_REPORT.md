# Jetson qualification: deterministic nonlinear pair fitter

## Decision

The benchmark-local `fitPair()` contract passes the assignment's archived-replay and fresh-panel gates on the Jetson. The result supports developing a **separate opt-in API proposal**, with explicit scope and resource limits. It does not establish mathematical identity, broad symbolic-regression coverage, superiority to the reference deterministic pipeline, noise robustness, or a hard memory guarantee. No production source/defaults changed and no PR was opened.

## Revisions and environment

- Solver/task source: `investigation/nonlinear-solver-contract-20261225` at `f352b79f457fabeb5d933458294c1b704e8ab259`.
- Frozen cascade reference/evidence: `investigation/nonlinear-cascade-results-20261225` at `72f0093f930646fbf8d9ead9246f2bc936b2eaa4`.
- Base for this results-only branch: `origin/main` at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Host: Jetson ARM64 / aarch64, Linux `6.8.12-102-tegra`.
- Strict Release flags: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`; GCC 13.3.0. Python 3.12.3.

The requested `REPRODUCE.md` is absent from the pinned source directory. The pinned `JETSON_TASK.md` provides its replay commands; this branch adds `JETSON_REPRODUCE.md` with the exact local commands and artifacts.

## Independent implementation review

The API is a fixed, deterministic candidate constructor and fitter; it does not use a population, random context, caller callback, held-out rows, or target labels. The return is an expression only after its training residual and training-derived validity checks pass. Declines return no expression and never start evolution.

The supported input contract is intentionally narrow: exact native `RegressionProblem` type, unweighted MSE, exactly 128 rows, 2 or 3 variables, finite `|x| <= 2`, finite `|y| <= 1e8`, expression limits permitting `{31 nodes, depth 8, |constant| <= 2}` and at least 30 arithmetic operations. A full-size pair/loss budget is required before work starts. Default ceilings are 599,352 pair visits and 1,536 fitting loss attempts; smaller declared budgets return `budget` without doing search work. The API does not provide a byte allocator or a caller-selected grammar.

The first stage generates finite unary terms and three arithmetic wrappers per variable pair. It fits an affine single feature by Householder QR, screens feature pairs by centered projection, retains a bounded structurally diverse set, and tries bounded LM starts. The next stages enumerate expanded sin/cos/exp features on variables and `+`, `-`, `*` pair arguments, with one optional inner unary. One expanded stage omits an intercept; the next includes it. The expanded screening calculation uses a 2-column normal-equation projection; at most 16 ranked starts per stage are checked by pivoted Householder QR before fitting. The screen rejects determinant ratios at or below `1e-10`; QR rejects deficient pivots, out-of-bound coefficients, or disagreement with the screening coefficients above `1e-7`. No expanded shortlist was rejected by QR in the archive or fresh panel.

Constant fitting uses bounded LM (`[-2,2]`, gradient tolerance `1e-14`, at most 128 loss attempts per start). The code reserves the complete structural worst case (12 starts) before work. Candidate ordering is training-loss first, then node count and expression text on ties. The stages can stop when training MSE reaches `1e-28`; final admission uses the ratio `||prediction-y||2 / ||y||2`, computed through iterative `hypot`, with default limit `1e-12`. A zero threshold requires exact equality on each training row. This avoids using an underflowed squared MSE as the acceptance test.

Every candidate is checked by Genetik's normal evaluator. The solver checks training-derived probes (midrange, eligible zero projections, and observed-box corners) for finite valid results. These finite samples cannot establish continuous-domain safety. Every returned expression was also independently assessed by the benchmark's interval counterexample checker; none was mathematically identical to its generating law.

The main numerical risk is screening by a Gram/normal-equation calculation before QR sees only a shortlist. Near-singular pairs can lose accuracy in the screening stage and a missed pair cannot be rescued by the later QR check. The observed QR guard is not a rank guarantee for nonlinear constant fitting or all screened pairs.

## Archived replay

Checksums passed for the pinned contract package and retained fresh cascade records. The independent audit re-generated all 162 training byte streams and rescored all 648 archived expressions. On ARM64, training inputs, output bindings, interval witnesses, and strict/loose classifications matched; the x86-only one-ULP score discrepancy documented in the source README was absent (`drift=[]`).

Running the extracted API on the 162 retained training datasets reproduced:

| Result | Count |
|---|---:|
| API accepted | 113 |
| API residual declines | 49 |
| API strict numerical hits | 112 |
| API loose numerical hits | 113 |
| Previously selected S strict hits | 112 |
| Strict hits lost | 0 |
| Accepted expression literals identical to S | 113 / 113 |
| QR shortlist checks / rejections | 828 / 0 |

A hit is a sampled numerical endpoint, not equation identity. The two-case disposable `qualify.py smoke` path also passed (one accepted and one residual refusal). Replay fit execution consumed 57.49 process-CPU seconds / 57.92 elapsed seconds; scoring took about 1.62 CPU/elapsed seconds. These are below the separate replay allowance of 300 CPU / 450 elapsed seconds.

## Fresh confirmation

The frozen schedule contains 144 new independent dataset IDs, 12 each for 12 families, with balanced `AS`/`SA` order and two calls per dataset: `A` (the extracted API) and `S` (the pinned deterministic pipeline). Training generation happens before each paired call; assessment is performed only after both choices are fixed. The runner generated 288 unique calls with matching A/S training hashes. All exited successfully; maximum individual process CPU was 0.622 seconds, below the six-second limit. Runner total was 104.63 process-CPU seconds and 104.72 elapsed seconds, below the fresh runner's 600/900 limits.

Strict numerical recovery requires training, interpolation, and outside-box MSE each `<= 1e-24`, plus finite axis and corner probes. Loose uses `1e-12`. The solver itself only sees training rows and derives its probes from their input ranges.

| Family (12 datasets each) | API accepted | API strict / loose | S strict / loose | API CPU s | API median train / interpolation / outside MSE (accepted cases) |
|---|---:|---:|---:|---:|---:|
| log/radical | 11 | 11 / 11 | 11 / 11 | 1.17 | 6.66e-32 / 7.45e-32 / 2.51e-31 |
| exponential product | 12 | 12 / 12 | 12 / 12 | 2.37 | 8.52e-31 / 1.99e-30 / 4.54e-28 |
| sine product | 6 | 6 / 6 | 6 / 6 | 5.14 | 2.50e-30 / 1.11e-29 / 6.18e-27 |
| cosine product | 11 | 11 / 11 | 11 / 11 | 3.52 | 6.64e-30 / 1.20e-29 / 1.32e-27 |
| exponential sum | 11 | 11 / 11 | 11 / 12 | 4.44 | 2.25e-31 / 2.33e-31 / 1.52e-29 |
| nested | 8 | 8 / 8 | 8 / 8 | 5.65 | 5.47e-32 / 3.08e-31 / 3.21e-30 |
| cosine difference | 11 | 11 / 11 | 11 / 11 | 4.21 | 2.09e-30 / 1.04e-30 / 1.43e-28 |
| three-variable exponential argument | 0 | 0 / 0 | 0 / 0 | 5.68 | — |
| trig product with linear term | 0 | 0 / 0 | 0 / 0 | 6.30 | — |
| sine difference transfer | 11 | 11 / 11 | 11 / 11 | 3.49 | 4.99e-31 / 1.03e-30 / 1.02e-28 |
| exponential-sine transfer | 12 | 12 / 12 | 12 / 12 | 4.37 | 4.17e-31 / 3.88e-30 / 1.22e-28 |
| mixed-argument transfer | 0 | 0 / 0 | 0 / 0 | 6.17 | — |
| **Total** | **93** | **93 / 93** | **93 / 94** | **52.50** | — |

API accepted expression complexity was 15–18 nodes (median 15) and depth 6–8 (median 6). No accepted API expression failed the loose endpoint or finite probes. The API and S strict hit sets were identical: paired wins/losses/ties `0/0/144`. The API accepted expression text matched S exactly in all 93 accepted cases. Thus the API was not a recovery improvement over S in this confirmation; its effect is conservative refusal. It declined 51 calls on the relative training residual. There were 237 returned outputs across A and S, and all 237 were disproved as exact real-function identities by interval counterexamples. This includes every accepted API expression; strict sampled accuracy is not proof of identity.

Accepted API candidates were selected at the original single-feature stage 24 times, expanded no-intercept stage 49 times, and expanded intercept stage 20 times. In the cosine-product family, accepted candidates came from the single-feature stage once and the no-intercept stage 10 times; none came from the intercept stage. In the preceding S-vs-H results, the 16 cosine-product wins were selected by Z (no-intercept) and none by I (intercept). These records do not support intercept handling as the cause of the cosine-product gain, though they are not a controlled intercept ablation.

API process CPU was 52.503 seconds versus S's 50.782 seconds (1.034x). Strict numerical hits per CPU second were 1.77 for A versus 1.83 for S. Therefore the extracted API does not demonstrate a throughput/recovery advantage over the deterministic pipeline. It makes a useful contract distinction by declining poor residuals while returning the same S expression for accepted cases.

## Work, memory, conditioning, and refusal checks

The fresh API calls accumulated 56,659,076 pair visits, 1,210 fit starts, 85,602 LM loss attempts, and 768 QR checks; zero QR checks were rejected. Per-call maxima were 593,616 pair visits, 12 starts, 1,505 LM attempts, 8 QR checks, and 768 features. These remain under the fixed structural ceilings.

Source-derived enumeration sizes are 320 expanded features / 106,358 total pair visits at 2 variables and 768 / 599,352 at 3. The expanded feature pool stores one 128-double array per feature (about 0.75 MiB at 3 variables), plus expression nodes, terms, centered caches and maps. A separate GNU-time-equivalent `getrusage(RUSAGE_CHILDREN).ru_maxrss` measurement on a 3-variable/128-row run observed 10,752 KiB process peak RSS. This is one measurement, not an allocator bound. The API has no hard workspace byte limit, and its work counters omit generation, every evaluator operation, and allocator overhead. The fixed 2/3-variable and 128-row checks are essential to that observed resource envelope; widening dimensions/rows requires new analysis.

A 3-variable design with `x1 = x0 + 1e-14*sin(i)` was rejected as `deficient_design` with zero pair visits/starts. A strongly correlated full-rank predictor fixture (`x1=x0+0.1*w`) reached the full pair screen, checked 8 QR starts, rejected none, and ultimately declined as `residual` (best reported MSE about `5.20e-6`, relative residual about `5.32e-3`). It is evidence that the final residual policy abstains, not a proof of robust nonlinear conditioning. A wide-domain stress fixture included negative values that make log/sqrt basis members invalid; the solver returned a finite candidate from another family, checked through its derived probes. No selected output in either panel failed recorded axis/corner/outside-box checks. An explicitly QR-rejected expanded projection was not found despite near-correlated probes; the rejection path remains unobserved by these tests.

The Release contract suite passed. The same contract suite passed under ASan+UBSan (`ASAN_OPTIONS=detect_leaks=0`, `UBSAN_OPTIONS=halt_on_error=1`) and under a separate TSan build on this host. Leak detection was disabled because the earlier source branch reported process-tracing incompatibility; this run therefore does not qualify LeakSanitizer. These are finite contract tests, not exhaustive concurrency or memory proofs.

## Limitations and recommendation

1. The dictionary only spans the explicit unary/argument family coded in this file. It refused all 36 cases across the three omitted families, and its transfer result cannot be generalized beyond the supplied 12-case samples.
2. All accepted finite-panel outputs were mathematically disproved. The API qualifies a numerical residual and sampled domain check, not exact symbolic recovery.
3. Normal-equation screening is a conditioning risk. QR verifies only a bounded shortlist and no rejection case was exercised. Poorly conditioned nonlinear optimization, noisy observations and broader coefficient scales remain unqualified.
4. Supported dimensions, row count, objective, bounds and expression limits are hard-coded. There is no byte-exact workspace limit, cancellation hook, custom grammar or robust scaling contract.
5. The fresh panel shows equal strict hit sets to S at slightly higher CPU; no general recovery or throughput gain was established.

Recommendation: develop this as an explicitly opt-in deterministic fitting API proposal only, not as a default search replacement or hidden fallback. A production proposal should preserve explicit `accepted/refusal` statuses and training-only routing, add a defensible resource/cancellation contract, document the narrow supported domain, and add adversarial conditioning/noise/domain tests. Keep identity claims separate from numerical fit acceptance. The current evidence is enough to justify that scoped API design work, but not a claim that Genetik has solved nonlinear equation discovery generally.
