# ARM64 portability replay: deferred single-term slot

## Result

The exact 237-case schedule completed once on ARM64, with 1,422 native calls
and no failed cases. The replay confirms the central tradeoff in the frozen
experiment: deferring the second single-term fit can recover the thirteen
retained historical controls and improve the unfiltered 192-case panel, but
it can displace an essential second-single result. Therefore the frozen
preservation gate fails, and this result does not qualify D as a generally
safe replacement policy.

The published branch was fetched at
`879c9c8c1c41130f65a3a7d37700a78bd8cc8347`; the production base is
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The implementation pin is
`8c6b6c268209c7a39d07c7434b83a9805da4c60c`, whose parent is the stated
production base. The fetched worktree was clean before qualification.

## Qualification

| Check | ARM64 result |
|---|---|
| Published source/evidence SHA256SUMS | all entries passed |
| Frozen offline audit | `per_case.csv`, `summary.json`, `witnesses.json` byte-identical |
| Separate decision and slack recount | byte-identical to frozen evidence |
| Earlier control check | all twelve F-only identities and incident 133900028 verified |
| `opportunity.py` with the 480-case and 128-case predecessors | byte-identical to frozen `opportunity.json` |
| Release build/contracts | passed |
| Disposable rehearsal | 16 IDs; passed |
| Harness and decision tests | 20 passed |
| Cap sweep | 128 positive caps × 3 modes = 384 passed; 128 saturated fixture caps |
| Multi-translation-unit fitting contracts | passed |
| ASan/UBSan disposable smoke | T/F/J/D/W all completed; no sanitizer report |
| Fixed panel | 237/237 cases, 1,422 calls, no failed IDs |

The recorded decisions independently satisfy the physical-order checks: the
first seven D/W trials are T's first singleton followed by all six T pair
starts (including pair six); any deferred retry is selected from the first
five pair slots whose original fit spent 128 attempts. A retry regenerates
the original seed with only the root intercept removed. Admission and winner
selection use training residual/L2 only, with the original T rank breaking
ties ahead of a retry. The native policy contracts exercise the ordering,
eligibility, retry-cap and zero-budget boundaries.

Release flags were `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math
-pthread -Wall -Wextra -Wpedantic -Werror`. The binary SHA-256 is recorded in
`evidence/meta.json`. The ASan/UBSan smoke used the published 300-second
per-child diagnostic timeout and disposable test input, not a scheduled case.
Compilation and qualification were outside the panel resource totals; their
wall times were not separately instrumented.

## Panel results

Counts below are restricted real-function proofs / strict numerical hits /
returned models. Strict hits require finite training, interpolation and
outside-box MSE no greater than `1e-24`, plus the boundary checks. Exact
proofs and numerical fit are separate outcomes.

| Panel | n | T | F | J | D | W |
|---|---:|---:|---:|---:|---:|---:|
| Retained historical controls | 13 | 1/1/1 | 12/12/12 | 1/1/1 | 13/13/13 | 3/3/3 |
| Enriched second-single stress | 32 | 15/15/15 | 15/15/15 | 15/15/15 | 3/3/3 | 3/3/3 |
| Fresh, unfiltered panel | 192 | 57/81/81 | 98/135/135 | 92/128/128 | 98/135/135 | 73/101/101 |

On fresh cases, D versus J had 6 proof wins, 0 losses and 186 ties (exact
two-sided paired `p=0.03125`, Holm-adjusted `p=0.03125`). D versus W had 29
wins, 4 losses and 159 ties (`p=1.0928604751825333e-5`, Holm-adjusted
`p=2.1857209503650665e-5`). The four W-only proof IDs were 135900022,
135900000, 135900025 and 135900141. D tied F on all 192 fresh cases and
improved over T by 41 restricted proofs (no proof losses). These primary
fresh-panel results reproduce the x86-64 report.

The D/T inclusive process CPU totals on fresh cases were 136.530073 /
136.061571 seconds, a ratio of 1.00345, within the frozen 1.15 bound. D
returned no invalid models. Across the complete panel the runner used
405.227676 process-CPU seconds and 406.001306 elapsed seconds; maximum child
RSS was 27,652 KiB. Every B-plus-alternative call was below six process-CPU
seconds; the maximum was 0.903327 seconds. Maximum child elapsed time was
0.603 seconds. The outer runner limits were 800 CPU / 1,200 elapsed seconds;
per-child limits were 3 CPU / 10 elapsed seconds / 512 MiB.

Fresh alternative LM loss-attempt totals were T 133,340; F 129,288; J
137,957; D 132,456; and W 133,227. D performed 100 substitutions and no
ninth starts. J used 98 ninth starts (4,617 attempts across those retries).
These are attempts, not equal amounts of CPU work; construction and
reconstruction are included in process-CPU measurements.

The fresh family table is:

| Family | n | T proofs/strict | F | J | D | W |
|---|---:|---:|---:|---:|---:|---:|
| Nonlinear product | 48 | 12/18 | 27/38 | 27/38 | 27/38 | 18/27 |
| Sine-cosine product | 48 | 9/13 | 33/45 | 27/38 | 33/45 | 18/23 |
| Cosine contrast | 16 | 10/14 | 12/16 | 12/16 | 12/16 | 11/15 |
| Biased product | 16 | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 |
| Sine offset | 16 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| Triple sine, outside dictionary | 16 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Mixed argument | 16 | 12/16 | 12/16 | 12/16 | 12/16 | 12/16 |
| Solo | 16 | 5/9 | 5/9 | 5/9 | 5/9 | 5/9 |

## Displacement and historical controls

On counterexample 133900028, the sixth paired fit was the only admitted
successful start. T and J selected it, F replaced it and refused, while D
and W kept the pair in their first seven slots and recovered the equation
from the eighth retry. D used 710 attempts and returned the stored exact
expression, matching T/J's attempt count and expression. This preserves the
displacement incident.

D also recovered all 13 retained historical regression controls: the
133900028 incident and the twelve sine-cosine equations that F had recovered
but J had missed. Their IDs are 134900101, 134900110, 134900114, 134900121,
134900124, 134900125, 134900133, 134900137, 134900138, 134900141, 134900144
and 134900158. T/J recovered only the incident among these thirteen, F
recovered the twelve sine-cosine cases, and W recovered three total. D
preserved the sixth pair; it did not reproduce F's displacement failure.

The separately enriched 32-case diagnostic exposes the other direction of
displacement. T/F/J each returned and proved 15 equations. In 15 cases the
second single was the only admitted ordinary start. D and W displaced it on
12 of those cases and returned/proved only 3 each. All twelve lost IDs were
136900242, 136900285, 136900372, 136900404, 136900446, 136900571,
136900573, 136900581, 136900635, 136900827, 136900908 and 136900944. This
is an intentionally enriched diagnostic, not a prevalence estimate, but it
violates the frozen requirement of zero D losses against T on that set.

The three primary cases from the earlier adaptive-retry investigation
(131900332, 131900430 and 131900440) are not members of this frozen 237-case
schedule. Their prior ARM64 evidence still records J proofs with retry
allowance/use 105/17, 117/117 and 81/19 respectively. This replay makes no
new D claim for those IDs. The earlier zero-remaining-budget case 131901113
also remains outside the present panel: prior ARM64 evidence verifies T
spent 1,024 attempts and J made no ninth call when the remaining budget was
zero.

## Retrospective opportunity and work estimate

The published `opportunity.py`, run against the retained 480-case and
128-case predecessor records plus this investigation's fixed fresh panel
and incident, reproduces the frozen JSON byte-for-byte. Its routed universe
is 786 distinct inputs (465 earlier routed, 128 translation, 192 fresh and
one incident; non-routed and duplicate controls do not enter that count).
The second single was admitted zero times and won zero times. This is a
retrospective routing count, not evidence that the term is never useful.

The separate deferred-slot `slack.py` replay also matches the published
calculation. On the 192 fresh records, a T-first schedule followed by a
fully funded eligible ninth start projects 6,051 extra attempts over T,
139,391 total. This is 1,434 more attempts than J's observed 137,957; 18
cases would exceed the 1,024 alternative-attempt cap, with a maximum of
1,152. This is a counterfactual arithmetic estimate from recorded trials,
not a live retry result, runtime estimate or evidence that a truncated fit
would succeed. In the 32 stress records the same T-first replay projects
1,206 extra attempts; three cases exceed 1,024 (maximum 1,112). A fully
funded ninth start therefore cannot be assumed to fit the frozen cap.

## Cross-architecture discrepancies

All 2,644 assessment score values matched the x86-64 archive exactly; the
crosscheck reported zero score differences, maximum difference zero, and
the same 499 restricted identities among 661 returned physical models. The
162 remaining returned models were disproved by interval counterexamples;
the 499 identity cases are unresolved by interval separation, as expected
for a falsifier. No wider exponential proof was added.

`compare.py` marks raw-log changes for every alternative call because
intermediate binary64 diagnostics differ in their printed low bits across
architectures. Comparing the implementation's structured signatures shows
no changes to pools, selected starts, caps, stop reasons, seeds, fitted or
reconstructed expressions, winners or selected return. The shared B work
count changed on four inputs only: 136900129 (1257 to 1255), 135900129
(1132 to 1135), 135900500 (1041 to 1045) and 135900117 (1210 to 1218).
These remained refusals and did not change scores or any alternative
trajectory. No invalid prediction occurred.

## Decision

The ARM64 portability criteria for completing and reproducing the fixed
panel pass. The experiment's frozen advancement criteria do not: the
enriched second-single set has twelve D losses versus T. Fresh results and
historical-control gains do not erase this explicit safety failure. The
result supports retaining a second-single opportunity or studying an
explicitly budgeted ninth-start policy on a newly preregistered disjoint
panel; it does not support promoting the D substitution as a safe policy.
