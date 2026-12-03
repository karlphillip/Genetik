# Supplied rational seed: coefficient-refinement diagnosis

Base SHA: `043033ef990ddf8cc73b0769e45c5097e3c82fd6`.
The immutable settings and point-generation rules are in
[`FROZEN_PROTOCOL.md`](FROZEN_PROTOCOL.md). Six fits and two public-search
calls ran on only the stated synthetic fixtures. No #95 target data were read.

The held-out metric is held-out RMSE divided by
`max(1, training-target RMS)`; the recovery threshold is `1e-6`. The Python
assessor parsed each returned equation, verified the complete exported
operator/tree shape and literal order against the frozen topology (including
integer exponent `2`), bound those literals to the returned coefficient
vector, and matched the C++ training and held-out MSEs in all six fits. It
requires exactly one row for each of the six task/mode combinations. For the
original divisor `d+e*x`, it verifies endpoint values `d-e` and `d+e` have the
same strict sign. The minimum absolute divisor value on closed `[-1,1]` is
the smaller absolute endpoint value shown below; a zero endpoint or an
interior root fails assessment.

| Target | Mode | Native LM stop / public fit stop | Returned `(a,b,c,d,e)` | Train MSE | Held-out normalized RMSE | Minimum absolute original divisor | Work: loss calls / rows / Jacobians / math ops; rank derivative evals | Recovered? |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| Rational | Ordinary, all literals adjustable | singular system / minimum step | `(0.7,-0.1,0.1,1,0.1)` unchanged | 0.08774144363 | 0.2849325478 | 0.9 | 1 / 31 / 1 / 1,860; 0 |  No |
| Rational | Ordinary, denominator constant fixed at 1 | gradient tolerance / minimum step | `(0.800000000010285,-0.299999999626527,0.199999999768651,1,0.250000000366353)` | 5.11055e-22 | 2.07628e-11 | 0.75 | 13 / 403 / 7 / 13,609; 0 |  **Yes** |
| Rational | Fallback, all literals initially eligible | singular system / minimum step | `(0.7,-0.1,0.1,1,0.1)` unchanged | 0.08774144363 | 0.2849325478 | 0.9 | 1 / 31 / 1 / 1,860; 0 (not run) |  No |
| Rational + sine | Ordinary, all literals adjustable | singular system / minimum step | `(0.7,-0.1,0.1,1,0.1)` unchanged | 0.04470734513 | 0.2014800764 | 0.9 | 1 / 31 / 1 / 1,860; 0 |  No |
| Rational + sine | Ordinary, denominator constant fixed at 1 | gradient tolerance / minimum step | `(0.809241199616317,0.308407775616751,0.132779722864472,1,0.597541606629172)` | 0.000285588789 | 0.01569883530 | 0.40245839 | 36 / 1,116 / 15 / 33,201; 0 |  No |
| Rational + sine | Fallback, all literals initially eligible | singular system / minimum step | `(0.7,-0.1,0.1,1,0.1)` unchanged | 0.04470734513 | 0.2014800764 | 0.9 | 1 / 31 / 1 / 1,860; 0 (not run) |  No |

Fallback did **not** run in either task. It reports `insufficient_budget`, with
zero selector derivative evaluations, zero selected directions, and zero
fallback optimizer work. Its minimum admission check is
`5 adjustable literals * 31 rows + 2 = 157` work units, but the frozen
#95-compatible per-fit allowance is 64. The ordinary phase stops immediately
on `singular_system`; the five-literal rational representation has a common
scale direction because numerator and denominator can be multiplied by the
same factor. Fixing the denominator's constant literal at 1 removes that
direction, and ordinary LM recovers the rational target within threshold.

The structural control is intentionally outside the rational topology. With
the denominator constant fixed, coefficient fitting lowers its held-out error
to about `1.57e-2`, but cannot fit the added sine term. This is not a failure
of denominator fitting.

## Public symbolic-search reserved-slot check

Both calls offered exactly the supplied R tree in the reserved slot. It was
raw initial slot 0 in both runs. Preparation left that expression and its
training MSE unchanged (`0.08774144362858` before and after); it appeared at prepared slot 21
in the ordinary run and slot 23 in the fallback run. Thus neither final
winner should be mistaken for a refined seed.

| Arm / seed | Search winner (canonical) | Winner training MSE | Winner held-out MSE | Candidate evaluations | Training-loss attempts | Rank-fallback attempts | Stop |
|---|---|---:|---:|---:|---:|---:|---|
| Ordinary / 202612031 | `((powi(x0,2) * sin(-5.4753735202443545)) - sin((x0 - 0.91801063183467824)))` | 0.0009701089034 | 0.0007754252340 | 39 | 512 | 0 | Evaluation budget |
| Fallback / 202612032 | `(((0.7 + (-0.1*x0)) + (0.1*0.92040251657594119)) / (1 + 0.1*x0))` | 0.07560426454 | 0.06835853404 | 96 | 512 | 0 | Evaluation budget |

The two search seeds differ, so these winners are illustrative, not a paired
search comparison. Both offered seeds were unchanged. In these calls the
fallback configuration had no recorded fallback attempts.

## Recommendation

Target **fitting** next. The realizable rational case is recovered by the
existing ordinary LM API once the explicit denominator constant is held at
one; the all-adjustable form has a scale-identifiability defect, while the
configured fallback cannot reach rank selection under its 64-unit cap. The
rational-plus-sine residual belongs to structural variation and remains after
the rational fit has reached a stable lower error. Keep defaults unchanged.

Reproduce the API run by compiling `diagnostic.cpp` with the recipe in
[`BUILD-RECIPE.md`](BUILD-RECIPE.md); run `python3 assess.py` for the independent
six-fit numerical check. Run `python3 test_assess.py` for direct semantic
regressions: a changed exponent, a divisor root at `x=1/30` between adjacent
training points, and missing or duplicated fit rows are all rejected. These
tests call assessor validation directly, independently of checksums.
`results.jsonl` is the raw output.
