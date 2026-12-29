# Deferring the second single-term fit moves the displacement problem

**Keep the second single-term fit.** The deferred schedule D recovered all
13 historical regressions and added six proofs over the adaptive retry J
on 192 unfiltered new datasets. It also discarded 12 exact equations on
a separate 32-case stress set. This violates the frozen preservation
criterion. Do not advance D as a safe substitute.

[Plan](PLAN.md) · [Per-case records](evidence/per_case.csv) · [Decision and paired IDs](evidence/recount.json) · [Reproduction](README.md) · [ARM64 task](JETSON_TASK.md)

The [fixed source](https://github.com/karlphillip/Genetik/commit/8c6b6c268209c7a39d07c7434b83a9805da4c60c)
and design were committed before selection and the measured run. This is
a synthetic engineering benchmark using the existing public fit functions.
It changes no production code. The comparison is specific to these model
classes, clean synthetic inputs and attempt limits.

## Why this slot

The [prior screen](https://github.com/karlphillip/Genetik/commit/b585ab11bd5b7ddaf69d5fae1f03c6737bf89760)
found no second single-term admission among 786 distinct routed inputs in
a retrospective audit. The [ARM64 replay](https://github.com/karlphillip/Genetik/commit/eede8c1ae20fbbdaf6c5196e8eaef73cfaac8a30)
reproduced the diagnostic. This made that slot a plausible place to spend
128 attempts without dropping the sixth paired fit. The new stress cases
show where that inference breaks down.

All policies first run B, the released nonlinear pair fitter and coefficient
reconstruction. All 237 inputs got a residual refusal, so every alternative
ran on every case. The extended dictionary screen chooses two single terms
and six pairs. Each ordinary start has a free intercept. A retry removes
only the intercept of the original seed and refits. All alternative
schedules have the same maximum of 1,024 LM loss attempts after B.

- T runs all eight ordinary fits.
- F can replace the sixth pair with the first stalled pair's retry.
- J protects all eight and can spend up to 128 **remaining** attempts on
  a ninth fit after refusal.
- D runs single one and all six pairs. If none qualifies, and an eligible
  pair spent all 128 attempts, it retries the first such pair in place of
  single two. Otherwise it runs single two. It preserves T's tie priority.
- W uses the same decision as D with a uniformly chosen eligible pair.

## Unfiltered new panel

| Policy | Restricted proofs | Strict hits | Returns | Alternative LM attempts | CPU including B, s |
|---|---:|---:|---:|---:|---:|
| B | 0 | 0 | 0 | — | 54.18 |
| T | 57 | 81 | 81 | 133,340 | 86.79 |
| F | 98 | 135 | 135 | 129,288 | 86.30 |
| J | 92 | 128 | 128 | 137,957 | 87.56 |
| D | 98 | 135 | 135 | 132,456 | 87.86 |
| W | 73 | 101 | 101 | 133,227 | 87.35 |

D's 100 substitutions yielded 54 additional admissions over T, including
41 additional restricted proofs. No ordinary T or J return changed when
D was used. F and D selected identical expressions or both refused on
all 192 inputs. There was no second single-term admission in this panel.
The CPU ratio D/T was 1.012. Each row includes the same shared baseline
cost, so the CPU column is not additive.

| Proof comparison | Wins | Losses | Ties | Exact two-sided p | Holm p |
|---|---:|---:|---:|---:|---:|
| D vs J | 6 | 0 | 186 | 0.03125 | 0.03125 |
| D vs W | 29 | 4 | 159 | 1.093e-5 | 2.186e-5 |

The six proof gains over J all occurred on sine-cosine products. J had
12–85 attempts left on those six inputs. The corresponding successful full
retries used 97–127. There was one additional strict numerical gain outside
these six proofs. D and W picked different sources in 68 cases. The
first-stalled policy had an advantage over random on this panel, with
four W-only proof cases.

| Family | n | T | F | J | D | W |
|---|---:|---:|---:|---:|---:|---:|
| Nonlinear product | 48 | 12 | 27 | 27 | 27 | 18 |
| Sine-cosine product | 48 | 9 | 33 | 27 | 33 | 18 |
| Cosine contrast | 16 | 10 | 12 | 12 | 12 | 11 |
| Biased product | 16 | 5 | 5 | 5 | 5 | 5 |
| Sine offset | 16 | 4 | 4 | 4 | 4 | 4 |
| Triple sine | 16 | 0 | 0 | 0 | 0 | 0 |
| Mixed argument | 16 | 12 | 12 | 12 | 12 | 12 |
| Single term | 16 | 5 | 5 | 5 | 5 | 5 |

These are restricted proof counts. Triple sine is outside the proposed
dictionary. The panel was weighted toward two product families. The
family-specific counts and individual mechanisms are descriptive.

## Two different displacement failures

| Separate input set | T | F | J | D | W |
|---|---:|---:|---:|---:|---:|
| Historical regressions, 13 | 1 | 12 | 1 | 13 | 3 |
| Second-single stress, 32 | 15 | 15 | 15 | 3 | 3 |

Proof and strict counts coincide in these two groups. These groups are
excluded from the primary tests. The 13 B/T/F/J historical records had
zero drift in input hashes, choices, work and expressions. On 133900028
the sixth pair was the only successful fit. D preserved it, using 710
attempts like T and J. F refused after 697. D also kept the twelve
previously observed F-only proofs versus J.

For the other failure direction, a training-only rank screen examined 965
laws in ID order, retaining the first 32 where the second solo had the
generating shape and the first did not. The shape rule used the known law
to construct this diagnostic population. It did not affect any solver
choice. No LM outcomes or assessment scores were used for this selection.
This enriched set directly tests a risk. It cannot estimate its prevalence.

In 15 cases the second solo was the **only** admitted T start. D and W
both swapped out the second solo on 27 cases, losing 12 of these 15. Both
policies returned only three models. Choosing a different pair for retry
did not fix this loss.

For example, ID **136900285** has the generating expression
`0.75*cos(0.5*x0)*exp(1.125*x1) - 0.375`. T's second solo recovered
that expression in 15 attempts. T spent 472 in total. D substituted a
30-attempt failed retry and refused after 487, leaving 537 attempts idle.
On this input the failure arose from routing despite ample unused work.

## Exploratory work accounting

[Offline cost replay](evidence/slack.json) uses the recorded trials only.
The seven common starts match exactly. For each ordering, append the other
eighth start only if the first schedule refused and the schedules differed.
The additional work is its observed cost when allowed all 128 attempts.
The result is a counterfactual work estimate. No new fits ran, no limits
were changed, and no truncated outcome is inferred.

- D first would leave enough attempts to cover the observed successful
  second solo on 9 of 12 lost cases. The three exceptions are 136900372
  (55 left, 94 used), 136900573 (41 left, 102 used) and 136900944 (4 left,
  42 used). A retry with the remaining budget might stop differently.
- T first, then a fully funded retry on eligible refusals, projects 139,391
  alternative attempts across the 192 cases. That is 1,434 more than J
  (1.04%). Eighteen individual cases would exceed 1,024, with a maximum
  of 1,152. The same replay retains 98 fresh proofs, 13 historical proofs
  and 15 stress proofs. It makes no wall-time or throughput prediction.

The next useful comparison is a live **T-first retry with an explicit
caller-selected ninth-start allowance**, against J and an equal-budget
control. Measure marginal gains and cost on disjoint data including both
failure directions. Keep the 1,024-attempt option and test it separately.
The 1.04% average does not guarantee a per-case limit. Neither the new
policy nor any larger budget is proposed as a production default.

## Evidence and limits

The [runner](evidence/meta.json) completed all 237 cases once, 1,422 solver
calls with no missing IDs, using 283.097 process CPU seconds and 282.204
elapsed seconds through native assessment. The largest child used 25,284
KiB RSS. Maximum inclusive policy CPU was 0.988 seconds. The separate
[rank pass](evidence/rank.log) used 20.931 CPU seconds and 20.201 elapsed
seconds. Offline analysis, decision and algebra passes are recorded
separately in [analysis.log](evidence/analysis.log). An external timing
executable was absent after scoring. Bash timing was used for the offline
commands. No scheduled case was repeated.

The compiler was GCC 14.2, strict optimized FP on Linux x86-64. The
[focused Release and ASan/UBSan checks](evidence/checks.log), 384 limit
probes, 20 harness tests, six witness tests, control audit and offline
replay passed. Sanitizer smoke used a disposable case with leak detection
disabled. Separate Release and sanitizer checks overlapped some of the
panel in low-priority processes. Treat small timing differences cautiously.
Build, rehearsal, checks and offline analysis are outside the measured
runner. The initial isolated Release build was not separately metered.

Strict means MSE at most 1e-24 on training, interpolation and outside
splits with finite boundary probes. The restricted checker interprets
parsed literals as exact rationals and uses polynomial expansion and
sine/cosine parity. It establishes real identities within those rules
without asserting identical binary64 evaluation. Across all three groups
the [independent arithmetic replay](evidence/cross.json) agreed on 499
proofs among 661 returned models and all 2,644 scores. The other 162
outputs had interval counterexamples. These counts include multiple
policies on shared inputs. They do not measure independent discoveries
or performance against other frameworks.
