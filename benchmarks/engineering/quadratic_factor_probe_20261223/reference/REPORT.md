# Quadratic confirmation review and a bounded factoring probe

**Decision.** The published Q comparison clears the frozen screen for an opt-in quadratic specialist. Validate a standalone, training-only proposal component next. Keep its decision to replace an incumbent separate from its ability to fit a polynomial. Leave default search and early termination unchanged.

## Independent recount

I checked [the Jetson evidence](https://github.com/karlphillip/Genetik/tree/b6f4b527c9ad38681257d9de6e1feb3ef0bfb749/benchmarks/engineering/quadratic_confirmation_20261223) against the pinned schedule and raw TSV hashes, checked both copies of the schedule fields, and recomputed outcomes, resource guardrails and paired tests. The exact counts below use the original polynomial parser. I used the stored independent replay scores for normalized errors and did not rerun evolution.

| Arm | Joint MSE ≤ 1e-4 /280 | Joint MSE ≤ 1e-12 /280 | Exact real polynomial /120 quadratic cases |
|---|---:|---:|---:|
| B | 112 | 32 | 1 |
| P | 213 | 86 | 1 |
| Q | 171 | 118 | 70 |
| R | 114 | 39 | 14 |

- Q gains 69 identities over B and 56 over R with zero losses. The two Holm-adjusted p-values are 6.78e-21 and 2.78e-17. Both pass 0.05. The source report's statement that both are below 7e-21 is incorrect. Q leads at 1e-6 and 1e-12. P leads at 1e-4.
- Q's 118 strict numerical hits include 115 quadratic cases and three log/radical cases. All five quadratic misses have 33-node direct expansions. The other 115 refitted polynomials recover the right monomials. The archived refits include 71 exact identities and 44 with coefficient differences. These are counts before incumbent selection.
- Seed 1129033272 on poly2 explains the gap between 71 exact refits and 70 credited final identities. All arms returned the same zero-training-loss model containing sqrt(1.0). It simplifies over the reals to 0.2420825887103123 times x1 squared. Replacing only this known constant expression adds one identity to every arm. This supplemental check leaves paired gains unchanged and does not revise the frozen scores.
- The 1,120 rows total 9,823.235901 process CPU seconds. The field named combined_initializer_work contains released-provider work for Q/R. Adding the two separately exported proposal and refit counters gives maxima of 94,726,581 for Q and 94,712,924 for R, both under 100M. For P the provider already includes proposal work. These are recorded units. Memory is an estimate, and the recount cannot establish allocator peaks.

## Can the five missing equations fit?

One shared variable saves two nodes. For example, a*x*y + b*x*z can be written as x*(a*y + b*z). The two coefficients remain independent. Binary64 rounding may change, so the actual new tree is refitted and rescored. This transformation happens during candidate construction and never rewrites an existing user's expression.

The diagnostic reuses the pinned ranked training features. It tries one pair only if the full expansion exceeds the node limit by at most two nodes. It considers at most eight active linear or quadratic monomials and eight variables. It takes the first legal pair in ranked order, joins shallow subtrees first, checks the grammar and limits, and uses the original builder when no pair works. The first and second solves receive training data only. Workload names and seeds select the generator. The helper receives no target formula, test data or family information.

| Standalone refit, local x86-64 | Correct monomials /120 | All three MSEs ≤ 1e-12 /120 | Exact identities /120 |
|---|---:|---:|---:|
| Original support policy | 115 | 115 | 71 |
| One shared factor available | 120 | 120 | 72 |

Only five of 280 paired results changed. Every changed output has 31 nodes and depth 6. One additional identity is exact, four differ in coefficients. All 275 other local pairs have identical expressions and scores. The other 160 inputs produced no three-way strict hits in either standalone arm. The [changed rows](changed.tsv) include both results for each affected dataset.

This was a retrospective offline comparison on already inspected data, using GCC 14.2 on x86-64. The frozen Jetson comparison remains intact. These counts describe refitted proposals before incumbent selection. No additional evolutionary search ran. Individual coefficients can differ by platform. The diagnostic does not charge new factoring work to a production meter, measure its peak allocation, or establish that a public search would return the same result.

## Potential speed and scale

The separate Q stage used 12.956 process CPU seconds in total after the 280 public searches. The prior public searches for the 115 inputs with a training-normalized refit error ≤ 1e-12 cost 1,004.449 of Q's 2,461.685 seconds (40.8%). That identifies possible avoidable work if a solver ever runs first. It is not a measured saving. The current policy uses the incumbent.

The raw threshold is scale sensitive. Multiplying both fixed outputs and targets by 2^-20 would cause 248 replacements, of which 36 would have higher wider-domain error than the incumbent. Without rescaling, 113 replacements had zero such losses. On this suite MSE divided by training target variance separates 115 standalone fits at or below 2.65e-30 from the next at 1.15e-6. All target variances are positive. That separation may disappear with noise, near-constant responses, unseen interactions or different sampling. Normalization alone cannot certify equation identity.

## Reproduction

From an isolated checkout of this branch, use the following commands. The generated source is a disposable copy of the archived builder and solver with a benchmark-only hook. The script refuses mismatched source hashes. No root privileges or new services are needed.

```sh
set -eu
git fetch origin investigation/quadratic-confirmation-20261223
src=benchmarks/engineering/quadratic_confirmation_20261223
task=benchmarks/engineering/quadratic_factor_probe_20261223
tmp=$(mktemp -d)
git archive b6f4b527c9ad38681257d9de6e1feb3ef0bfb749 "$src" > "$tmp/evidence.tar"
tar -xf "$tmp/evidence.tar" -C "$tmp"
python3 -B "$task/prepare.py" "$tmp/$src" "$tmp/assembled.cpp"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik -I"$tmp/$src" -I"$task" "$tmp/assembled.cpp" -o "$tmp/probe"
python3 -B "$task/audit.py" "$tmp/$src" "$tmp/probe" "$tmp/changed.tsv"
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$task/factor_test.cpp" -o "$tmp/test"
"$tmp/test"
```

Local validation included a byte-identical repeat of changed.tsv, focused Release and ASan/UBSan tests covering size, depth, missing factors, bias and integer-grid evaluation. LeakSanitizer could not run under the host tracer. The successful sanitizer run disabled leak detection. See [the Jetson assignment](JETSON_TASK.md) for the next qualification.
