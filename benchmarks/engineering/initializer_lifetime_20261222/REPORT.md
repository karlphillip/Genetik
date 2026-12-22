# Constructive initializer lifetime experiment

## Scope and method

The candidate was based on `origin/main` at merge `218c48774427cdb5562a8d86e65465fe621b7545` (the PR #141 merge). It changes only the boundary between successful feature evaluation and feature pairing. The caller-owned enumeration vector is moved element-by-element into `Feature` objects by `evaluateFeatures`; after the call, its slots are moved-from, while the feature-owned expression nodes and all prediction vectors remain live. Releasing the vector backing store therefore removes only the obsolete `Expression` slot array. The implementation subtracts its exact `capacity() * sizeof(Expression)` from the previous peak and continues charging all other retained objects. The final estimate is the maximum of the enumeration, feature-pool, and pair/beam stage estimates, since the enumeration memo has already been destroyed before feature evaluation and the source slots have been released before pairing.

No grammar, feature order, pair sampling, RNG, work-limit, public API, or disabled-path logic changed. The 64 MiB (`67,108,864` byte) workspace and 100,000,000 work-unit limits are unchanged.

The diagnostic allocator tracks simultaneously live C++ allocation payloads, and `wait4` records process peak RSS. The former excludes allocator metadata and stack/mapping overhead; RSS provides a separate whole-process measurement. Measurements were taken in serial, alternating baseline/candidate order, with optimized strict-FP binaries. The public driver runs `symbolicRegression()` and includes initialization, evolution, fitting, and final refinement in the externally measured process CPU. It uses three independent dataset seeds per workload and both 3-second and 10-second total-CPU targets. Training, interpolation, wider domain-valid extrapolation, and identity-challenge rows are separate; search and model selection use training rows only.

## Constructor resource results

Five dataset seeds were used for each constructor workload. Constructor workspace estimates, feature counts, actual work, pair samples, ordered expressions, and allocation/RSS diagnostics are retained in `results/constructor-runs.tsv` and `results/constructor-raw/`.

| Workload | Released result | Candidate result | Median CPU (released → candidate) | Estimated workspace (released → candidate) | Tracked peak payload (released → candidate) | Peak RSS (released → candidate) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 2-variable linear | 5/5 success | 5/5 success | 1.267 → 1.258 s | 52,180,528 → 47,770,096 B | 49,530,916 → 45,936,232 B | 53,964 → 50,124 KiB |
| 2-variable rational | 5/5 success | 5/5 success | 1.265 → 1.259 s | 52,229,248 → 47,818,816 B | 49,618,111 → 45,985,704 B | 54,092 → 50,124 KiB |
| 2-variable trigonometric interaction | 5/5 success | 5/5 success | 1.257 → 1.257 s | 52,180,528 → 47,770,096 B | 49,660,092 → 45,936,232 B | 53,964 → 50,124 KiB |
| 2-variable log/radical | 0/5 (resource fallback) | 5/5 success | 0.684 → 1.358 s | 67,148,896 → 62,738,464 B | 61,916,376 → 61,129,992 B | 67,788 → 66,636 KiB |
| 3-variable polynomial, nested, exponential product | 0/15 (enumeration estimate) | 0/15 (same) | about 0.00003 s | 133,097,984 B (same) | 683 B (same) | about 9,480 KiB (same) |
| 5-variable Feynman-shaped | 0/5 (enumeration count and memory) | 0/5 (same) | about 0.00003 s | 653,619,456 B (same) | 683 B (same) | about 9,480 KiB (same) |

For all previously successful constructor cases (15 paired linear, rational, and trigonometric runs), the candidate and released builds produced exactly the same ordered expressions, constants, work counts, and sampled-pair counts. Repeated direct constructor runs were deterministic. For the two original log/radical fixtures (dataset seeds `2026127101` and `2026127102`), the released estimates were `67,177,504` and `67,115,232` bytes, both above the limit; candidate estimates were `62,767,072` and `62,704,800` bytes. The seed 7201–7203 fixtures show the same transition. Their pre-pair estimated work remained below 100 million; the binding constraint was the workspace estimate. The candidate completed the same pre-existing bounded pair sampler and stayed below both public limits.

The three- and five-variable preflight estimates in the table are the maximum of enumeration storage and the projected feature cache if every template is valid. On an x86-64 GCC 14.2 preflight replay, enumeration alone required an estimated 97,705,984 and 293,100,672 bytes respectively. The three-variable case had 88,496 templates. The five-variable case also exceeded the 100,000-template limit with 258,552 templates.

On successful 2-variable cases the estimated peak fell by about 4.2 MiB. The constructor CPU for already-successful workloads was unchanged within measurement variation. Log/radical CPU rose because the candidate now carries out pairing and equation construction instead of returning early; its 1.36-second median is 13.6% of a 10-second process budget.

## Public search results

`ordinary_refinement` is conventional search with PR #132 final refinement. `released_constructor` is the released PR #140 initializer plus final refinement. `lifetime_candidate` differs only by the storage-lifetime change. Each row below has three independent datasets. Recoveries jointly satisfy both training and interpolation MSE thresholds; exact mathematical equivalence is reported separately below.

| Workload | Budget | Ordinary recoveries at 1e-4 / 1e-6 / 1e-8 / 1e-12 | Released constructor | Lifetime candidate | Candidate vs released interpolation MSE pairs |
| --- | ---: | --- | --- | --- | ---: |
| Linear | 3 s | 3 / 3 / 3 / 2 | 3 / 3 / 3 / 3 | 3 / 3 / 3 / 3 | 0 / 0 / 3 |
| Linear | 10 s | 3 / 3 / 3 / 1 | 3 / 3 / 3 / 3 | 3 / 3 / 3 / 3 | 0 / 0 / 3 |
| Polynomial (3 vars) | 3 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 3 |
| Polynomial (3 vars) | 10 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 3 |
| Rational | 3 s | 1 / 1 / 0 / 0 | 3 / 3 / 3 / 0 | 3 / 3 / 3 / 0 | 0 / 0 / 3 |
| Rational | 10 s | 3 / 1 / 0 / 0 | 3 / 3 / 3 / 0 | 3 / 3 / 3 / 0 | 0 / 0 / 3 |
| Trigonometric interaction | 3 s | 1 / 0 / 0 / 0 | 3 / 1 / 0 / 0 | 3 / 1 / 0 / 0 | 0 / 0 / 3 |
| Trigonometric interaction | 10 s | 3 / 1 / 0 / 0 | 3 / 1 / 0 / 0 | 3 / 1 / 0 / 0 | 0 / 0 / 3 |
| Nested (3 vars) | 3 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 3 |
| Nested (3 vars) | 10 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 3 |
| Log/radical | 3 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 3 / 2 / 1 / 0 | 3 / 0 / 0 |
| Log/radical | 10 s | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 3 / 2 / 1 / 0 | 3 / 0 / 0 |
| Exponential product (3 vars) | 3 s | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 3 |
| Exponential product (3 vars) | 10 s | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 0 / 0 / 3 |
| Feynman-shaped (5 vars) | 3 s | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 0 / 0 / 3 |
| Feynman-shaped (5 vars) | 10 s | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 | 0 / 0 / 3 |

The released constructor fell back on all six log/radical public runs. The candidate constructed two expressions in all six; its median initializer CPU was 1.33 s. At 3 s total CPU, median training/interpolation/extrapolation MSE changed from `2.64e-4 / 6.86e-4 / 2.36e-2` in the released C arm to `4.46e-8 / 1.47e-7 / 1.85e-5`. At 10 s, it changed from `1.20e-4 / 2.55e-4 / 1.70e-3` to the same candidate medians. Candidate process CPU medians were 2.40 s and 9.40 s, versus 2.38 s and 9.44 s for the released constructor. Both raw candidates already met the joint `1e-4` threshold in all six runs, and the generation-zero best exactly matched one raw expression in each run. The final structure key matched a raw key in four runs (seeds 2026127201 and 2026127202 at both budgets). None of the six final expression strings matched a raw candidate exactly. For seed 2026127203 at 3 s, the final key first appears among saved evolutionary bests at generation 7. At 10 s the final key is absent from the saved evolutionary bests. These snapshots cannot establish parentage. This is a limited three-dataset engineering result, not a confirmation study.

Across the 42 paired runs outside log/radical, the final expressions and scores matched. Eight pairs differed by one published generation and 48 candidate evaluations under the CPU stopping rule. Three-variable and five-variable workloads remain preflight fallbacks. Public process CPU includes constructor time; in the candidate’s log/radical cases, candidate evaluations and loss attempts were lower than the fallback arm because the fixed total CPU budget was shared with the successful constructor.

## Mathematical witness disposition

The independent interval counterexample checker was run offline on each of the 144 final returned expressions against its generating equation over an expanded, domain-valid input box. It found a separating point for all 144: **144 disproved exact real-function equalities, zero unresolved, zero proved**. Thus threshold passes above describe numerical approximation, not recovery of the exact generating equation. The checker addresses real-function equality, not bitwise binary64 execution equivalence. No reference equation or assessment observation was available to candidate selection.

## Reproduction

From this branch’s worktree, the strict-FP drivers are built from the same existing benchmark source against the released baseline worktree at the merge and this candidate worktree. Example flags: `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math`. The retained commands and scripts are:

```sh
python3 benchmarks/engineering/initializer_lifetime_20261222/run_constructor_matrix.py \
  /tmp/genetik-lifetime-baseline /tmp/genetik-lifetime-candidate \
  --output benchmarks/engineering/initializer_lifetime_20261222/results
python3 benchmarks/engineering/initializer_lifetime_20261222/run_public_matrix.py \
  /tmp/genetik-driver-baseline /tmp/genetik-driver-candidate \
  --output benchmarks/engineering/initializer_lifetime_20261222/results
python3 benchmarks/engineering/initializer_lifetime_20261222/analyze.py
```

`initializer_lifetime_diagnostic.cpp` implements the direct constructor/allocation measurement. `results/` retains raw run records and generated summaries. The exact CMake contract command is `ctest --test-dir <build> -R genetik_constructive_initializer_contracts --output-on-failure`; the multi-translation-unit check is `ctest --test-dir <build> -R genetik_constructive_initializer_multi_translation_unit --output-on-failure`.

## Decision and limits

The candidate releases only dead vector-slot storage, makes no algorithmic choice changes, and safely moves all five log/radical constructor cases from a workspace fallback to successful bounded construction. It preserved exact outputs and sampling on every previously successful deterministic direct-constructor case, improved public log/radical numerical results under the same total process CPU caps, and left three/five-variable resource fallbacks unchanged. This supports a narrowly scoped opt-in production PR. It does **not** establish symbolic equation recovery on log/radical or general multivariate feasibility, and the three fresh public datasets per workload are too few to make broad statistical claims.
