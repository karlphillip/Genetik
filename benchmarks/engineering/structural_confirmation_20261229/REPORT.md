# When an extra intercept prevents equation recovery

**Decision.** Keep all three challengers experimental. Ranking expressions
by how well they might fit after a small coefficient change produced seven
more proofs than ranking by initial error. This missed the fixed minimum
of twelve. Removing the intercept from every pair rescued many stalled fits
but failed every true-offset control. Splitting the available slots between
both forms also lost useful fits.

[Plan](PLAN.md) · [Per-case outcomes](evidence/per_case.csv) ·
[Paired comparisons](evidence/summary.json) · [Trial diagnostics](evidence/diag.json) ·
[Reproduction](README.md) · [ARM64 instructions](JETSON_TASK.md)

## Fresh comparison

One synthetic engineering run on x86-64 used 272 distinct new training
datasets. The 192 primary cases have 32 draws for each of six known
families. The other cases test real intercepts (48), shapes supported by
the released fitter (16) and shapes outside the extension (16). No training
hash or ID overlapped the development panel. The same families were studied
previously, so this tests new samples within a narrow grammar.

B calls the released pair fitter and coefficient reconstruction. On a
residual refusal, each experimental arm screens the same 52,992 combinations
and fits eight starts. All use two single-term starts. A selects six pairs
by their current affine residual. T ranks them using the residual after
projecting on the features and their slope derivatives. R chooses randomly
from the same affine shortlists. Z copies T's starts with only the final
intercept removed from each pair. H spends the six pair slots fitting
T's first three pairs twice, with and without the intercept. Every fit
has at most 128 loss attempts. Only training data enters selection.

| Policy | Restricted proofs / 192 | Strict numerical hits / 192 | Proofs / 48 offset controls | Strict / 48 offsets | Primary CPU seconds including B |
|---|---:|---:|---:|---:|---:|
| B released | 0 | 0 | 0 | 0 | 49.80 |
| A initial error | 70 | 141 | 11 | 28 | 73.65 |
| T tangent | 77 | 151 | 13 | 31 | 77.72 |
| R random | 13 | 20 | 0 | 0 | 79.54 |
| Z zero intercept | 89 | 179 | 0 | 0 | 70.09 |
| H split slots | 83 | 179 | 10 | 28 | 74.01 |

A proof means equality over the reals under the fixed algebraic rules,
interpreting parsed binary64 literals as exact rationals. A strict hit
requires MSE at most 1e-24 on training, independent interpolation and an
outside-box split, plus finite probe results. A refusal earns neither.
These are distinct endpoints. All primary proofs came from the 96 cases
with simple dyadic coefficients. Among 96 continuous draws, T, Z and H
achieved 74, 89 and 90 strict hits respectively, with **zero proofs**.
The comparison covers a specialist, with no ordinary evolutionary runs or
framework ranking.

### Fixed primary tests

| Restricted identities | Wins | Losses | Ties | Net | Two-sided exact p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| T vs B | 77 | 0 | 115 | +77 | 1.32e-23 | 6.62e-23 |
| T vs A | 10 | 3 | 179 | +7 | 0.0923 | 0.1846 |
| T vs R | 64 | 0 | 128 | +64 | 1.08e-19 | 4.34e-19 |
| Z vs T | 13 | 1 | 178 | +12 | 0.00183 | 0.00549 |
| H vs T | 12 | 6 | 174 | +6 | 0.2379 | 0.2379 |

| Family, 32 apiece | A proofs | T | R | Z | H |
|---|---:|---:|---:|---:|---:|
| Triple exponential | 10 | 7 | 0 | 12 | 11 |
| Trigonometric product | 11 | 16 | 1 | 15 | 15 |
| Mixed argument | 16 | 16 | 9 | 16 | 16 |
| Cosine contrast | 11 | 14 | 0 | 15 | 15 |
| Nonlinear product | 9 | 9 | 2 | 16 | 15 |
| Square exponential | 13 | 15 | 1 | 15 | 11 |

T failed the effect size, significance and family checks against A.
Z cleared the pooled comparison but lost one trigonometric identity and
all 13 T proofs on the offset controls. H missed the eight-proof minimum
and significance, lost ground within families, and lost three true-offset
proofs. All three kept B's strict hits and met the CPU and validity limits.
None returned a model on the 16 excluded cases. On the 16 previously
supported cases B had seven proofs and 15 strict hits. Z and H added one
of each.

## What failed and what helped

Of T's 41 primary refusals, nine had no selected start with compatible
coefficient-erased structure. In the other 32, a compatible pair used
all 128 attempts. On the same starts with the intercept removed, the
median fell to 19 attempts. Thirty of the 32 counterpart fits passed
training admission, 29 cases achieved strict accuracy with Z and 13
yielded proofs. These are new cases. The earlier 15 capped misses were
left intact. A shape match ignores coefficients and offsets and cannot
by itself certify a fit.

H preserved all T primary strict hits. It lost three offset hits on
IDs 130901114, 130901010 and 130901000. T's successful fits used its
fourth, fifth and sixth pair respectively, exactly the slots H replaced.
Forcing a zero intercept always is inappropriate even when the structure
otherwise looks right.

**Why score and identity can disagree.** On ID 130900112, H had both the
correct cosine coefficient 0.625 and its adjacent binary64 value
0.62500000000000011. Their computed training L2 values were 2.648e-16
and 2.452e-16. Strict training preference selected the latter. The interval
witness contradicts real identity for that expression. More generally, 77
of T's 77 selected proofs and 88 of Z's 89 first became provable after
coefficient reconstruction. Fitting the right structure alone rarely
settled the coefficients exactly.

The [independent SymPy check](evidence/cross.json) reproduced all restricted
decisions on 779 physical returns and all 3,116 stored MSE values exactly.
Allowing the additional real identity exp(u)exp(v) = exp(u+v) proved five
more H outputs and one more R output. H would have 88 primary proofs and
R 14 under that broader convention. Those six were unresolved under the
original rules. The primary tests above retain their fixed definition.
The expanded rule cannot erase H's three offset losses or its incorrect
one-ULP choice. Neither proof method asserts binary64 evaluation equality.

## One follow-up worth testing

After inspecting the results, I replayed a single alternative using
**saved trials only**. Keep the first seven T fits. If none qualifies and
a paired fit has used 128 attempts, take the capped pair with smallest
post-reconstruction training relative residual (earlier slot on ties)
and use its recorded no-intercept variant for the eighth slot. Otherwise
keep T's original final start. No law or assessment score enters that rule.

This [exploratory replay](evidence/last_slot.json) substituted 41 primary
starts. It returned 172 expressions and proved 86 identities, nine more
than T with no lost T proof. It used 105,974 logged fit attempts versus
109,158. All 48 offset-control selections stayed unchanged. Three newly
selected expressions lack full saved assessment records. No new scores or
live CPU readings were taken for this replay. The rule was chosen after
seeing this panel, so it needs a fresh test with a matched random control.
Do not use these numbers in the fixed decision.

## Verification and limitations

- [Development](https://github.com/karlphillip/Genetik/tree/3dcf618a14a98b9589346dd99109b710bba39f1c/benchmarks/engineering/structural_composition_20261229)
  and [ARM64 replay](https://github.com/karlphillip/Genetik/tree/5017c830f27ce3357f5c440332bde9e21cdb517c/benchmarks/engineering/structural_composition_20261229/arm64-jetson)
  share their 128 inputs. Offline replay verified the ARM64 checksums,
  per-case analysis, comparison, witness records and diagnosis. Only two
  B work counts differed in the non-timing per-case comparison. The raw
  intermediate scores include small differences. Neither archive supplies
  observations to this run.
- [Pre-evaluation commit](https://github.com/karlphillip/Genetik/commit/e4b65599f4e7a60c6cc6f065929bcf6502435f68)
  pins the plan, source and thresholds. The run used GCC 14.2 strict FP.
  All 272 IDs completed once, with 272 B calls and 257 calls per alternative.
  The runner used 258.64 process CPU seconds and 257.23 elapsed seconds
  including assessment. Maximum policy CPU was 0.799 seconds. Maximum child
  RSS was 25,532 KiB. Policy totals share B, so they cannot be summed as
  physical work. Compilation, development tests, offline analysis and
  packaging are outside the timed panel.
- The initial offline audit stopped when it simplified away zero-amplitude
  terms on 12 starts across IDs 130900204, 130900206 and 130900208.
  [The corrected binding check](bindings.py) verifies the full starting
  tree before algebraic simplification, including zero-amplitude terms.
  It passed on all 10,280 recorded starts. No panel fits or scoring calls
  were repeated. The pre-panel identity rules, endpoints, selection code
  and thresholds are unchanged.
- Eleven development tests, six witness tests, the two Release API
  contracts and ASan/UBSan smoke checks on two disposable fixtures passed.
  The sanitizer smoke used leak detection off and covered the library
  validator and all six policies. No full repository CI qualification or
  independent production review is claimed.
- All targets are noiseless synthetic functions of three inputs, with 128
  training rows and a deliberately bounded grammar. The current results
  support a separate engineering comparison only. No library or default
  changed and no integration PR is proposed.
