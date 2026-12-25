# Opt-in two-term nonlinear fitting prototype

This is a benchmark-local C++20 interface on Genetik main `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. It returns an expression only if the training and domain checks pass. It never starts evolutionary search. The implementation and tests are confined to this directory.

## Replay decision

I recommend a fresh qualification of this interface before considering a public API. The new [Jetson qualification plan](JETSON_TASK.md) has not been run.

I checked the [Jetson investigation](https://github.com/karlphillip/Genetik/tree/72f0093f930646fbf8d9ead9246f2bc936b2eaa4/benchmarks/engineering/nonlinear_cascade_20261225) against the frozen run outputs. All 162 generated training byte strings matched. The output hashes, exported choices, probes, strict and loose classifications and 648 interval counterexamples replayed. A single training MSE differed by one binary64 step on this x86-64 build, ID 71850072 arm X. No threshold decision changed. The checker here reuses the archived scoring and interval arithmetic. [Audit](audit.json)

In the original 108 primary datasets S recorded 96 strict hits versus 49 for the population-based H wrapper and 43 for X. Its 30.548 Jetson process CPU seconds were 12.3% of H's 248.583. I reproduced 49 paired wins and 2 losses against H and 53 wins and no losses against X. Exact two-sided paired sign tests adjusted by Holm gave 1.18e-12 and 4.44e-16 respectively. The fallback added just three strict hits over 162 datasets at 3.21 times S's CPU, and introduced an invalid output. It is omitted from this API.

## New prototype results

The following is a retrospective engineering check on the same inputs, with the original S outputs serving as a reference. A strict hit requires MSE at most 1e-24 on training, interpolation and outside-box data and finite axis and joint-corner probes. The loose threshold is 1e-12. Neither threshold is used to consult held-out observations inside the solver.

| Family | Reference S strict | API accepted | API strict |
|---|---:|---:|---:|
| Log and radical | 15 | 15 | 15 |
| Exponential product | 18 | 18 | 18 |
| Sine product | 11 | 12 | 11 |
| Cosine product | 18 | 18 | 18 |
| Exponential sum | 18 | 18 | 18 |
| Nested composition | 16 | 16 | 16 |
| Cosine difference | 16 | 16 | 16 |
| Three-variable exponential argument | 0 | 0 | 0 |
| Trigonometric product with linear term | 0 | 0 | 0 |
| **All 162** | **112** | **113** | **112** |

* All 113 accepted expressions matched the archived S literals exactly. Every accepted result passed the loose endpoint. All 49 declines were for excessive relative training residual. One previously loose hit was declined. This is a conservative near-exact training fit policy for clean data.
* The only accepted strict miss, sine-product ID 71850042, had training MSE 6.95e-28 and outside-box MSE 2.89e-22. No selected output failed the sampled domain checks. All 113 were counterexample-disproved as real-function identities. The API makes no identity guarantee.
* A total of 828 shortlisted projections were checked with pivoted Householder QR. None were rejected. The archive cannot establish rejection behavior for difficult shortlist cases. Peak observed counters were 768 features per stage, 593,616 pair visits, 12 fitting starts and 1,251 LM loss attempts per call. Counters do not include all other arithmetic, full model evaluations or allocator overhead.
* The 162 prototype processes used 25.058 CPU seconds on this x86-64 host with GCC 14.2, excluding fixture generation, assessment and compilation. Do not compare this timing directly to the Jetson. There is no measured peak allocator or RSS bound yet.

[Per-case results](results/scores.tsv) · [Decisions and work](results/choices.jsonl) · [Aggregate results](results/summary.json) · [New witnesses](results/proofs.jsonl)

## Contract

Compile [NonlinearPair.cpp](NonlinearPair.cpp) alongside [example.cpp](example.cpp). See [NonlinearPair.hpp](NonlinearPair.hpp) for the return types.

```cpp
auto problem = RegressionProblem::create(rows, {31, 8, 2});
auto result = nonlinear_probe::fitPair(problem);
if (result.accepted()) {
    std::cout << result.expression->toString() << '\n';
} else {
    std::cerr << name(result.status) << '\n';
}
```

This prototype requires a native unweighted MSE RegressionProblem with exactly 128 rows, 2 or 3 variables, absolute predictor values at most 2 and target magnitude at most 1e8. The problem must permit the fixed 31-node, depth-8, magnitude-2 policy and at least 30 arithmetic operations. Genetik's default depth of 6 fails this precondition. All-zero response and numerically deficient affine input designs are declined. Those constraints are prototype choices and are not Genetik-wide requirements.

Stage 1 ranks shifted and scaled single-variable terms and can add product arguments. Stage 2 fits expanded feature pairs without an intercept. Stage 3 adds the intercept. Stages stop once the best training MSE is at most 1e-28. Later candidates replace earlier ones on strictly lower training MSE. The expanded candidate grammar covers trigonometric and exponential calls over single inputs, sums, differences and products, with one optional inner unary function. Coverage is intentionally narrow. No arbitrary caller grammar, custom objectives or cross-component models are offered.

The two expanded stages still use normal-equation projection for screening. Up to 16 shortlisted starts per stage undergo an uncentered pivoted QR check. A pivot ratio below 1e-10, coefficient bound breach or absolute coefficient disagreement above 1e-7 rejects that start. This is a numerical guard on the small linear subproblem, not a rank guarantee for the nonlinear fit or every screened pair. The small dictionary uses QR for its single-term and pair fits.

The pair and loss budgets reserve the full structural worst case before entering the solver. The pair ceiling is 106,358 for two dimensions and 599,352 for three. There are at most 12 starts of 128 loss attempts. The problem does not supply a workspace allocator. A hard byte ceiling, cancellation, general row counts, broad scaling and a production header-only implementation remain out of scope.

The final expression is checked by the ordinary public evaluator and on finite training-derived probes, including every corner of the observed box. These probes cannot certify the entire continuous domain or extrapolation. Default admission requires the training L2 residual divided by the L2 norm of the target to be at most 1e-12. This ratio uses iterative hypot rather than squared MSE for acceptance. A zero tolerance requires equality on every training observation. A decline returns no expression. No internal retry, hidden fallback or access to assessment rows occurs.

## Validation

Release contracts, example, multi-translation-unit compilation, concurrent repetition, invalid options and input tests, rank and budget refusal, small-scale underflow and zero-threshold checks passed. The two-case disposable comparison exercised one accepted and one declined API call. ASan and UBSan passed after disabling leak detection. The first sanitizer run ended with LeakSanitizer reporting an unsupported process-tracing environment. Leak detection and TSan remain unqualified here. No production PR, installed API or fresh-panel outcome is claimed.
