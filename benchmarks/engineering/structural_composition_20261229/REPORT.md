# Which nonlinear structures deserve a fit?

**Decision.** Advance the tangent ranking to an independent replication. Keep
the prototype outside production. On 96 synthetic cases in six deliberately
covered families it returned 40 provable real identities, compared with 32
from initial-error ranking and 7 from random selection on the same shortlists.
The current public nonlinear-pair fitter declined all 96. This comparison
covers one narrow specialist. It does not evaluate ordinary evolutionary
search or rank Genetik against other frameworks.

All 40 proofs came from 48 cases with simple dyadic coefficients. Among
48 cases drawn with continuous coefficients, the same method gave 37
high-accuracy approximations and **zero proofs**. Each of those 37
expressions has a counterexample. Structural discovery and recovery of
arbitrary exact coefficients remain distinct problems.

[Fixed plan](PLAN.md) · [Per-case table](evidence/per_case.csv) ·
[Summary](evidence/summary.json) · [Reproduction](README.md) ·
[Diagnostics](evidence/diag.json)

## What changed

The [earlier cascade](https://github.com/karlphillip/Genetik/tree/72f0093f930646fbf8d9ead9246f2bc936b2eaa4/benchmarks/engineering/nonlinear_cascade_20261225)
and [solver qualification](https://github.com/karlphillip/Genetik/tree/b0d3d31188cd3b2474c21e732e9c2d4c3295fbca/benchmarks/engineering/nonlinear_solver_contract_20261225)
reported misses on three kinds of composition. The released fitter can add
two terms drawn from a fixed dictionary. It cannot directly put a product
plus a third variable inside an exponential, multiply two nonlinear calls,
or fit two independently scaled terms inside one sine.

This experiment adds a small grammar to the benchmark alone. It forms
variables, squares and pair products. Two distinct atoms can be combined
inside a sine, cosine or exponential, or they can be transformed separately
and multiplied. A second term and an intercept can accompany the result.
Neither the law nor its coefficients are supplied to the fitter.

The benchmark invokes the public `fitNonlinearPair()` first. All four
policies share the exact same initial decision. Only a residual refusal
triggers the three alternative arms. Each independently screens 52,992
combinations using the same rows, retains 32 single and 128 paired starts,
then fits two single and six paired starts. An initial slope magnitude
of 0.625 is used throughout. All three calculate both scores for fair
comparison of the ranking choices.

- **B** keeps the released fit or its refusal.
- **A** chooses the smallest residuals at the starting slopes, after solving
  for linear amplitudes and intercept.
- **T** also asks whether changing slopes could explain what is left. It
  projects the response onto each candidate's features and their slope
  derivatives. Those extra columns influence selection only.
- **R** draws uniformly without replacement within the same two shortlists.
  It benefits from the initial affine screen.

The added fits use public `fitConstants()` with Levenberg–Marquardt. Every
policy uses public `reconstructCoefficients()` when applicable. Training
alone determines admission and selection. No assessment rows are generated
until the fit records have been closed and hashed.

## Results

The [plan and executable source](https://github.com/karlphillip/Genetik/commit/c9f0ab11bcad75e490ecf3e6579c866cda9f2bcf)
were committed before running the 128-case panel on x86-64. The schedule
used 96 covered cases, 16 previously supported guardrails and 16 outside
the grammar. Each has 128 training rows, 256 interpolation rows, 256 rows
strictly outside the training box and 27 boundary probes.

| Covered panel (96) | B | A | T | R |
|---|---:|---:|---:|---:|
| Returned | 0 | 67 | 77 | 12 |
| Exact under the fixed rules | 0 | 32 | **40** | 7 |
| MSE ≤ 1e-24 on each split, finite probes | 0 | 67 | **77** | 11 |
| Counterexamples | 0 | 35 | 37 | 4 |
| Unresolved | 0 | 0 | 0 | 1 |
| Refused | 96 | 29 | 19 | 84 |
| Attributed process CPU, seconds | 23.93 | 35.67 | 37.60 | 37.94 |
| Extra fit loss attempts | 0 | 49,575 | 55,297 | 60,345 |

For each row below, the first number is the restricted identity count.
The second is the strict numerical count. Each family has 16 cases.

| Family | A | T | R |
|---|---:|---:|---:|
| Exponential of product plus variable | 5 / 8 | 5 / 7 | 0 / 1 |
| Sine times cosine | 4 / 9 | 8 / 16 | 2 / 2 |
| Sine of mixed argument | 8 / 16 | 8 / 16 | 2 / 4 |
| Cosine of a contrast | 6 / 14 | 7 / 15 | 3 / 4 |
| Sine times exponential plus cosine | 2 / 5 | 4 / 7 | 0 / 0 |
| Exponential with a squared input | 7 / 15 | 8 / 16 | 0 / 0 |

All arms retained all 16 previously supported numerical hits and nine
identities. The fallback never ran on these 16 cases, so preservation is by
construction. All 16 out-of-class cases were declined by every policy.
No selected expression was invalid on the evaluated samples. These small,
noiseless controls cannot establish general abstention behavior.

### Paired primary comparisons

| Exact identities, 96 pairs | Wins | Losses | Ties | Net | Two-sided exact p, Holm adjusted |
|---|---:|---:|---:|---:|---:|
| T vs B | 40 | 0 | 56 | +40 | 5.46e-12 |
| T vs A | 8 | 0 | 88 | +8 | 0.0078125 |
| T vs R | 34 | 1 | 61 | +33 | 4.19e-9 |

The exploratory screen met its stated criteria. The T–A gain is exactly at
the eight-case bar. On the secondary numerical endpoint T won 11 and lost
one against A. That loss was on the exponential of a mixed argument.
Half the net exact improvement over A came from sine times cosine.
Dataset-level tests condition on six chosen families. These p-values
should not be extrapolated to a population of unseen formula families.

## Where discovery improved

A shape proxy expands products, drops scalar coefficients and offsets, and
keeps the variables and nested call types. It can count compatible shapes
that cannot fit. It can also miss equivalent expressions. For instance, a
single exponential and two exponential factors have different shapes.

| Milestone in 96 cases | A | T | R |
|---|---:|---:|---:|
| Compatible shape somewhere on shortlist | 96 | 96 | 96 |
| Compatible start received a fit | 78 | 92 | 9 |
| Compatible shape in selected expression | 59 | 69 | 9 |
| Restricted identity in selected expression | 32 | 40 | 7 |

These are separate diagnostics. A zero outer coefficient or a regrouping
can change the shape. A returned expression need not descend from a
shape-matching start. All eight extra T identities over A came from paired
starts at one-based affine ranks **7, 8, 8, 8, 9, 11, 15 and 18**. The first
six paired starts consumed A's slots. Seven of the eight rose to first place
among the tangent-ranked paired starts. Every one of the 40 T identities
used coefficient reconstruction after fitting. None of their selected
pre-reconstruction expressions already passed the fixed proof rules.

For example, case `129700110` has the law

```text
0.75 * sin(0.625 * x1) * cos(0.375 * x2) - 0.875 * x0
```

The needed start ranked eighth by initial error and first by tangent score.
The fit reached a sine amplitude of 0.75000000000000666 and a small extra
offset. The reconstruction step selected the exact dyadic coefficients
after a strict improvement in training L2. A declined. R also found this
particular solution.

### Failures after selection

In four of T's 19 covered refusals no compatible start received a fit.
In the remaining 15 there was one compatible start per case and it spent
all 128 permitted loss attempts. Six were exponential-of-product-plus-variable
cases and nine were sine-times-exponential cases. The best compatible
relative residuals ranged from 4.42e-9 to 1.24e-4. The traces establish
budget exhaustion on these starts. They do not show that extra iterations
would be sufficient.

Both families have a separately weighted cosine plus a free intercept in
the fitted template. A post hoc diagnostic projected a unit intercept onto
the amplitude and slope columns of that cosine using only the training
inputs. The median RMS left over was 0.000317 on 15 missed starts and
0.000325 on 14 compatible starts from returned cases. Both groups show
near dependence. That observation alone does not distinguish success from
failure.

## Proof checks and a useful disagreement

The primary test interprets every printed binary64 literal as an exact
rational. It uses polynomial arithmetic over recursively canonicalized
functions and sine/cosine parity. It proves sufficient identities of real
functions in the supported grammar. It makes no claim of bitwise execution
equivalence. The independent interval checker contradicts none of the
proofs. With no valid proof or counterexample, the primary test records an
unresolved result.

The first supplementary SymPy check found one additional equivalence.
For `129700006/R` the solver multiplied `exp(0.375*x2)` by
`exp(0.375*x0*x1)`, which equals `exp(0.375*(x0*x1+x2))` over the reals.
The fixed canonicalizer treats those calls as separate atoms. SymPy with
exponential expansion disabled reproduced all 88 proof decisions among the
172 physically returned fits. With expansion enabled it proved 89. The
additional case makes R's covered count 8 and T's net advantage 32 instead
of 33. The prespecified table is unchanged. All 688 scalar score values
matched a separate Python evaluator exactly on this host. See the
[supplementary check](evidence/cross.json).

## Cost and scope

The 464 physical fitting invocations comprise 128 B calls and 112 calls
each for A, T and R. The runner, including split scoring and compression,
used 81.31 CPU seconds and 81.02 elapsed seconds. The largest individual
child peak RSS reported by Linux was 13,248 KiB. These totals exclude
builds, disposable checks, analysis and packaging. Do not sum policy costs,
which each include B. All per-policy times were below 0.63 CPU seconds on
this host. Full input hashes, compiler flags and timing are in the
[metadata](evidence/meta.json) and compressed logs.

On the covered panel T cost 5.4% more than A, 0.9% less than R and **57.1%
more than B**. Counting only the added computation, T cost 16.4% more than
A. Screening was repeated for each alternative. A production affine-only
implementation could skip the unused derivative computation. The arms had
the same caps and eight starts, with different actual fitting costs.
This is no evidence for a speedup over the released fitter.

The coefficient distribution and six favorable structural families were
deliberate. The tiny negative panel does not establish robustness to noisy
data, and the fitter sees three bounded inputs. This is a feasibility
result, not a result for general `symbolicRegression()`. No library source,
public API or defaults changed.

**Next test.** Independently reproduce the ranking effect on ARM64. For a
subsequent fresh panel, compare the present starts with an equally bounded
zero-intercept alternative for paired terms. Preserve the free-intercept
control and include genuinely offset targets. This would test the fitting
hypothesis without expanding the dictionary or silently granting more work.
