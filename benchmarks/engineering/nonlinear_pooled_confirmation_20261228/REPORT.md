# Prospective confirmation of combined coefficient reconstruction

**The combined policy passed all prespecified criteria on x86-64.**
It proved exact real-function identities for 124 of 144 fresh equations
with dyadic, simple-fraction or hundredth coefficients. Those 124 were
every case where the public fitter returned a model on that panel. The
other 20 received a residual refusal. The policy cannot repair a missing
structure or recover an equation when the underlying fitter declines.

The [protocol and runnable code](https://github.com/karlphillip/Genetik/tree/3e6a9715aa97e188b5412946f1f627a9c25e6fed/benchmarks/engineering/nonlinear_pooled_confirmation_20261228)
were published before generating any scheduled outcomes. All 240 new IDs
completed once. No candidates or costs were lost. The merged production
reference is 64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8.
No production behavior changed.

## What changed

Each ID received one public fit. The original expression (A) was the
starting point for every policy. R proposed simple fractions, D proposed
hundredths, and U generated both lists independently, in that order.
U rescored the original and every trial itself. A proposal had to pass
grammar, domain and relative residual checks and reduce training L2 error
strictly. The first minimum won ties. Neither coefficient category nor
held-out observations entered selection. Interpolation, exterior scores,
proof checks and counterexamples followed training decision freeze.

| Arm | Primary proofs / 144 | All proofs / 240 | All splits ≤ 1e-24 MSE | All splits ≤ 1e-12 MSE | Attributed CPU (s) |
|---|---:|---:|---:|---:|---:|
| A, original | 0 | 0 | 200 | 206 | 27.994 |
| R, denominator ≤ 32 | 80 | 82 | 201 | 206 | 29.067 |
| D, hundredths | 45 | 45 | 202 | 206 | 28.662 |
| **U, both** | **124** | **126** | **203** | **206** | **29.624** |

On the primary panel U preserved every identity and added at least
44 versus either single proposal policy. All three comparisons passed
the minimum net gain of 16 and the Holm-adjusted significance test.

| U versus | Wins | Losses | Ties | Holm-adjusted exact McNemar p |
|---|---:|---:|---:|---:|
| A | 124 | 0 | 20 | 2.82e-37 |
| R | 44 | 0 | 100 | 1.14e-13 |
| D | 79 | 0 | 65 | 6.62e-24 |

Across the full panel U kept 73 original expressions and selected 89 R
and 44 D proposals. The 34 refusals count as misses. U tested 590 trials,
of which 524 passed admission and 66 failed the residual gate. All 133
changed expressions reduced both interpolation and exterior MSE versus A.
There were no exterior MSE increases versus any arm, no new invalids and
no lost baseline hits. This improvement chiefly concerns the coefficient
values and exact identities. All arms already had 206 hits at 1e-12.

| Coefficients | Scheduled | Fit returned | R proofs | D proofs | U proofs |
|---|---:|---:|---:|---:|---:|
| Dyadic | 48 | 40 | 40 | 0 | 40 |
| Simple fraction | 48 | 39 | 39 | 0 | 39 |
| Hundredths | 48 | 45 | 1 | 45 | 45 |
| Continuous | 48 | 44 | 0 | 0 | 0 |
| Perturbed dyadic | 48 | 38 | 2 | 0 | 2 |

| Family | Fits / 40 | Primary U proofs / 24 | All U proofs / 40 | Three-split 1e-24 hits A / U |
|---|---:|---:|---:|---:|
| Log and radical | 34 | 22 | 22 | 34 / 34 |
| Exponential product | 40 | 24 | 24 | 39 / 40 |
| Sine product | 30 | 19 | 19 | 25 / 27 |
| Cosine product | 35 | 20 | 21 | 35 / 35 |
| Exponential sum | 37 | 23 | 24 | 37 / 37 |
| Nested | 30 | 16 | 16 | 30 / 30 |

## Negative controls and meaning of an identity

All 48 near-grid controls contained exactly one dyadic perturbed by
±1e-10. In all 38 cases with a model, U proposed the wrong unperturbed
equation and the training residual gate rejected it. Ten refusals gave
no opportunity to test rounding. The two proved near-grid cases are
especially informative. In IDs 106000154 and 106000193, the original
model had already fitted the perturbed coefficient exactly. The 1e-14
trial repaired other constants while preserving the perturbation.
The 1e-8 trial erased it and failed admission in both cases.

For example, the accepted expression for 106000154 was

```text
0.4375000001 * cos(0.8125 * (x1 * x2)) + 0.5625 * sin(0.625 * x0)
```

The second algebraic check confirmed 109 U identities using addition and
multiplication reordering and regrouping alone. Another 17 also used sine
oddness. All 80 other U outputs were interval-disproved. Each identity
interprets the parsed double as its exact rational value on the common
real domain. Agreement with the generating program bit for bit occurred
for 62 U models on all training rows and 44 across all three splits.
The tests give no guarantee of exact binary64 evaluation, unique identification,
noise robustness or general recovery of unknown nonlinear structures.

## Resource cost and verification

Training, scoring and native replay together used 50.205 measured process
and child CPU seconds and 50.121 elapsed seconds. The longest fit child
used 0.259 CPU seconds or less. Stage totals exclude compilation, tests,
postprocessing and publication. See [environment and timings](evidence/environment.json).
Each arm's standalone cost includes the common fit once plus its directly
measured Python controller and native scoring calls. U added 1.630 CPU
seconds to A, or **5.82%** against the 15% ceiling. A child-only
calculation would give 3.68%. These are single-host harness costs.

All 24 tests passed. Native verification replayed every frozen decision
and both scored outputs byte for byte without refitting. The offline audit
recomputed stable minima, proposal lists, evidence associations, identity
proofs, interval witnesses and summary from saved records. Its second
algebraic check uses different code. This is author verification. No
independent reviewer or hosted CI result is asserted.

[Summary](evidence/summary.json) · [Offline audit](evidence/audit.json) ·
[Compressed per-ID evidence](evidence/records.json.gz) · [Native reproduction](README.md)

From this benchmark directory, verify the published evidence without
compiling anything or dispatching new fits.

```bash
set -euo pipefail
sha256sum --strict -c SHA256SUMS
sha256sum --strict -c EVIDENCE.sha256
python3 -B audit_results.py | diff -u evidence/audit.json -
```

The gzip payload is JSON containing requests, receipts with hex-encoded
subprocess bytes, training and per_id JSONL strings, the frozen training
hash, stage costs and summary. The offline audit uses saved row scores.
The native stages independently regenerate predictions and scores.

## Recommendation

Check this exact policy on ARM64, then consider a bounded, opt-in C++
coefficient postprocessor with explicit caller choice of coefficient
families. Always retain the original unless training residual strictly
improves. Preserve refusals. The present results give no reason to switch
the default or claim a general advantage over other frameworks. The
20 primary misses all occurred upstream of coefficient reconstruction,
including eight nested and five sine-product cases.
