# How often does a precise nonlinear fit recover the actual equation?

This offline review covers two previously published panels of 162 and 144 calls. It uses only the 113 and 93 accepted expressions. The other 100 calls declined. No new fits, evolutionary searches or fresh datasets were run. The data are from the qualified predecessor to PR #144. Its 306 decision and expression replays matched on Jetson. This review is based on main at 64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8.

## What is left to recover?

| Measurement | 162-call panel | 144-call panel | Total |
|---|---:|---:|---:|
| Accepted | 113 | 93 | 206 |
| Matching nonlinear structure after allowing an extra outer offset | 113 | 93 | 206 |
| Extra nonzero outer offset | 53 | 33 | 86 |
| All other coefficients within eight binary64 steps | 5 | 4 | 9 |
| Exact canonical equality after ignoring the extra offset | 0 | 0 | 0 |
| Real-function counterexample for the returned fit | 113 | 93 | 206 |
| At least one distinct neighboring law producing identical training output bits | 15 | 13 | 28 |

**Coefficient precision limits these accepted fits.** Reordering terms, aligning arguments and removing a tiny extra intercept alone cannot recover any of the 206 targets. The median of the largest aligned coefficient error per case is 1.66e-13. The median of the largest representable-step distance is 1,697. Only one case has all aligned coefficients within one step. The extra offsets, excluded from those distance metrics, have magnitudes from 3.19e-17 to 8.92e-12.

This is conditional on acceptance. It does not explain the 100 refusals, establish a general structure-discovery rate, or estimate performance on noisy or unrepresented families. The target generator draws most coefficients as binary64 values from a uniform distribution between 0.3 and 0.9. Small-denominator rounding has little reason to recover those exact literals.

## An ambiguity in the benchmark itself

For each accepted case the audit changes one random target coefficient at a time to the adjacent double above or below. It checks a, b and c for log/radical, and a through d otherwise. The two fixed log/radical shifts are excluded. The diagnostic uses the true coefficients and generator evaluation order. It is an oracle check of identifiability and must never be scored as an inference method.

Out of 1,596 adjacent alternatives, **39 across 28 datasets reproduce every one of the 128 training responses bit for bit**. The C++ generator and the Genetik evaluator independently checked those matches. All 39 alternatives have disjoint interval enclosures from the original law at a witness point. In particular, 20 of the 29 accepted cosine-product cases had at least one such alternative.

Example from 71850006, with the same two nonlinear terms in both laws

~~~text
0.38150089261152459*log(x0+1.1) + 0.86548372974472132*sqrt(x1+1.2) + 0.32946319360690118
0.38150089261152459*log(x0+1.1) + 0.86548372974472132*sqrt(x1+1.2) + 0.32946319360690124
~~~

Both produce the same recorded training values on this host. Their additive constants differ by one binary64 step. A method given those rows alone cannot guarantee which of these two equations generated them without an additional assumption. This comparison permits any adjacent binary64 coefficient in the same model family. It does not assert membership in the original pseudorandom generator's image. The other 178 cases have no collision in this small neighborhood. Uniqueness remains unknown.

The reverse issue also occurs. Regrouping only the argument from (b*x_i)*x_j to b*(x_i*x_j), keeping the exact target coefficients, changes one or more binary64 outputs in **49 of 77** applicable product cases, across 125 training rows. Both groupings define the same real function. Floating-point replay and equality over the reals should be separate columns in future reports.

## Method and limits

* The script checks pinned input digests, the exact schedule, published choices, regenerated law text, and SHA-256 of each accepted case's 128 training rows. An unmodified copy of the archived generator is extracted before the boundary scorer. The native audit verifies that each target text parses and reproduces all 128 output bit patterns with Genetik. All archived fits have at least one differing training prediction.
* The restricted canonicalizer interprets literals as exact rational values of parsed doubles. It distributes products, orders factors and sums, normalizes sine oddness and cosine evenness and descends through nested arguments. It keeps all function calls and multiplicities, even if a coefficient is zero. It never divides, approximates a transcendental value or cancels an undefined term. Equal keys are sufficient for mathematical equality on the common real domain. Unequal keys alone are inconclusive. The separate pinned interval checker supplies the counterexamples.
* Shape matching erases scalar values after normalization, including signs, and retains operators, nesting, variable indices and product groupings. It allows dropping a top-level constant only when the target has none. Signs and coefficients are still compared in the subsequent distance calculation. No maximum aligned absolute error exceeded 1.58e-10. Structural alignment uses the target and is strictly diagnostic.
* The optional proposal generator is for a future, training-only experiment. It can change a model and requires public re-evaluation. Its outputs have only been tested on small software fixtures. It was never used to select these archived fits.
* Local environment was x86-64 Linux, GCC 14.2.0 and Python 3.12.16 with the pinned Genetik headers. The archived training bytes all matched. Neighbor matches and regrouping counts may depend on the platform and math library. Reconcile cross-host differences before drawing conclusions.

[Case records](results/cases.jsonl) · [Family counts](results/summary.json) · [Alternative laws and interval witnesses](results/alternatives.jsonl) · [Proposed Jetson experiment](JETSON_TASK.md)

## Reproduction

Use an isolated checkout of this branch. Set CONTRACT to a separate checkout of investigation/nonlinear-solver-contract-results-20261225 at b0d3d31188cd3b2474c21e732e9c2d4c3295fbca. Set CASCADE to a checkout of investigation/nonlinear-cascade-results-20261225 at 72f0093f930646fbf8d9ead9246f2bc936b2eaa4. Set OUT to a new absolute scratch directory. From the repository root in Bash run

~~~bash
set -euo pipefail
test "$(git -C "$CONTRACT" rev-parse HEAD)" = b0d3d31188cd3b2474c21e732e9c2d4c3295fbca
test "$(git -C "$CASCADE" rev-parse HEAD)" = 72f0093f930646fbf8d9ead9246f2bc936b2eaa4
d=$PWD/benchmarks/engineering/nonlinear_identity_audit_20261228
r=$CONTRACT/benchmarks/engineering/nonlinear_solver_contract_20261225
c=$CASCADE/benchmarks/engineering/nonlinear_cascade_20261225/results/jetson-20261225/fresh
mkdir "$OUT"
(cd "$d" && sha256sum --strict -c SHA256SUMS && python3 -B test_audit.py)
python3 -B "$d/prepare.py" "$r" "$OUT"
g++ -std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math \
    -Igenetik -I"$OUT" "$d/inspect_rows.cpp" -o "$OUT/inspect_rows"
python3 -B "$d/audit.py" "$r" "$c" "$OUT/inspect_rows" "$OUT/results"
diff -ru "$d/results" "$OUT/results"
~~~

The last command intentionally reports any platform-dependent differences. Preserve both sets of records.
