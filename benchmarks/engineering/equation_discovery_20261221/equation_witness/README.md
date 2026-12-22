# Interval witness review for the equation-discovery benchmark

This directory is an offline, one-sided mathematical counterexample checker. It is not a symbolic simplifier and never returns an equivalence verdict. A `disproved` record contains an in-domain binary64 point where the target and candidate are both defined and their outward-rounded real-value intervals are disjoint. A remaining expression is `unresolved` unless a separate sound proof settles it. Missing candidates are reported separately.

## Semantics and review

Every decimal token is first interpreted as Python's correctly rounded binary64 literal; the interval then encloses the exact real value of that binary64 number. This matches the stored C++ `double` round-trip strings. It does **not** model rounding after every intermediate C++ operation. The function language is ordinary real `+`, `-`, `*`, `/`, `sin`, `cos`, `exp`, `log`, and `sqrt`. Protected operators, nonstandard domain extensions, integer powers, and Genetik's execution behavior are outside the checker.

Each variable receives an independent finite open interval. The checker samples 16 deterministic interior binary64 points. It does not prove that a box is wholly in-domain: a witness is accepted only at a sampled point where both expressions evaluate successfully. A narrower candidate domain is therefore not positively assessed by this checker. Incomplete syntax, unsupported operations, intervals containing a divisor zero, and nonfinite/oversized enclosures produce no proof. Interval dependence can make the enclosure wide and leave an unequal expression unresolved.

Generic JSONL usage is `printf '%s\n' '{"id":"wrong-control","target":"sin(x0*x1)","expression":"x0*x1","box":[[-0.8,0.8],[-0.8,0.8]]}' | python3 -B witness.py`. Blank lines are ignored; malformed JSON exits with a line-specific error.

Arithmetic is outward-rounded to a fixed `2^-192` grid. `sqrt` uses integer square roots. The exponential and trigonometric routines reduce arguments then use Taylor remainder bounds and interval squaring/double-angle recurrences. Logarithms reduce positive endpoints to a mantissa in `[1,2)` and bound the `atanh` series tail. Endpoints are integer-scaled and output as decimal integers, so the disjointness check does not rely on printing rounded floating-point bounds. This is inspectable diagnostic code, not formally verified software.

I independently reviewed the recurrences and signs, and ran the included six unit tests. I also ran the optional 140-decimal-digit mpmath cross-check on all 505 retained archive witnesses: it verified both intervals and their separation at each witness (1,010 enclosure checks). The randomized optional reference test checked 7,000 primitive enclosures at 160 decimal digits. These independent high-precision checks support, but are not themselves a proof of, the interval implementation. They do not validate all possible inputs.

## Archived PR #140 replay

With the unchanged archived PR #140 result files in
`benchmarks/engineering/constructive_resource_qualification_20261221`, run:

```sh
python3 -B test_witness.py
python3 -B replay_pr140.py /path/to/Genetik/benchmarks/engineering/constructive_resource_qualification_20261221 > /tmp/pr140-witnesses.jsonl
cmp /tmp/pr140-witnesses.jsonl pr140-witnesses.jsonl
python3 -B crosscheck_pr140.py /path/to/Genetik/benchmarks/engineering/constructive_resource_qualification_20261221
python3 -B reference_sanity.py  # optional; requires mpmath
python3 -B summarize_pr140.py
```

The exact replay contains 510 final candidates: A and B have 170 each, C has 170. The checker independently reproduces **505 disproved, 5 unresolved**, with no positive verdict. The five unresolved-by-code rows are C/mixed/142000033 and C/logradical/142040007, 142040011, 142040012, and 142040021. Separate manual derivations establish those five as real-function identities under the binary64-literal convention:

* Mixed 142000033: binary64 `0.4` is exactly twice binary64 `0.2`. Thus `(x1-x0-x0)*(-0.2) + sin(x0*x1)` equals `0.4*x0 + sin(x0*x1) - 0.2*x1` over the real numbers.
* Log/radical 142040007: `log(1)=0`, so `-1 + sqrt(log(1)+1)=0`; the remaining products by one are identities.
* Log/radical 142040011 and 142040012: all extra factors are exactly one, and addition is commutative.
* Log/radical 142040021: with `z=1+x0>0` on the full declared box, `-log(1/z)=log(z)`; the radical terms are the same.

These are mathematical identities over real values. They do not prove bitwise identical binary64 evaluation because reassociation and extra operations can round differently. The `proved` count in the checker output remains zero; the manual proof disposition is explicitly separate.

[`results/pr140_witness_summary.tsv`](../results/pr140_witness_summary.tsv) provides the exact per-workload/per-arm classification, joint numerical counts at all four thresholds, and median train/held-out errors. It confirms the corrected 170 dataset groups: Feynman-shaped and nonlinear-product have 10 each; log/radical has 30; the other five families have 20 or 40 as specified in the report.

## Latest local 128 results

`analyze_local.py` binds the preserved run TSV by exact workload, arm, budget, and dataset seed. It takes the target equation and final expression from the same immutable row and uses these domain-valid boxes: `[-1.44,1.44]` for ordinary variables, `[-1.08,1.08]` for the rational denominator variable, and `[0.02,2.5]` for both log/radical variables. The target domains are valid on these boxes. It verifies the prior symbolic-result identity set and every retained stage-to-run binding. Outputs `results/witnesses.jsonl`, `results/witness_summary.tsv`, and `results/stage_structure_summary.tsv` retain the per-run witness, per-workload/per-arm summary, and exact target-tree-key counts by stage.

```sh
python3 -B test_witness.py
python3 -B analyze_local.py ..
```

On the frozen 128 runs, the checker finds 108 mathematically disproved final expressions and 20 runs with no candidate (all constructor-only D resource fallbacks). It finds no proof. After preserving the existing repository symbolic comparison, the same count is 108 disproved, 0 proved, 0 unresolved expressions, and 20 missing candidates. None of the 108 expressions has the target's exact expression-tree structure key. This is not a proof that every unresolved class of algebraic rearrangements was covered; the witness checker has no positive verdict and a zero structural-key match is not a universal equivalence test.

The summary reports training/interpolation/extrapolation MSE separately. Missing expressions have a separate count and are excluded from paired interpolation-MSE wins/losses/ties. The explicit extrapolation-invalid count covers only returned expressions. Missing D candidates have separate counts, with `inf` placeholders in the archived MSE columns. Joint training/interpolation thresholds are scoring tolerances, not equation recovery. A mathematically disproved expression can still have excellent approximate error. See the parent `REPORT.md` for the full workload/configuration table and mechanism traces.

## PR #140 log/radical fallback diagnosis

The two cases used the same six-node feature cap, pool 320, 96 retained products, beam width 4, 100,000,000 work-unit cap, 64 MiB (`67,108,864` byte) workspace cap, two-million pair cap, and 100,000 enumeration cap. Both use two variables and 128 training rows. Both use the same nine operator kinds. The latest driver has max depth 8 (PR #140 qualification's public problem used max depth 6); this is an additional configuration difference, though the immediate fallback is in joint-pair preflight.

In a GCC 14.2 x86-64 diagnostic replay, changing the row distribution while fixing the seed changed the estimated workspace. The diagnostic recreates the normal distribution for each input coordinate as in the original driver. The two default runs reproduce the archived initializer work counts of 5,367,207 and 5,349,723 units respectively. From the repository root, run

```bash
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik benchmarks/engineering/equation_discovery_20261221/constructor_input_diagnostic.cpp -o /tmp/genetik-input-check
g++ -std=c++20 -O2 -ffp-contract=off -fno-fast-math -pthread -Igenetik benchmarks/engineering/equation_discovery_20261221/test_diagnostic_rows.cpp -o /tmp/genetik-test-diagnostic-rows && /tmp/genetik-test-diagnostic-rows
for seed in 2026127101 2026127102; do
    /tmp/genetik-input-check "$seed" "$((seed ^ 0x719f4c27))"
done
/tmp/genetik-input-check 2026127101 "$((2026127101 ^ 0x719f4c27))" 0
```

| Diagnostic | data mode | evaluated feature rows | estimated workspace | work estimate | result |
|---|---:|---:|---:|---:|---|
| PR #140 retained 2-variable fixture | uniform `[0.1,1.8]`; original data/initializer seed | 4,922,486 | 64,939,840 | 94,926,453 | 2 candidates |
| Local dataset 2026127101 | clipped normal `[0.15,1.6]` | 4,955,310 | 67,177,504 | 99,999,975 | `resource_limit` |
| Same local seed/target/init, force uniform rows | uniform `[0.15,1.6]` | 4,919,052 | 67,109,744 | 99,999,971 | `resource_limit` |
| Local dataset 2026127102 | uniform `[0.15,1.6]` | 4,937,973 | 67,115,232 | 99,999,707 | `resource_limit` |

The first binding failure in the two local rows is the estimated simultaneous workspace: the uniform case exceeds the cap by 6,368 bytes and the clipped-normal case by 68,640 bytes. Pair cardinality is approximately 40–42 million; the code analytically counts it and bounds sampled proposals by work. The modeled beam pair count (pool 320 plus 96 retained products) is below the two-million pair ceiling. Enumeration count, valid feature count, and row count are within their configured caps. The sample-work estimator lands just below 100 million, so work allowance also limits pair sampling, but it does not itself fail these two cases. No pair sampling starts when the workspace preflight fails.

The PR #140 example's reported feature-workspace estimate is below 64 MiB, while process peak RSS is about 69.7 MB; the configured limit is a feature workspace limit, not a whole-process RSS limit. For local dataset 2026127101, forcing the same target, seed, and initializer to use uniform rather than clipped-normal inputs reduces the estimate by 67,760 bytes, but leaves it 880 bytes above the hard limit. The second local uniform dataset is 6,368 bytes over. This directly confirms input-dependent accounting; the additional differences from PR #140 (domain, seed, fixed versus randomized target coefficients, and problem depth 6 versus 8) are not individually isolated here. The PR #140 success and current fallback are therefore both explained at the immediate gate by the workspace estimate, but attributing their full estimate gap to one factor would be unsupported. This is input- and configuration-dependent conservative preflight accounting, not evidence that actual workspace exceeded the cap. The current output's generic `feature pairing exceeds configured work, memory or pair bound` message hides the specific workspace cause. Evidence supports a narrow follow-up to improve the workspace estimate/diagnostic; do not simply raise the configured limit. No constructor algorithm change is justified by this diagnosis alone.

## Limits

The interval witness set is deterministic and finite, so absence of a witness means unresolved. The manual five-row derivation is algebraic; it does not generalize to other expressions. Exact real-function equality and strict binary64 execution equality are different questions. Training/interpolation thresholds can be passed by wrong equations; the prior mixed-interaction negative control is a concrete example. Assessment distributions should include domain-valid extrapolation ranges and deliberate counterexamples, and structure claims should use explicit symbolic proof or be marked unresolved.
