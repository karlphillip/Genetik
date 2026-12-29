# Adaptive retries recover missed equations but can start too late

**The adaptive cap recovered all three prior primary equations and kept
the displacement counterexample.** On 192 fresh cases it added five
restricted proofs over requiring a full 128 attempts in reserve. It still
missed twelve equations recovered by the more aggressive eighth-slot
replacement. All twelve were sine–cosine products.

[Fixed plan](PLAN.md) · [Reproduction](README.md) · [Per-case decisions](evidence/per_case.csv) · [Resource audit](evidence/recount.json) · [ARM64 replay task](JETSON_TASK.md)

The [frozen source](https://github.com/karlphillip/Genetik/commit/c13f61006a3472c1c5dad62bf2366f11fc0556bb)
is based on [production](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
This is an isolated, synthetic, public-API engineering benchmark. No library
files or defaults changed. The new evaluation covers clean inputs from
specified families. It cannot establish general symbolic regression
performance or a competitive ranking.

## What changed

The released pair fitter B can decline on training residual. On that
outcome T fits two single terms and six pairs, each with a free intercept,
using at most 128 LM loss attempts per start. F can replace the last pair
with a new fit of the first stalled pair without its intercept. That
schedule can [discard a correct eighth fit](https://github.com/karlphillip/Genetik/blob/8d84eabbd14755e150999ea61e5453723d6fe2f3/benchmarks/engineering/last_slot_displacement_20261229/REPORT.md).

G, J, V and W complete T first. They keep every admitted model. Only
after refusal may they make one more attempt from an earlier seed with its
outer intercept removed. G needs a full 128 attempts available. J sets the
objective budget and the fit limit to **min(128, 1,024 − actual T attempts)**.
At zero remainder it skips the call. G and J use the first eligible pair.
V uses the lowest relative training residual and W a balanced random draw
among eligible pairs. Eligibility stays fixed to capped starts in slots
three through seven. Neither the eighth start nor any held-out row chooses
the retry. This is a nine-start policy with the same extension LM budget.
Reconstruction, screening, and B are separate costs.

## Fresh comparison

The 192 fresh inputs are independent of selection by rank or earlier fit
outcome. Two product families account for 128 of them. The 18 regression
cases below are excluded. There were no invalid outputs or excluded-shape
acceptances. All fresh returned models met the numerical criterion.
A restricted proof requires symbolic equality using exact rational
interpretation of the stored binary64 literals and the fixed rewrite rules.

| Policy | Restricted proofs | Strict numerical hits | Refusals | Extension starts | Extension LM attempts | CPU s incl. B |
|---|---:|---:|---:|---:|---:|---:|
| B, released pair fitter | 0 | 0 | 192 | — | — | 52.81 |
| T, all original starts | 53 | 81 | 111 | 1,536 | 144,626 | 87.08 |
| F, replace slot eight | 105 | 144 | 48 | 1,536 | 138,934 | 85.46 |
| G, reserve a full retry | 88 | 125 | 67 | 1,610 | 147,851 | 87.41 |
| J, spend remaining attempts | 93 | 132 | 60 | 1,640 | 149,577 | 87.89 |
| V, rank by training residual | 88 | 124 | 68 | 1,640 | 149,543 | 87.90 |
| W, uniform eligible pair | 70 | 102 | 90 | 1,640 | 150,375 | 87.69 |

The strict criterion requires finite results at sampled probes and MSE at
most 1e-24 on training, interpolation and outside-box splits. For example,
J's 132 numerical hits include **39 disproved identities**. All 93 J proofs
are within the restricted rules. Binary64 execution equality is a separate
question. Family counts in the next table are proofs / strict hits.

| Fresh family | n | T | F | G | J | V | W |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sine × exponential, cosine partner | 64 | 18/26 | 40/54 | 39/52 | 40/54 | 38/50 | 29/41 |
| Sine × cosine, cosine partner | 64 | 19/31 | 47/63 | 31/46 | 35/51 | 32/47 | 24/36 |
| Cosine contrast | 16 | 10/13 | 12/16 | 12/16 | 12/16 | 12/16 | 11/14 |
| Product with offset | 16 | 5/9 | 5/9 | 5/9 | 5/9 | 5/9 | 5/9 |
| Sine with offset | 16 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 |
| Excluded triple sine | 16 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

| Restricted identity, J versus | Wins | Losses | Ties | Two-sided exact p | Holm p |
|---|---:|---:|---:|---:|---:|
| G | 5 | 0 | 187 | 0.0625 | 0.0625 |
| T | 40 | 0 | 152 | 1.82e-12 | 5.46e-12 |
| F | 0 | 12 | 180 | 0.000488 | 0.000977 |

The mechanism helped on this panel. The five-proof advantage over G
is inconclusive at 0.05. J retains T and G by construction on completed
runs, so signed comparisons have limited interpretive value. J beat V
8 to 3 with 181 ties and W 25 to 2 with 165 ties. Both were secondary
comparisons. No algorithm was tuned to these results.

## Where the attempts went

G made 74 full-budget retries. J reproduced them and made **30 additional
partial retries**. Twenty ended at the evaluation limit and ten at minimum
step. The 30 extra fits consumed 1,726 attempts and 14,742 reconstruction
evaluations. They added seven strict numerical hits including five proofs.
J's CPU was 0.55% above G and 2.84% above F, within the 10% guardrail.
These small timing differences are descriptive. Separate verification
builds overlapped part of the panel.

The [twelve F-only cases](evidence/opportunity.json) all chose the
first pair (slot three) for the retry. In ten cases J used the identical
seed but exhausted the 7–57 remaining attempts. Two had zero attempts
left. F spent 19–127 attempts on the successful no-intercept fits. In
aggregate those twelve F fits spent 1,246 attempts, while J had 308
available. T's second single term alone consumed 1,461 attempts in these
cases. Work cannot be transferred across IDs.

## Regression cases

The [earlier controls](controls.json) include every prior insufficient-slack
case and the separate displacement incident. All split hashes, B/T/F
basis choices, selected expressions and attempt counts matched the earlier
x86-64 records. All three of the earlier primary misses were recovered,
including one using exactly its remaining 117 attempts.

| Retained ID | T attempts | J grant | J used | Observed outcome |
|---|---:|---:|---:|---|
| 131900332 | 919 | 105 | 17 | Proof |
| 131900430 | 907 | 117 | 117 | Proof |
| 131900440 | 943 | 81 | 19 | Proof |
| 131900700 | 901 | 123 | 25 | Proof |
| 131901302 | 988 | 36 | 36 | Proof at evaluation limit |
| 131901113 | 1,024 | 0 | 0 | No retry |
| 133900028 | 710 | 0 | 0 | T's exact eighth fit preserved |

On the incident, F still declined. T, G, J, V and W kept the same exact
model. Across the 18 controls J returned nine models, eight strict hits
and six proofs. These outcomes diagnose earlier decisions and are
excluded from fresh comparisons.

## Post-hoc opportunity

In the [saved trial audit](evidence/opportunity.json), the second single
term **never passed admission in 786 distinct routed inputs**. This count
covers 465 of 480 earlier cases, 128 translation cases, 192 fresh cases
and the incident. It excludes the 17 repeated controls and the 15 earlier
inputs resolved by B. The first single did matter, winning 36 times.
There are relatively few laws favoring single terms in these panels.

An exploratory schedule would evaluate the first single and all six
pairs before deciding the last call. If all seven failed and a previously
eligible pair stalled, retry that pair without its offset. Otherwise fit
the second single and preserve T's original tie order. The logged trials
supply each needed result in these panels. On fresh data this replay
would give 105 proofs and 144 strict hits with eight starts, matching F
while also preserving the separate incident. The replay has no measured
runtime, and the rule was chosen after seeing these data. It cannot
guarantee retention when the second single is the only useful start.

**Next test.** Compare this deferred decision prospectively with T, F
and J, including fresh single-term laws deliberately capable of ranking
second, offset controls and unfiltered nonlinear products. Report any lost
second-single winner separately. Keep adaptive J as the retention baseline
while the eight-start alternatives remain experimental.

## Verification and cost

- GCC 14.2 strict Release, x86-64, Python 3.12.16 and SymPy 1.14.0.
  Plan, schedule and native fitter were pinned before the scheduled calls.
  See [metadata](evidence/meta.json) and the [raw fit traces](evidence/runs.jsonl.gz).
- All 210 IDs completed once with 1,470 training calls. The panel through
  scoring used **301.45 process CPU seconds, 300.72 elapsed seconds and
  26,268 KiB maximum child RSS**. The highest B-plus-extension cost was
  0.782 CPU seconds. The table charges B to each policy for comparison.
  Physical accounting includes it once. The LM ceiling is per extension.
- The [secondary algebra and score check](evidence/cross.json) reproduced
  2,932 MSE values for 733 outputs including repeated models across policies.
  It found 516 identities, no extra exponential identities and no score drift.
  The portable replay reproduced summary, per-case outcomes, witnesses and
  the separate [recount](evidence/recount.json).
- Native routing contracts checked each spent budget from 0 to 1,024.
  On disposable inputs the real LM sweep passed all 384 checks covering
  caps 1–128 under local, objective and combined limits. All 128 caps
  were saturated on that example. The 16 harness tests, four additional
  accounting tests, six witness tests, focused coefficient reconstruction
  and nonlinear pair contracts and disposable ASan/UBSan smoke passed.
  Leak detection was disabled for that smoke. An initial auxiliary test
  build required an explicit ExpressionParsing header, fixed before the
  sweep. Compilation and checks are outside the timed panel.
- I verified the preceding [ARM64 evidence](https://github.com/karlphillip/Genetik/tree/374c90e4a2be1e6c65b9173f88e15aa4ef82c3bb/benchmarks/engineering/last_slot_displacement_20261229/arm64-jetson)
  with its checksums and offline decision, witness and score replays.
  It describes the earlier experiment. ARM64 has not run the adaptive
  panel at the time of this report.
