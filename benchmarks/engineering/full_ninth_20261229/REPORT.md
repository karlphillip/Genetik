# Funding the ninth fit preserves both ordinary starts and the retry

**On 256 fresh datasets the full retry N proved 144 identities, compared
with 138 for J and 102 for the equally funded random control R.** N
retained every J proof and strict numerical hit. It used 0.77% more
alternative LM attempts than J overall, with 25 cases exceeding J's
1,024-attempt limit. The largest new-panel charge was 1,141.

The [frozen criteria](PLAN.md) passed for this x86-64 engineering screen.
All six additional proofs were sine-cosine products with grid coefficients.
The evidence supports a portability check and a separate design review.
No public API, search behavior, default or production limit changed.

[Case table](evidence/per_case.csv) · [Paired cases and accounting](evidence/decision.json) · [Reproduction](README.md) · [Jetson handoff](JETSON_TASK.md)

## What was measured

[Source and plan](https://github.com/karlphillip/Genetik/commit/bdb6b9bbff73a5045335d53aa5bb522c5649a7d6)
were pinned before the measured fit run on
[production](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
The previous [deferred-single investigation](https://github.com/karlphillip/Genetik/commit/879c9c8c1c41130f65a3a7d37700a78bd8cc8347)
found that replacing either the second single or the sixth pair could
discard a unique solution. Its [ARM64 replay](https://github.com/karlphillip/Genetik/commit/e6a86983b74043a90f71f51d6e0dabf07167ef98)
reproduced the losses. The prior 139,391-attempt figure was an estimate
assembled from two different eight-start schedules. Here one native
process actually runs the full sequence through public Genetik fit calls.

B runs the released fitNonlinearPair() and reconstructCoefficients()
path. It declined on training residual in all 497 cases. In this
experimental wrapper, T fits two single terms and six pairs on that
refusal. Every ordinary seed includes an intercept. The three extensions
preserve all eight ordinary fits and stop if any is admitted. On eight
refusals they consider pairs one through five whose fit used all 128
attempts. A ninth start removes the outer intercept from the original
seed, fits and reconstructs its coefficients. No eligible source means
no extra call.

- J chooses the first eligible pair, using at most 128 attempts from
  what remains of 1,024.
- N chooses the same pair with a separate 128-attempt allowance.
- R draws uniformly from the same eligible pairs with the same allowance
  as N. R controls for access to an extra fit. Actual work can differ.

## Primary comparison

| Policy | Proofs | Strict hits | Returns | Ninth starts | LM attempts after B | CPU including B, s |
|---|---:|---:|---:|---:|---:|---:|
| B | 0 | 0 | 0 | — | — | 67.01 |
| T | 86 | 120 | 120 | 0 | 182,521 | 108.73 |
| J | 138 | 184 | 186 | 130 | 188,200 | 110.03 |
| N | 144 | 193 | 195 | 132 | 189,644 | 109.65 |
| R | 102 | 142 | 142 | 132 | 190,696 | 110.46 |

The table includes all 256 new datasets, counting refusals as misses.
The shared B cost is counted in each row. Summing those rows would
double-count CPU. N/J inclusive CPU was 0.9966. Treat that small
difference as comparable cost. Timings are a single sequential run with
randomized alternative order. The work ceiling bounds alternative LM
loss attempts only. Screening, baseline fitting and reconstruction are
separate. N made 1,050,504 reconstruction evaluations in the fresh panel.

| Proof comparison | Wins | Losses | Ties | Exact paired p | Holm p |
|---|---:|---:|---:|---:|---:|
| N vs J | 6 | 0 | 250 | 0.03125 | 0.03125 |
| N vs R | 45 | 3 | 208 | 1.313e-10 | 2.625e-10 |

The two-sided tests use only discordant datasets, with Holm correction
across the two planned comparisons. The N/J result meets the six-proof
minimum exactly. Its net advantage is 2.34 percentage points. The
comparisons use independent draws of inputs from a fixed family mix,
including 96 sine-cosine product cases. They do not measure performance
on arbitrary laws or relative performance against other frameworks.

### Where additional attempts mattered

In 124 fresh cases no retry was triggered. In 92, J had enough remaining
budget for a full retry and its result matched N. There were 38 partial J
grants and two zero-slack cases. Of these 40, N spent more than 1,024
attempts in 25 and returned nine additional models. All nine met the
strict numerical threshold. Six also met the proof criterion.

| Fresh ID | J allowance | N attempts on retry | Extra attempts above 1,024 |
|---|---:|---:|---:|
| 137900114 | 26 | 112 | 86 |
| 137900121 | 17 | 117 | 100 |
| 137900157 | 0 | 19 | 19 |
| 137900182 | 40 | 92 | 52 |
| 137900189 | 63 | 102 | 39 |
| 137900194 | 26 | 87 | 61 |

Those six proofs account for 357 of the 1,444 additional attempts.
For example, J had no allowance left for 137900157. N needed 19 attempts
to obtain a model whose reconstructed form proves the following law.

```text
-0.375 * sin(0.5 * x0 * x1) * cos(0.75 * x2) + 0.625 * cos(0.5 * x0)
```

N and R chose different sources on 98 of 132 retries. R alone proved
137900010, 137900034 and 137900037. Choosing the first eligible pair
outperformed uniform selection in aggregate, with exceptions.

## Generalization and mathematical scope

| Family | n | T proofs | J proofs | N proofs | R proofs | N strict |
|---|---:|---:|---:|---:|---:|---:|
| Nonlinear product | 48 | 17 | 31 | 31 | 23 | 39 |
| Sine-cosine product | 96 | 25 | 60 | 66 | 34 | 89 |
| Cosine contrast | 16 | 9 | 12 | 12 | 10 | 16 |
| Biased product | 16 | 4 | 4 | 4 | 4 | 6 |
| Sine offset | 16 | 2 | 2 | 2 | 2 | 2 |
| Triple sine | 16 | 0 | 0 | 0 | 0 | 0 |
| Mixed argument | 16 | 12 | 12 | 12 | 12 | 16 |
| Single term | 16 | 5 | 5 | 5 | 5 | 9 |
| Trigonometric product with linear term | 16 | 12 | 12 | 12 | 12 | 16 |

The [descriptive coefficient split](evidence/diagnostics.json) exposes
a much larger limitation. N proved 144 of 192 grid cases and **zero
of 64 continuously sampled cases**. On the latter it returned 50 models
and 48 were strict numerical hits, versus J's 45 strict hits. The full
retry helps numerical accuracy here. It does not show exact recovery
of arbitrary coefficients. This split also varies the generated laws
and input samples. It is not a controlled causal test of quantization.

All 144 fresh N proofs occurred after coefficient reconstruction. None of
the corresponding selected fits was already a restricted proof before
reconstruction. The other 51 returned N models had counterexamples.
For example, case 137900144 had worst-split MSE about 3.34e-32 but
contained 0.37500000000000111 in place of 0.375. The interval checker
disproved equality.

Restricted proofs use exact rational interpretation of binary64 literals,
polynomial expansion and parity of sine and cosine within the supported
grammar. They establish real-function equality within those rules.
Binary64 evaluation order can still affect prediction bits. Strict hits
require MSE at most 1e-24 on training, interpolation and outside splits,
with finite boundary probes. The 256 training inputs have distinct hashes.
After ignoring variable naming, two grid targets share a template and
literal values. Both were proof ties among T, J, N and R.

## Historical prediction and controls

For the previous 237 datasets this run executed B and N. Historical
reference outcomes were bound before execution. They never entered the
native training process. Each of the four additional legacy datasets also
ran T, J and R. Historical results are separate from the primary comparison.

- On the 192 ordinary historical inputs N used **139,391 attempts**,
  exactly 1,434 more than archived J. The live count matched the estimate
  with 18 cases above 1,024, a maximum of 1,152, 98 proofs and 135 strict
  hits. The live N CPU including B was 80.01 seconds.
- N proved all 13 regression equations, including 133900028 and the
  twelve previous J misses. It retained all 15 T proofs on the 32
  enriched stress cases, including 136900285 where the second single
  is the only success.
- Both J and N retained the three partial-budget proofs. Their retries
  used 17, 117 and 19 attempts on 131900332, 131900430 and 131900440.
  On 131901113, J made no ninth call. N spent 21 more attempts and still
  refused, illustrating the cost of unsuccessful retries.
- The [trial comparison](evidence/match.json) found no differences on
  1,928 ordinary starts and 131 additional starts across 241 cases.
  The predicted expressions, source order, counters and assessments matched.

## Validation and recommendation

[Runner records](evidence/meta.json) cover 497 cases, 1,774 fitting-policy
calls and no missing or repeated IDs. The single schedule consumed 357.37
process CPU seconds and 356.34 elapsed seconds through scoring. Peak
child RSS was 27,780 KiB. Maximum B plus any one alternative was 0.622
CPU seconds rounded up. No invalid output was selected. A separate
[arithmetic replay](evidence/cross.json) matched all 3,248 MSEs and
602 restricted proofs across 812 physical returns. The other 210 were
interval-disproved. Policies on the same input are paired observations.

The source was built with GCC 14.2 strict optimized FP. The native
contracts, 18-case rehearsal, 21 harness tests, six witness tests, 384
cap checks, two multi-translation-unit API contracts and disposable
ASan/UBSan smoke passed. Leak detection was disabled. Compiles,
rehearsals and offline analysis were separately bounded. Low-priority
qualification processes overlapped part of the panel. Timing differences
at this scale do not support a speedup claim. Checks included author
review, separately implemented accounting and mathematical crosschecks.
No independent human review or hosted CI qualification is claimed.

**Recommendation.** Verify portability before considering any API proposal.
Keep a strict 1,024-attempt caller limit inviolable. An explicitly larger
allowance can help, but should be charged only on eligible refusals. The
next generalization question is coefficient identifiability on non-grid
inputs, including whether different literals can produce indistinguishable
training predictions. The current result applies to this bounded
three-variable dictionary and clean synthetic data.
