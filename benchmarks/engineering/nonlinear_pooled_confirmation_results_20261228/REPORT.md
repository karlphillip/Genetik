# ARM64 portability check: pooled nonlinear coefficient reconstruction

## Decision

The pinned pooled policy qualifies for a **fresh prospective confirmation** and a separate opt-in API design. This portability replay supports reproducibility of the x86-64 result; it is not another independent dataset confirmation and does not justify changing production defaults.

The reference was `investigation/nonlinear-pooled-confirmation-20261228` at `d917975eeb82be2e59c161a2e8cc929d34656e98`, against production `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`. This branch contains only sanitized result artifacts and reproduction notes.

## Review and qualification

- Both `SHA256SUMS` and `EVIDENCE.sha256` passed.
- `audit_results.py` recomputed the published x86 evidence exactly.
- The 24 unit tests passed.
- The strict-FP C++20 fixture was built with GCC 13.3.0 on AArch64.
- The single prescribed 240-ID schedule completed once. There were 240 unique training hashes, 206 accepted fits and 34 legitimate residual refusals. There were no retries, missing IDs or failed invocations.
- Production scoring and frozen-decision verification passed. The independent archive audit passed.
- The supplied x86-vs-ARM `compare.py` passed with **zero differences in every field it compares** across 240 IDs. It compares training-input hashes, fit status, U source/expression, U proof disposition, U bitwise-row counts and U's three-split MSE. The complete raw records additionally contain A/R/D details; those were independently compared below.
- The ARM64 replay of the prior retained identity-confirmation results also matched all prior pooled winner, proof and literal results: 240 primary plus 48 supplementary-control records, with no differences.

### Full-arm portability detail

All 240 per-ID training-input hashes were identical across hosts. Fit status and proposal source/radius order matched. All four policy arms chose the same source on every ID; U's selected expression text matched all 240. A and D selected a slightly different original fit expression for one ID (`106000083`): the fitted intercept was `-1.1395937151905808e-14` on x86-64 and `-1.139596425696012e-14` on ARM64. R and U both selected the same reconstructed exact expression on that ID. Candidate proposal literal text also differs for R, D and U on that ID because it starts from the platform-specific fit. The changed A/D expressions were interval-disproved on both hosts; witness enclosure endpoints differ but remain disjoint. Identity *dispositions* and every assessment MSE / bitwise count matched for all arms and IDs.

The optimizer reported 4 fewer loss attempts on ARM64 for `106000086` (312 vs 316) and 8 fewer for `106000201` (803 vs 811), with identical accepted status and expression for both. Floating score fields (`l2`, relative residual or MSE) differ in the last bits on candidate evaluations (177 R rows, 161 D rows, 188 U rows), but no admission status, selected source, selected U expression, identity disposition or held-out assessment changed. This is a measured cross-platform floating-point/optimizer variation; do not claim identical work or all-arm raw score bits. The detail is in `results/arm64/full_arm_cross_host.json`.

One packaging discrepancy: this pinned pooled branch does not contain `control/README.md`. I read the file at the referenced predecessor `4030aa95395307ec86fe2a353953e6875816f124`. It explains the older, separate 48-case `98000000` control. The current frozen pooled protocol instead embeds 48 corrected perturbed-dyadic cases as the `near_grid` regime in the 240 IDs. I followed that protocol and did not add or refit a second 48-case schedule.

## Results

The combined policy U uses the original fit A as incumbent, creates R proposals (nearby rationals with denominator at most 32) and then D proposals (two-decimal snapping), each independently from the original expression. It reparses and scores every proposal on training observations only. It accepts a proposal only if it passes grammar, limits, finite-domain and relative-residual checks and strictly lowers the training L2 norm. The earliest exact tie is retained. No target expression or held-out row enters selection.

| Policy | Exact restricted-canonical identities, primary / 144 | Exact identities, all / 240 | All-split MSE <= 1e-24 | All-split MSE <= 1e-12 |
|---|---:|---:|---:|---:|
| A original | 0 | 0 | 200 | 206 |
| R rational proposals | 80 | 82 | 201 | 206 |
| D decimal proposals | 45 | 45 | 202 | 206 |
| **U pooled R then D** | **124** | **126** | **203** | **206** |

For U on the 144 preregistered primary cases, paired outcomes were:

| Comparison | Wins | Losses | Ties | Exact two-sided p | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| U vs A | 124 | 0 | 20 | 9.40e-38 | 2.82e-37 |
| U vs R | 44 | 0 | 100 | 1.14e-13 | 1.14e-13 |
| U vs D | 79 | 0 | 65 | 3.31e-24 | 6.62e-24 |

The exact test is the two-sided McNemar/binomial test over discordant pairs; Holm correction covers these three planned comparisons. All three exceed the net-gain requirement of 16 and pass adjusted p <= 0.05.

**Identity retention check:** R proved 82 identities and D proved 45. Their sets overlap on one ID (`106000137`), so their union has 126 identities. U proved exactly those 126: the symmetric loss sets U-vs-R and U-vs-D are empty, and a direct set check found `(R identities ∪ D identities) ⊆ U identities`. This was recomputed from per-ID ARM decisions, not inferred from counts.

| Family | Returned fits / 40 | U exact identities / 40 | U all-split 1e-24 hits / 40 |
|---|---:|---:|---:|
| Log/radical | 34 | 22 | 34 |
| Exponential product | 40 | 24 | 40 |
| Sine product | 30 | 19 | 27 |
| Cosine product | 35 | 21 | 35 |
| Exponential sum | 37 | 24 | 37 |
| Nested | 30 | 16 | 30 |

Across all 240 cases U yielded 126 proved identities, 80 interval-disproved outputs and 34 no-candidate refusals. Median U MSE was `1.44e-33` training, `1.22e-33` interpolation and `7.04e-33` outside the training box; median complexity was 15 nodes and depth 6. Those accuracy figures describe these noiseless generated cases and are not an identity criterion.

### Corrected near-grid controls

All 48 `near_grid` targets were checked from their round-tripped literals: exactly one free coefficient per target is a dyadic value shifted by `+/-1e-10`. U returned a candidate on 38 cases. It generated the corresponding unperturbed-grid wrong-law proposal in all 38, but all 38 failed the relative-residual admission gate; none was selected. There were 10 fit refusals, which are misses and provide no selected-proposal opportunity. U selected two mathematically proved *perturbed* targets in this regime; neither was the unperturbed control law. This preserves the distinction between the corrected negative control and successful recovery of the actual perturbed equation.

## Numerical guardrails and identity semantics

All scheduled arms had 206 hits at the three-split `1e-12` threshold. At `1e-24`, U had 203 versus A 200. U lost no A hit at either threshold. It introduced no boundary-invalid or invalid held-out output versus A. U also lost no exact identity proved by R or D.

The canonical key proves identity only for this bounded supported grammar, interpreting each parsed binary64 literal as its exact rational value and allowing the implemented exact arithmetic regrouping/reordering plus sine oddness and cosine evenness rules. This is a real-function statement on the common domain, not a promise of bit-identical binary64 execution. For expressions not equal under the key, disjoint outward interval enclosures at an in-domain point disprove identity; overlap or unsupported/domain-uncertain evaluation remains unresolved. The independent audit's second check accounted for 109 U proofs by addition/multiplication AC normalization and 17 additional proofs by sine oddness, with no proof requiring an unreviewed rule. Numerical samples alone were not used as proof.

## Resource accounting

The exact summary, raw receipt archive and complete per-arm portability comparison are under `results/arm64/`.

| Stage | Process CPU (s) | Child CPU (s) | Elapsed (s) |
|---|---:|---:|---:|
| Training and four live policy decisions | 6.091 | 76.795 | 83.315 |
| Assessment scoring | 8.065 | 10.922 | 18.527 |
| Verification replay | 8.016 | 10.894 | 18.441 |
| **Total measured stages** | **22.172** | **98.611** | **120.283** |

The summed process-tree CPU across those stages is 120.783 seconds. The maximum fit child CPU was 0.540 seconds, below its six-second cap. Training used 118,414 reported fit-loss attempts, 1,777 starts, 73,219,825 pair visits, 123,396 max-feature observations and 1,028 projection checks. U's standalone caller-inclusive cost was 74.341 seconds versus A 70.501 seconds, a 5.45% increment (the frozen 15% ceiling is met; the x86 archive reports 5.82%). Child-only U overhead was 2.82%; the report uses the larger total-process measure for acceptance. R and D standalone totals were 72.743 and 72.185 seconds. The complete stages are well below each 480-process-CPU-second and 600-elapsed-second outer cap.

Compilation, tests and post-run offline audit are separate from the policy-cost comparison. This ARM run is slower than the x86 run in total fixture CPU, as expected on different CPUs, but the result does not mix its cost into the x86-vs-ARM score comparison.

## Interpretation and limitations

The evidence supports an explicit, opt-in post-fit coefficient reconstruction step for this restricted synthetic workload. It improves exact coefficient identities without reducing the original fit's high-accuracy guardrails. It does **not** address the upstream structure failures: 34/240 cases had no returned model, and all 20 primary misses were residual refusals before reconstruction could help. The selected policies are specialized to small coefficient neighborhoods and exact, noiseless targets; there is no evidence here about noisy observations, arbitrary coefficient priors, broader grammars, general symbolic regression competitiveness or default-policy changes.

A fresh prospective confirmation should freeze the same deterministic U contract and compare it with A, R and D on disjoint datasets before production integration. The port check itself is not a fresh confirmation.

## Minimal reusable C++20 API proposal

If a separate prospective confirmation passes, consider a standalone header-only API, for example:

```cpp
CoefficientReconstructionResult reconstructCoefficients(
    const RegressionProblem& trainingProblem,
    const Expression& incumbent,
    const CoefficientReconstructionConfig& config);
```

Recommended contract:

1. The input is an immutable expression plus training observations. The operation has no access to assessment/test data and does not rerun or alter structural search.
2. The caller explicitly selects bounded proposal families (rational denominator cap and/or decimal quantum), proposal radii/order, and hard limits for proposals, expression nodes/depth, workspace bytes, evaluations and optimizer/loss work. No implicit unbounded enumeration.
3. Every literal replacement is generated independently from the original incumbent. Do not chain proposals. Preserve the incumbent as the initial result and fallback.
4. Reparse and validate every trial using the ordinary grammar, constant bounds, expression limits and strict-FP evaluator. Reject domain-invalid/nonfinite training rows and training-derived boundary probes.
5. Admission uses a documented scale-aware relative L2 residual ceiling and a **strictly** lower training L2 norm than the current best. Resolve exact ties by stable input order: incumbent first, then configured proposal-family order, then increasing radius and deterministic literal traversal. Never use held-out scores.
6. Return the selected expression paired with its recomputed fitness, source policy, refusal/rejection counts, proposal count, evaluation count and consumed resource counters. If no proposal qualifies, return the original unchanged. Explicit refusal is not an error and never loses the incumbent.
7. Candidate value edits intentionally change the mathematical model; this is not a floating-point-safe simplifier and makes no global-equivalence claim.

Keep this API separate from `symbolicRegression()` initially. A later opt-in post-fit integration can reuse the public regression evaluator and fitting contracts, but should be a separate decision and must not change defaults. Regression coverage should include: R-only, D-only and pooled wins; pooled identity-set retention; exact-loss ties and deterministic ordering; malformed/unsupported/over-limit expressions; zero and near-zero scales; residual threshold boundaries; nonfinite/domain-invalid rows and boundary probes; no candidate and legitimate refusal; overflow/checked budget exhaustion; expression/fitness pairing; held-out-data isolation; repeated-run determinism; multi-TU/header-only linkage; installed consumer; and serial/concurrent calls.
