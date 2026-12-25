# Fresh nonlinear-gradient confirmation results

## Decision

**The predeclared engineering acceptance criteria pass.** On 72 fresh paired
datasets, tightening the LM gradient tolerance from `1e-10` to `1e-14` added
59 boundary-qualified all-three-split `1e-24` numerical hits (59 wins, zero
losses, 13 ties). The paired two-sided exact sign test is `p = 3.47e-18`; the
dataset-paired percentile bootstrap 95% interval for the recovery difference
is `[0.722, 0.903]`. Both families gained. The gradient refit used 1.033 times
baseline refit-child CPU, all standalone trace+screen+refit cases stayed below
6 seconds, no prior `1e-12` hit was lost, and it introduced no sampled or
boundary invalid prediction beyond the baseline.

This establishes a large coefficient-precision improvement on these two
families. It **does not establish exact equation discovery**: all 216 refit
winners have independently generated interval counterexamples against their
generating real functions. No candidate is proved equivalent. This result is
not a reason to change a global LM default; it supports only considering an
opt-in, family-qualified refinement proposal after broader review.

## Frozen design and data separation

The run followed `PLAN.md` and the committed schedule unchanged: 36 log/radical
and 36 exponential-product datasets, 12 per family in each of three training
sampler modes. Coefficients were generated independently from a fixed
seed-derived stream. Each dataset had 128 training rows, 256 interpolation
rows, and 256 wider-domain rows. The log/radical training box was
`[0.15,1.6]^2`, with assessment box `[0.02,2.5]^2`; the exponential-product
training box was `[-0.8,0.8]^3`, with wider assessment box `[-1.44,1.44]^3`.
The generated target and assessment observations remained outside search,
fitting and model selection. Candidate selection and every reported primary
comparison use the frozen training-only SdivScale policy.

Each dataset has one shared ordinary 20-generation trajectory and one dual
screen over the same full 160-slot generation/rank pool. Exactly three
full-pool refits then used the same selected pair, coefficient mask, initial
coefficients, 128-attempt per-fit cap and training selection. There were 72
traces, 72 dual screens and 216 refits. All three arms retained the same
starting generation/rank identities and start scores. The winning
generation/rank never changed across tolerance arms; literal coefficients
changed in 64/72 gradient-vs-base expressions and 7/72 combined-vs-gradient
expressions. No operator-tree structure changed between the tolerance arms.

## Numerical recovery

A hit below requires training, interpolation and the 256-row wider-domain MSE
all to meet the threshold. “Boundary-qualified” additionally requires the
same finite boundary probes to be valid. These are numerical thresholds, not
symbolic equivalence claims.

| Family | Arm | `1e-12` raw / qualified | `1e-18` raw / qualified | `1e-24` raw / qualified | `1e-28` raw / qualified |
|---|---|---:|---:|---:|---:|
| Log/radical (36) | Base | 35 / 35 | 35 / 35 | 1 / 1 | 0 / 0 |
|  | Gradient only | 35 / 35 | 35 / 35 | 35 / 35 | 28 / 28 |
|  | Both tolerances | 35 / 35 | 35 / 35 | 35 / 35 | 28 / 28 |
| Exponential product (36) | Base | 27 / 25 | 22 / 21 | 0 / 0 | 0 / 0 |
|  | Gradient only | 27 / 25 | 27 / 25 | 27 / 25 | 13 / 12 |
|  | Both tolerances | 27 / 25 | 27 / 25 | 27 / 25 | 13 / 12 |
| Pooled (72) | Base | 62 / 60 | 57 / 56 | 1 / 1 | 0 / 0 |
|  | Gradient only | 62 / 60 | 62 / 60 | 62 / 60 | 41 / 40 |
|  | Both tolerances | 62 / 60 | 62 / 60 | 62 / 60 | 41 / 40 |

The primary `1e-24` boundary-qualified paired results were:

| Family | Wins | Losses | Ties | Net | Exact paired p | 95% paired bootstrap CI |
|---|---:|---:|---:|---:|---:|---:|
| Log/radical | 34 | 0 | 2 | +34 | `1.16e-10` | `[0.861, 1.000]` |
| Exponential product | 25 | 0 | 11 | +25 | `5.96e-8` | `[0.528, 0.833]` |
| Pooled | 59 | 0 | 13 | +59 | `3.47e-18` | `[0.722, 0.903]` |

At the paired `1e-12` boundary-qualified threshold both baseline and gradient
had 60/72 hits, with no lost baseline hit. The previous archived 79-dataset
result remains unchanged and was not refit: its 60 baseline and 60
gradient-only all-three `1e-12` hits are recorded by the independently
reproduced audit.

Median train/interpolation/wider MSEs were:

| Family | Arm | Training | Interpolation | Wider domain |
|---|---|---:|---:|---:|
| Log/radical | Base | `3.44e-23` | `3.71e-23` | `8.52e-22` |
|  | Gradient only | `7.86e-32` | `8.32e-32` | `1.40e-31` |
|  | Both tolerances | `6.36e-32` | `6.80e-32` | `1.05e-31` |
| Exponential product | Base | `1.33e-22` | `3.30e-22` | `6.15e-20` |
|  | Gradient only | `4.63e-30` | `4.41e-30` | `2.76e-27` |
|  | Both tolerances | `4.63e-30` | `4.41e-30` | `2.76e-27` |

Gradient-only lowered median error on every split and family. The only
continuous-error adverse paired case was exponential-product seed `31418012`:
interpolation MSE increased from `3.391257191158076e-4` to
`3.391257197478620e-4` (relative `1.86e-9`), and wider MSE from
`3.3115828340772404e-3` to `3.311582845567976e-3` (relative `3.47e-9`).
Training MSE was lower. It was not a threshold-recovery loss.

## Coefficients, model selection and identity

The pinned family-specific `shape(expr, family)` diagnostic supported the
canonical family form in 35/36 log/radical and 25/36 exponential-product
winners in every tolerance arm. The same candidates were shape-supported in
all arms. Among supported winners, median maximum absolute canonical
parameter error fell from `3.20e-9` to `2.66e-14` for log/radical, and from
`5.35e-10` to `1.81e-13` for exponential product. The optimizer made existing
candidate coefficients substantially more accurate; it did not select a
different generation/rank or discover a new structure.

The exponential-product target has no additive bias. On the 25 canonical-form
selected winners, median absolute fitted bias improved from `4.86e-10` to
`1.39e-13` (maximum `1.20e-11`), but remained nonzero in all 25. Thus the
apparently unnecessary bias shrank substantially but was not eliminated.

The supplied interval checker produced 216/216 disjoint-counterexample
dispositions for refit winners, 72/72 for the family-specific wrong-law
controls, and 71 disproved / 1 unresolved for ordinary evolutionary winners.
There were zero proved identities. A disjoint enclosure is a real-function
counterexample. “Unresolved” is not proof. These dispositions are separate
from strict binary64 predictions and finite boundary checks.

The intentionally wrong exponential control replaces `exp(z)` with `1+z`.
It reached median training/interpolation/wider MSEs
`1.04e-5` / `9.37e-6` / `1.70e-3`, but had zero all-three `1e-12` hits and was
interval-disproved for all 36 targets. The affine log/radical wrong-law
control had median MSE `1.23` / `1.23` / `2.45`, zero all-three `1e-12` hits
and 36 counterexamples. These controls demonstrate why in-box numerical fit
alone is insufficient. Neither control was fit or used in candidate
selection.

The separately reported ordinary short evolutionary trajectory had zero
all-three `1e-12` hits in either family. Its median train/interpolation/wider
MSE was `8.11e-4` / `1.13e-3` / `1.53e-2` for log/radical and
`1.74e-3` / `1.68e-3` / `3.49e-2` for exponential product. This is the
predeclared 20-generation diagnostic trajectory, not a new long-search
baseline.

Four exponential-product winners (`31418010`, `31418013`, `31418021`,
`31418029`) failed the finite boundary probes in every arm. All four were
outside the restricted canonical shape. No candidate had a nonfinite
prediction on training, interpolation, wider or wider/outside scored rows.
No new invalid case appeared under tighter tolerances. Boundary checks cover
only the finite listed points and cannot establish validity over a whole
domain.

## Work and runtime

| Refit arm | All starts (144) loss attempts | Jacobians | linear solves | Selected-winner starts (72) loss attempts | Jacobians | linear solves | Child CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 6,015 | 2,728 | 3,549 | 2,102 | 1,015 | 1,137 | 2.489 s |
| Gradient only | 6,483 | 2,872 | 3,905 | 2,304 | 1,104 | 1,260 | 2.572 s |
| Both tolerances | 6,677 | 2,917 | 4,063 | 2,349 | 1,114 | 1,289 | 2.592 s |

Gradient-only added 7.8% all-start loss attempts and 3.3% aggregate refit
child CPU relative to base. The maximum individual refit child was 0.078 s.
Median conservative standalone trace+dual-screen+one-arm costs were 2.127 s
(base), 2.129 s (gradient) and 2.129 s (both); the maximum was 4.409 s. All
were below the 6-second guardrail.

All-start stopping reasons (base / gradient / both) were gradient tolerance
`107 / 75 / 83`, step tolerance `10 / 42 / 34`, evaluation limit
`24 / 24 / 24`, and singular system `3 / 3 / 3`. For selected winners they
were gradient tolerance `65 / 55 / 61`, step tolerance `2 / 12 / 6`,
evaluation limit `4 / 4 / 4`, and singular system `1 / 1 / 1`.

Across all 360 scheduled children, process-tree CPU / elapsed was 39.605 /
41.893 s for traces, 122.702 / 125.340 s for dual screening, and 7.653 /
11.114 s for refits. The full screen used 172.196 process-CPU / 179.372
elapsed seconds. The paired source of cost is thus dominated by proposal
screening, not the tolerance adjustment.

## Acceptance checklist

| Criterion | Result |
|---|---|
| 72/72 operational dataset IDs; exact 72 traces, 72 screens, 216 refits | Pass |
| Net at least 12 primary hits | Pass: +59 |
| Two-sided exact paired p below 0.05 | Pass: `3.47e-18` |
| Positive net in both families | Pass: +34 log/radical, +25 exponential product |
| No prior all-three `1e-12` hit lost | Pass |
| No new invalid sampled/boundary prediction | Pass; same four exp boundary failures in every arm |
| No standalone cost above 6 s | Pass; maximum 4.409 s |
| Gradient/base refit CPU ratio at most 1.25 | Pass: 1.033 |

## Remaining bottleneck and recommendation

Tighter gradient convergence is effective at removing coefficient error from
already selected nonlinear structures, at very small refit cost. The
combined tighter step tolerance does not improve the recovery counts over
gradient-only. It changes seven literal expressions but does not change any
selected generation/rank or structure.

The remaining limit is equation recovery, not fit precision alone: no
selected candidate is mathematically identical under the conservative
counterexample test; 11/36 exponential-product winners and 1/36 log/radical
winners are not even in the restricted canonical family shape, and four
exponential winners fail boundary checks. Coefficient tightening cannot
repair a missing operator argument, different structure or invalid domain.
Even on canonical forms it leaves small nonzero coefficient errors.

The next investigation should hold this gradient tolerance as a fixed
refinement arm and focus on **structure-complete candidate construction and
domain-safe selection** for nonlinear arguments, with full-pool and random
controls, exact same-start refits, wider-domain/interval checks, and strict
separation of structural recovery from numerical threshold hits. It should
not spend effort on a still tighter step tolerance unless a separate
coefficient study first shows a measurable gain. No production change is
proposed by this investigation.

## Artifacts

- `results/fresh-screen-20261225.tar.gz`: complete immutable raw screen,
  scores, domain checks, interval witnesses and per-run analysis.
- `results/analysis-summary.json`: aggregate machine-readable results.
- `results/per-run-analysis.jsonl`: all 72 paired records and expressions.
- `results/process-accounting.jsonl` and `ACCOUNTING.md`: charge ledger.
- `EXECUTABLE_SHA256SUMS`, `SOURCE_SHA256SUMS` and
  `results/RAW_SHA256SUMS`: reproducibility digests.
- `schedule.tsv`, `build.sh`, `screen.py`, `postprocess.py`, `postrun.sh` and
  `analyze.py`: runnable schedule, build, execution and analysis.
