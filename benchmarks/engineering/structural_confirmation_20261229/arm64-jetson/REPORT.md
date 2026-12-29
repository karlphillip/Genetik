# ARM64 portability replay — structural composition confirmation

## Scope and result

This is a portability replay of the fixed 272-case synthetic panel, not a
new statistical confirmation. The source branch remains pinned at
`06671e147434df313090b728a78a3ddd53d51ebf`, frozen panel implementation at
`c9f0ab11bcad75e490ecf3e6579c866cda9f2bcf`, and production base at
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The work used the published
binary64 target labels. No new equations or dataset ranges were generated.

All 272 cases and all scheduled calls completed once. The ARM64 decision
and identity results match the published x86-64 results. There are small
low-bit differences in fitted diagnostic values and three baseline fitting
attempt counts, but no changed candidate, winner, proof, numerical-hit
classification, or assessment score. The fixed acceptance decision is
unchanged: none of T, Z, or H satisfies every preregistered gate.

## Verification

- Every original file in the investigation `SHA256SUMS` verified.
- Replaying the published x86-64 offline analysis reproduced its
  `per_case.csv`, `summary.json`, `witnesses.json`, `diag.json`, and
  `last_slot.json` byte-for-byte.
- The archived proof tests passed (6/6); the independent interval witness
  tests passed (6/6).
- A strict optimized ARM64 Release binary built with GCC 13.3.0 and the
  frozen flags. The disposable public-API rehearsal and full screen test
  suite passed (11/11). The coefficient-reconstruction and nonlinear-pair
  multi-translation-unit API contracts also passed.
- The zero-amplitude start test confirms that a zero-weight term is still
  required to bind to its correct basis before structural simplification.
  The full panel audit bound all 10,280 recorded alternative fit starts.
  The audit's altered-winner and T/Z/H expression-surgery checks passed.
- The supplementary SymPy 1.12 check agreed with the restricted identity
  decisions and all 3,116 stored score values. It found the same six
  additional identities as the published x86-64 SymPy check.

The structural grammar is intentionally narrow. It constructs terms from
three variables and their six unordered quadratic atoms, then considers
single transformed atoms, transformed sums, and products of transformed
atoms. The main and side feature collections contain 1,152 and 45 terms;
all 52,992 affine pairs are screened. The tangent score is a training-only
optimistic projection onto centered candidate values and their local slope
derivatives (two-pass modified Gram-Schmidt). Those derivative columns only
rank starts; they are not emitted as expressions. Coefficients and intercepts
are fitted on training rows, clipped starting literals are within the stated
expression envelope, and accepted models are selected by training residual
with deterministic earlier-slot tie breaking. Assessment rows are read only
after training records have been closed.

The identity checker treats binary64 literals as exact rationals and
canonicalizes the permitted polynomial structure with recursive `sin`,
`cos`, and `exp` atoms. Its fixed primary result does not expand products of
exponentials. Interval witnesses independently disprove some candidates;
no witness contradicts a restricted proof. This establishes neither
bitwise binary64 equality nor general equivalence outside the checker’s
rules. The supplementary expanded SymPy comparison is reported separately.

## Fixed-panel outcomes

The primary endpoint is restricted real identity on 192 cases. A strict
numerical hit requires finite values and MSE `<= 1e-24` on training,
interpolation, and outside-box splits. It is not a proof of equation
identity.

| Policy | Restricted proofs / 192 | Strict numerical hits / 192 | Returned / 192 |
|---|---:|---:|---:|
| B released fitter | 0 | 0 | 0 |
| A affine-error starts | 70 | 141 | 141 |
| T tangent-ranked starts | 77 | 151 | 151 |
| R random starts from affine-screened pools | 13 | 20 | 22 |
| Z T starts with pair intercepts removed | 89 | 179 | 181 |
| H split T/Z pair slots | 83 | 179 | 180 |

Per-family proof/strict counts (same as x86-64):

| Family (32 cases each) | B | A | T | R | Z | H |
|---|---:|---:|---:|---:|---:|---:|
| triple exponential | 0/0 | 10/18 | 7/13 | 0/0 | 12/25 | 11/25 |
| trigonometric product | 0/0 | 11/25 | 16/32 | 1/2 | 15/32 | 15/32 |
| mixed argument | 0/0 | 16/32 | 16/32 | 9/14 | 16/32 | 16/32 |
| cosine contrast | 0/0 | 11/23 | 14/27 | 0/0 | 15/30 | 15/30 |
| nonlinear product | 0/0 | 9/16 | 9/16 | 2/2 | 16/29 | 15/29 |
| square exponential | 0/0 | 13/27 | 15/31 | 1/2 | 15/31 | 11/31 |

On the 48 positive controls with genuine additive offsets, A achieved
11 proofs and 28 strict hits, T 13/31, R 0/0, Z 0/0, and H 10/28. Z's
better primary proof count therefore does not carry over to offset models;
it loses all 13 T proofs and all 31 T strict hits on these controls. H loses
three T proofs and three strict hits there. Neither control was mixed into
the 192-case primary endpoint. T, Z, and H returned no model on either
outside-grammar negative family (`triple_sin`, `nested_sum`).

The paired restricted-identity tests exactly reproduce the frozen x86-64
values:

| Comparison | Wins | Losses | Ties | Net | Two-sided exact p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| T vs B | 77 | 0 | 115 | +77 | 1.32349e-23 | 6.61744e-23 |
| T vs A | 10 | 3 | 179 | +7 | 0.0922852 | 0.1845703 |
| T vs R | 64 | 0 | 128 | +64 | 1.08420e-19 | 4.33681e-19 |
| Z vs T | 13 | 1 | 178 | +12 | 0.00183105 | 0.00549316 |
| H vs T | 12 | 6 | 174 | +6 | 0.2378845 | 0.2378845 |

Thus T misses its frozen effect-size and adjusted-significance targets
against A (net target +12; observed +7), and also loses a primary family
comparison. Z misses the family and offset guardrails despite its +12 net
proofs over T. H misses the +8 effect target, significance, family, and
offset guardrails. Portability does not change any acceptance gate.

## Conditional eighth-slot replay and start binding

The conditional eighth-slot calculation in `last_slot.json` is a
post-hoc replay of saved T and Z trials, not an executed policy and not part
of the primary comparison. It retains the first seven T fits and, only when
they have not qualified and a paired T fit hit its 128-attempt cap, replaces
slot eight with the recorded no-intercept counterpart having the smallest
post-reconstruction training relative residual (earlier slot wins ties).

On ARM64 the replay exactly matches the x86-64 calculation. Among the 192
primary cases it changes 21 final choices, raises restricted proofs from 77
to 86 (+9), has no proof losses, and uses 105,974 logged fit attempts versus
109,158 for T. It changes no choice among the 48 offset controls (13 proofs
and 31 strict hits remain), and gains one proof among the separate 32-case
other group. This is exploratory, selected after this fixed panel, and has
no independent evidence; it does not qualify as a production policy.

The audit checks the complete pre-simplification expression tree, including
terms whose current coefficient is zero. The unit test demonstrates that a
shape-only simplifier would erase `0.0 * exp(...)`, while the binding check
still rejects a different variable, transform, sign, missing side term, or
intercept policy. Across the 257 cases that ran alternatives, H's eight
starts equal T's first five starts followed by Z's three paired starts;
T and Z share the same ranking prefix and each Z pair differs from the T
start only by removal of its final intercept.

## Cross-architecture comparison

All 272 case IDs, families, grids, training hashes, assessment hashes, and
run routing match. Across the 257 eligible datasets for each alternative,
there are zero differences in structural shortlist membership, start
indices, seeds, fit work, fitted expressions, reconstructed expressions,
winning slots, or selected output expressions. The 1,632 per-case policy
rows have identical proof, strict, invalid, classification, shape, return,
node-count, and outside-error outcomes; the witness file is byte-identical.
All 3,116 independently recomputed MSE values are identical, with zero
score differences. Restricted proof classifications match exactly.

`compare.json` labels raw records for every alternative as having an
`any_non_timing_field` difference. Inspection shows these are low-bit
numerical diagnostic fields, not decision changes: across 10,280 trial
lines, affine and tangent ranks/scores are equal; maximum absolute deltas
are `1.56e-15` for reconstructed relative residuals and `1.07e-14` for
final L2. The selected strings and scores remain exact. The three actual
B work-count differences are:

| Case | x86-64 (visits, starts, losses) | ARM64 |
|---:|---:|---:|
| 130900222 | 593616, 12, 573 | 593616, 12, 576 |
| 130900410 | 593616, 12, 694 | 593616, 12, 618 |
| 130901011 | 589122, 12, 439 | 589122, 12, 318 |

Each retained the same B refusal/selection and the same alternative
results. These small optimizer-work differences are reported rather than
normalized away.

The primary interval checker plus fixed identity canonicalizer found the
same decisions on both architectures. Across all 779 physical returned
expressions, the restricted checker proves 375 identities. The optional
expanded SymPy rule `exp(u) * exp(v) = exp(u + v)` proves 381, adding five H
outputs and one R output; those six remain unresolved under the frozen
restricted definition. This expanded count is supplementary only.

## Resource use

| Measure | ARM64 result | Frozen limit |
|---|---:|---:|
| Panel process-tree CPU, including scoring/compression | 356.234 s | 600 s |
| Panel elapsed | 355.487 s | 960 s |
| Largest child RSS | 28,072 KiB | 512 MiB address space |
| Maximum single child CPU | 0.577 s | 3 CPU s |
| Maximum single child elapsed | 0.579 s | 10 s |
| Maximum B + one alternative policy for a case | 0.857 s | 6 CPU s |
| Calls: 272 B + 1,285 alternatives | 1,557 | frozen schedule |

The training phase used 342.941 CPU seconds; scoring and packaging brought
the complete process-tree total to 356.234. Each per-policy total below
includes the shared B call and must not be summed as physical work:

| Policy | CPU seconds including B, all 272 |
|---|---:|
| B | 119.303 |
| A | 159.957 |
| T | 168.966 |
| R | 169.245 |
| Z | 154.965 |
| H | 162.598 |

T cost 1.056x A and 0.998x R; H cost 0.962x T and Z 0.917x T, all within
the plan's 1.20x comparisons. These are execution costs on this ARM64 host,
not a claim of matched performance across x86-64 and ARM64. The x86-64
report recorded 258.64 total process CPU seconds; different hardware and
compiler builds account for a runtime difference, while decisions matched.

## Disposition

This portability qualification passes: the frozen panel completed within
its limits, same-host results reproduce, and all cross-architecture
scientific decisions are unchanged. The investigation's predeclared
algorithmic acceptance remains failed. T is a promising ranking signal
against B and R but does not clear the required margin against A; Z's
intercept removal damages genuine-offset recovery; H does not recover the
lost control performance. Keep all policies experimental. The eighth-slot
rule requires a fresh, prospective comparison with its own matched control
before it can support a new policy decision.
