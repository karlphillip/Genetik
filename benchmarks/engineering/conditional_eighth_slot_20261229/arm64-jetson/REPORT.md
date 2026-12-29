# ARM64 portability replay: conditional eighth slot

This is a portability replay of the frozen 480-case panel, not an
independent statistical sample. The production base and frozen investigation
are unchanged. No production code, policy, source input, target, acceptance
criterion, or scheduled ID was modified.

## Result

The ARM64 run reproduced the published restricted-identity outcomes and all
fixed acceptance decisions. The simple first-stalled policy F remains slightly
ahead of residual-ranked C in the primary panel; C still improves on T and the
matched random control R. This supports portability of the observed result,
not a claim that C is better than F or a general production recommendation.

| Primary (336) | Restricted identities | Strict hits (train, interpolation, outside all finite; MSE ≤ 1e-24) | Returned |
|---|---:|---:|---:|
| B, released fit | 0 | 0 | 0 |
| T, original eighth slot | 137 | 268 | 272 |
| C, residual-ranked stalled pair | 154 | 301 | 305 |
| R, uniform eligible stalled pair | 143 | 283 | 287 |
| F, first eligible stalled pair | 155 | 303 | 308 |

Paired restricted-identity comparisons reproduced the preregistered counts:

| Comparison | Wins | Losses | Ties | Net | Two-sided exact p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| C vs T | 17 | 0 | 319 | +17 | 0.0000152588 | 0.0000305176 |
| C vs R | 12 | 1 | 323 | +11 | 0.00341797 | 0.00341797 |
| C vs F (descriptive) | 3 | 4 | 329 | −1 | 1.0 | — |

By primary family, restricted proofs T/C/R/F were: triple exponential
16/18/17/19; trigonometric product 28/28/28/28; mixed argument
28/28/28/28; cosine contrast 24/28/25/28; nonlinear product 13/24/17/24;
square exponential 28/28/28/28. C and F both retained all T proofs and strict
hits in the 72 genuine-offset controls: 20 proofs and 42 strict hits each.
No policy accepted either excluded-shape family and no invalid predictions
were recorded. The 16 earlier supported shapes yielded 7/8/7/8 proofs for
T/C/R/F; the 40 transfer cases yielded 9/14/9/15. These strata stay separate
from the 336-case primary endpoint.

On the 64 primary cases where the first seven starts did not qualify and a
pair had exhausted 128 attempts, C's selected eighth slot returned 33 models,
F returned 36, R returned 15, and T returned none. C chose a compatible
coefficient-erased pair in 33 cases, F in 35, and R in 11. Compatibility is a
structural diagnostic, not proof of identity. Across primary plus controls,
the true-offset outcomes were unchanged. The retained per-case and witness
files contain every classification and counterexample disposition.

## ARM64 versus archived x86-64

The panel has all 480 scheduled cases. Training row hashes, all four split
hashes, case IDs, targets, policy order, and assessment records match the
archived panel. The decision comparator reports no differences in C/T/R/F
shortlists, first-seven prefixes, random draws, starts, attempt work, fitting
expressions, coefficient-reconstructed expressions, winner slots, or selected
models. The per-family proof/strict/return/classification counts are equal.

There are two classes of raw-record differences:

1. The B fitter's work counter differs in seven cases (IDs 131900021,
   131900029, 131900451, 131900538, 131900703, 131901009, and 131901019).
   This did not change B's accept/refuse status or selected expression. One
   accepted B expression is byte-identical across hosts.
2. The comparator's broad `any_non_timing_field` flag appears on raw C/T/R/F
   output for the 465 cases where those arms ran. Inspecting the compared
   decision signatures shows that starts, seeds, fit/reconstruction outputs,
   slot winners and selection are unchanged. The remaining raw differences
   are intermediate floating-point diagnostics at the last bits; they did not
   alter a shortlist, gate, action or score. Do not interpret that broad flag
   as 465 changed decisions.

The independent cross-check scored all 5,848 saved split/policy values with
zero differences and agreed on all 1,462 returned expressions. It reported
725 restricted proofs and the same five supplementary proofs (730) when
products of exponentials are expanded. These extra identities are not part of
the fixed endpoint and do not imply bitwise binary64 equality. The ARM64
container has SymPy 1.12; archived cross-check metadata says 1.14.0. Despite
that version difference, the additional expression list, proof counts and
scores agree.

## Resources and qualification

- Compiler: GCC 13.3.0; Python 3.12.3; ARM64 `aarch64`.
- Flags: strict optimized C++20 with `-ffp-contract=off -fno-fast-math`.
- Panel: 600.970 process CPU seconds and 599.970 elapsed seconds, including
  child execution, scoring and compression; within the 800/1,200-second
  runner caps. The recorded training phase used 576.333 CPU seconds.
- Largest child RSS: 36,024 KiB; the 512 MiB address-space cap was retained.
- Maximum child CPU and elapsed: 0.5913 and 0.5944 seconds, within 3/10
  seconds. Maximum B-plus-extension policy CPU was under 0.892 seconds,
  within six seconds.
- Panel completed all 480 IDs once; no retries, missing rows, invalid
  predictions or cap failures.
- Frozen checksums and offline archive replay passed. Native policy
  contracts passed; disposable development run completed 15 cases; all 14
  Python harness tests, six witness tests, and focused coefficient
  reconstruction and nonlinear-pair multi-TU contracts passed.
- The sanitizer contract phase passed. One optional ASan/UBSan disposable
  child exceeded the README's 30-second per-child smoke timeout; no sanitizer
  diagnostic was emitted before timeout. This is recorded as a smoke timeout,
  not as a clean full sanitizer qualification.

## Interpretation

The portability run reproduces the fixed-panel finding: C beats T and R on
the primary restricted-identity endpoint under the preregistered tests, while
F has one more proof than C and is descriptively not worse. C preserved the
observed genuine-offset results. The ARM64 replay is not new statistical
evidence; it shows the same decisions and exact identity dispositions on a
second architecture. Policy CPU totals include shared B and are not additive:
primary CPU was B 150.871s, T 212.074s, C 211.111s, R 211.144s, F 210.975s.
No production policy change is justified by this portability replay alone.
