# ARM64 portability qualification: last-slot displacement

## Scope and pinned inputs

This is a portability replay of the frozen synthetic panel, not an independent statistical confirmation. The source investigation was fetched from GitHub at `8d84eabbd14755e150999ea61e5453723d6fe2f3`, whose parent is `eaf955b7ee97585a9fe09f200341f6dc6c37c513` and whose source target is production base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. No production source, default, panel selection, or fitting parameter was changed.

The original plan is 128 scheduled cases: 64 paired, deliberately enriched translation cases and 64 unfiltered cases (32 pairs per family). The enriched set was selected by a training-only rank scan before scheduled fits. The post-panel incident search is separate and is not included in the 128-case panel or any frequency estimate.

The full source `SHA256SUMS` passed before execution. The audit, displacement, guard, and exact-identity checks reproduced the published x86-64 JSON records exactly, except the crosscheck records the installed SymPy version. The ARM64 panel used the fixed published selection and stored binary64 target labels; no rank scan or new sample selection was run.

## Counterexample 133900028

The standalone frozen incident audit reproduced before the live fit. The strict Release ARM64 reproducer then returned `reproduced: true` and matched all recorded decision fields and outputs:

| Arm | Start selected at end | LM attempts | Result |
|---|---:|---:|---|
| B | — | 809 | Refusal |
| T | pair 10546, slot 8 | 710 | Returns exact equation |
| C | pair 10578 substituted for slot 8 | 651 | Refusal |
| R | pair 10578 substituted for slot 8 | 651 | Refusal |
| F | pair 10535 substituted for slot 8 | 697 | Refusal |
| G | T's complete schedule; no extra start needed | 710 | Returns the same exact equation as T |

The target is `0.75*sin(1.125*x2*x2 + x0) + 0.5*cos(0.625*x2) - 0.75`. T's seventh start had relative training residual `7.1622171208690576e-5`; its untouched eighth start reached `9.6971433940376778e-17` and materialized the exact literals. The returned expression was `((0.75 * sin((x0 + 1.125 * (x2 * x2)))) + (0.5 * cos(0.625 * x2))) - 0.75` (the archived serialization includes explicit `1.0 * x0`). T and G had training/interpolation/outside/boundary MSE `1.3481509610710651e-33`, `1.2759285881565438e-33`, `3.659266894335748e-33`, and `2.7391003653507353e-33`. C, R, and F returned no expression. The live run used 1.95174068 process CPU seconds and 1.81592464 elapsed seconds, below the incident limits.

## Fixed 128-case panel

All 128 cases completed once. Outcomes are restricted exact proofs / strict numerical hits. Strict numerical recovery requires finite predictions and MSE at most `1e-24` on each of training, interpolation, outside, and boundary splits.

| Arm | Restricted exact identities | Strict hits | Returned |
|---|---:|---:|---:|
| B | 0 | 0 | 0 |
| T | 62 | 62 | 62 |
| C | 68 | 84 | 84 |
| R | 68 | 73 | 73 |
| F | 68 | 75 | 75 |
| G | 68 | 75 | 75 |

`crosscheck.py` reports 334 restricted exact proofs over all returned arm/case outputs and 369 after supplementary exact exponential expansion. The supplementary additions are 16 C, 5 R, 7 F, and 7 G outputs. There were 369 returned outputs total. It reports zero score differences across all 1,476 saved split scores and largest difference 0.0 on ARM64. The x86-64 `cross.json` agrees on every result field; only its SymPy version is 1.14.0 versus 1.12 here. The separate interval counterexample artifact labels all 369 returned rows unresolved (`no separation`); that is not an algebraic disproof and does not override the exact symbolic checks. Neither symbolic proof establishes bitwise-identical binary64 evaluation.

The guard replay found 62 ordinary routes and 66 eligible retries. G's first eight trials match T for every case; each retry matches F's substituted trial. G spent 3,127 additional LM attempts and 34,125 reconstruction evaluations, used 1,090 starts in total, and skipped no F proof. G and F have identical panel outcomes. There are no cases where replacement G lost a T proof or strict hit. Across the 36 accepted T fits in the targeted rank-six subset, every exact structure was already represented by an algebraically equivalent product in slot seven as well as slot eight. The slot-seven proof uses exponential expansion and remains distinct from strict binary64 equality.

The paired-input displacement replay is byte-for-byte identical to the x86-64 result and reports `losses: []`. The targeted base and nonzero-offset members share their final basis ID in all 32 pairs. This stress panel establishes possibility/guard behavior, not prevalence; the post-hoc enriched subset must not be used as an unbiased frequency estimate.

## Cross-host differences

The trained input hash, assessment score hashes, routing, shortlist pools, starts, per-trial work counts, seed literals, fitted expressions, reconstructed expressions, winner IDs, and selected outputs matched the published x86-64 panel for every case. The exact score records also match. No comparison flag reported changed training data, assessment data, routing, score record, or policy signature.

The broad `any_non_timing_field` diagnostic did flag raw intermediate numeric fields for all 128 cases in T/C/R/F/G; these are low-bit projection/residual differences and did not alter a basis, start, work count, fit, winner, output, or score. B's loss-attempt count differed on six cases only: `132900213` 326→328, `132900269` 459→456, `132901406` 1015→1018, `132910032` 1077→1080, `132910042` 1069→1077, and `132910055` 1060→1061. B returns no model in all cases. These count differences are retained rather than normalized away.

## Resource and qualification record

The fixed panel used GCC 13.3.0, Python 3.12.3, aarch64, C++20 strict Release flags `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror`. Release binary SHA-256: `e047bc25d327f57cb3fc00b3e4ede941dd507a141ad40280d00ea17c45b9a7e5`.

- Fixed panel runner: 194.82978664 process CPU seconds, 194.53892775 elapsed seconds; maximum child RSS 19,744 KiB.
- Largest single native child: B at 0.56346 CPU / 0.56619 elapsed seconds. The largest B plus extension was G at 0.833916 CPU / 0.838718 elapsed seconds. All are within 3 CPU / 10 elapsed per child and 6 CPU for B plus extension; the runner was within 400 CPU / 650 elapsed.
- `screen contracts`, the 15 Python harness tests, and six equation-witness tests passed. The disposable rehearsal completed in 19.8698 process CPU / 19.8928 elapsed seconds with 16,768 KiB maximum child RSS.
- The focused ASan/UBSan smoke passed without diagnostics. T, G, and F stages took 113.949, 115.738, and 98.074 seconds respectively, each under the documented 120-second per-process limit.
- Release multi-translation-unit coefficient-reconstruction and nonlinear-pair regressions both passed.

## Limitations

The panel repeats the same 128 fixed cases from x86-64 and is not fresh statistical evidence. Results do not estimate operational loss rates. G intentionally exceeds the eight-start count on 66 cases; this is the frozen experimental guard policy, not production behavior. Tiny floating-point intermediate differences and six B work-count differences are platform-specific even though selected outputs and all assessment scores match. Exact real-function identity, finite-grid numerical accuracy, interval counterexample search, and binary64 execution equality are separate claims.
