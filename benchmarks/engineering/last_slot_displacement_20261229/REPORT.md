# When an extra fitting opportunity costs an exact equation

**Replacing the eighth fit can lose a correct equation.** On a separate
counterexample, the ordinary eight-start extension T recovered an exact
sine-plus-cosine law. All three replacement policies declined to return
a model. The same loss reproduced on the earlier published executable.
The change is in an experimental scheduling policy. There is no change
to the production Genetik search or to its defaults.

[One-case record](evidence/incident/previous_binary.json) · [Frozen panel plan](PLAN.md) · [Reproduction](README.md) · [ARM64 task](JETSON_TASK.md)

## Why it happens

For synthetic ID **133900028**, the target is

```text
0.75 sin(x0 + 1.125 x2²) + 0.5 cos(0.625 x2) − 0.75
```

The released nonlinear pair fitter B refused on residual. The additional
experimental search considered 52,992 combinations. The correct pair
ranked sixth among paired starts, following two single starts. The first
seven fits used 627 LM loss attempts. Three exhausted their individual
128-attempt allowance. None met the relative training residual threshold
of 1e-12. The best relative residual at that point was 7.16e-5.

| Policy | Final action | Relative residual on final start | Total extension attempts | Result |
|---|---|---:|---:|---|
| T | Fit untouched pair 10546 | 9.70e-17 | 710 | Exact identity |
| C | Refit capped pair 10578 without its bias | 1.77e-3 | 651 | Refusal |
| R | Draw 14 picked the same pair as C | 1.77e-3 | 651 | Refusal |
| F | Refit first capped pair 10535 without its bias | 0.420 | 697 | Refusal |
| G | Finish T and stop on acceptance | 9.70e-17 | 710 | Exact identity |

T needed only 83 additional attempts. G chose the identical expression and
never took a ninth start. Training, interpolation, outside and boundary
MSE were 1.35e-33, 1.28e-33, 3.66e-33 and 2.74e-33. The generating
and returned expressions are equal as real functions under the exact
literal rules. Different evaluation order accounts for the distinction
between that proof and a bitwise execution claim.

This is a **post-panel counterexample search**. After seeing the exponential
alias described below, I used a separate deterministic generator with
trigonometric sums and products and a genuine dyadic offset. It screened
15 laws before the first eligible rank pattern. That one case went
through the six live arms, fulfilling the script's stop condition.
The limits were 1,600 rank screens and 24 eligible cases. Selection used
known support to find a stress case. It establishes a possible loss,
with no estimate of its frequency. None of its data enters the fixed
panel or the earlier confirmation. The complete [trace](evidence/incident/scan.jsonl.gz),
[assessment](evidence/incident/scores.jsonl.gz) and [audit](evidence/incident/audit.json)
are retained.

I then used the original x86-64 binary identified by SHA-256
`e900cb642cac6fd6294ad38be80c43d155a1057f594f923bb20ebffe515fa3bd`,
matching the [earlier build record](https://github.com/karlphillip/Genetik/blob/d1e33642bec65f414376445204a6266e31cb161d/benchmarks/engineering/conditional_eighth_slot_20261229/evidence/meta.json).
B, T, C, R and F reproduced their recorded decision signatures, start and
work fields, expressions and scores. The earlier binary has no G mode.
[Trials](evidence/incident/previous_trials.jsonl.gz) are provided.

## Fixed panel

Source and rules were pinned at
[`eaf955b7ee97585a9fe09f200341f6dc6c37c513`](https://github.com/karlphillip/Genetik/commit/eaf955b7ee97585a9fe09f200341f6dc6c37c513)
on `7f9e845780d1c9442822dccf1d1a2b0dedd38aab` before the scripted rank scan and scheduled fitting.
The [scan](selection.json) chose 32 translation pairs after 704 training-only
rank screens. Another 32 pairs were unfiltered. For every pair the variables,
coefficients and all input coordinates are held fixed and one variant adds
a nonzero dyadic offset. These are 64 paired constructions, **not 128
independent datasets**. All 128 inputs went through B and all five
alternatives, for 768 measured training calls with no retries.

Entries give **restricted real identities / strict numerical hits**.
Both require a returned model. The numerical criterion uses MSE at most
1e-24 on training, interpolation and outside splits, with finite probes.

| Group | Cases | B | T | C | R | F | G |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rank six, no offset | 32 | 0/0 | 18/18 | 18/30 | 18/22 | 18/19 | 18/19 |
| Rank six, offset | 32 | 0/0 | 18/18 | 18/18 | 18/18 | 18/18 | 18/18 |
| Unfiltered, no offset | 32 | 0/0 | 13/13 | 19/23 | 19/20 | 19/25 | 19/25 |
| Unfiltered, offset | 32 | 0/0 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 |
| Total | 128 | 0/0 | 62/62 | 68/84 | 68/73 | 68/75 | 68/75 |

**Zero losses in the fixed panel.** The 66 replacements all occurred
where T would have refused. The shifted and unshifted cases had the same
final basis ID in every pair. In the 64 deliberately enriched cases,
the target shape first occurred in slot eight as intended. All 36 T
successes in that group chose slot eight. But every one had already
satisfied admission in slot seven with an algebraically equivalent
product, by exp(u) exp(v) = exp(u + v). That blocked substitution in
all 36, including 32 with a capped pair. Ranking by syntactic support
alone therefore missed the relevant opportunity for displacement.

The primary checker leaves exponentials atomic. Across the 369 selected
outputs it proved 334 and left 35 unresolved. A separate exact SymPy
expansion proved the other 35 (16 C, 5 R, 7 F, 7 G). The independent
evaluator reproduced all 1,476 MSE values exactly. This is supplementary
evidence. The restricted endpoint stays fixed. The same identity can be
counted once per arm, and neither checker establishes binary64 equivalence.

[Per case](evidence/per_case.csv) · [Summary](evidence/summary.json) · [Paired inputs](evidence/displacement.json) · [Alternative forms](evidence/equivalent.json) · [SymPy](evidence/cross.json)

## Cost of retaining T

G exhausts the original schedule first. Only if T refused, F would have
reused a capped pair, and at least 128 of the 1,024 LM attempts remain
does G perform the retry. This gives an explicit retention guarantee for
completed runs. Process termination and external budget interruption remain
outside that guarantee. An extra LM call also incurs reconstruction and
evaluation work outside the LM attempt count.

| Extension | Starts | LM attempts | Reconstruction evaluations | CPU seconds including B |
|---|---:|---:|---:|---:|
| T | 1,024 | 82,435 | 419,328 | 50.92 |
| C | 1,024 | 78,036 | 440,895 | 50.16 |
| R | 1,024 | 78,500 | 429,975 | 50.26 |
| F | 1,024 | 78,408 | 434,889 | 50.12 |
| G | 1,090 | 85,562 | 453,453 | 51.48 |

G used at most 950 LM attempts per input, but **up to nine starts**.
The 66 additional starts spent 3,127 attempts and 34,125 reconstruction
evaluations. Every G prefix matched T and each extra trial matched F.
G and F selected the same results across the panel. Policy costs include
the same physical B call, so do not sum these rows. Work counts above
exclude B. Timings are descriptive, with some unrelated build/test activity
overlapping collection. No performance claim follows.

## Earlier 480 records

The [ARM64 publication](https://github.com/karlphillip/Genetik/tree/0ddf762b35f7bb2a98b9268ec64008650b806fe2/benchmarks/engineering/conditional_eighth_slot_20261229/arm64-jetson)
passed checksum verification and the offline audit. I reproduced the
comparison, diagnosis and witness files and checked all 5,848 saved scores.
The preceding ARM64 sanitizer timeout remains incomplete.

On both archived hosts, [offline G simulation](evidence/predecessor.json)
gave identical decisions. Reuse T and F trials only, without rerunning
those 480 inputs or assigning simulated CPU. On the prior 336 primary
inputs, T had 137 restricted proofs, C 154, F 155 and simulated G 152.
G could retry 60 times but skipped four cases with less than 128 attempts
left. Three of the four had F proofs. In those three cases F actually
spent 17, 117 and 19 attempts with 105, 117 and 81 available respectively
(IDs 131900332, 131900430 and 131900440). These are retrospective
work counts. Changing the cap can affect a fit, so they cannot establish
the outcome of a partial-budget retry. The two hosts share inputs and
provide a single observation per case.

## Checks and scope

- GCC 14.2, x86-64, Python 3.12.16 and SymPy 1.14.0. Strict Release
  compilation, native routing contracts, 15 harness tests, six witness
  tests and multi-translation-unit coefficient reconstruction and
  nonlinear pair contracts passed.
- A separate ASan/UBSan smoke passed on disposable ID 64000 with leak
  detection disabled. It exercised an actual extra trial. It does not
  resolve the earlier Jetson timeout.
- The rank scan took about 17.55 CPU seconds and 16.93 elapsed seconds.
  The [panel runner](evidence/meta.json) used 141.88 CPU and 141.09 elapsed
  seconds with 17,208 KiB maximum child RSS. Maximum attributed policy CPU
  was under 0.68 seconds. The separate counterexample search used 1.87 CPU
  seconds and its previous-binary reproduction 1.34 CPU seconds. These
  are separate measurements, excluding compilation, disposable tests and
  offline analysis. No whole-session CPU total is claimed.

**Recommendation.** Keep the conditional replacement policies experimental.
For a future test, complete T first and limit any optional retry to the
actual unused budget. Compare it prospectively against both full-reservation
G and F on fresh, unfiltered inputs. Retain the counterexample as a regression
case. Any strict eight-start design must solve a separate scheduling problem.
These fixtures do not measure evolutionary search, noisy recovery or
competitiveness against other frameworks. No production PR is proposed.
