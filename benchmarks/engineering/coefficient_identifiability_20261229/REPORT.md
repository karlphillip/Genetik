# When an exact training match replaces the right equation

**Decision — the combined policy U fails the fixed advancement rule.**
It proved 28 previously missed continuous-coefficient identities, retained
every strict numerical hit and added one. But two replacements are
mathematically wrong. One displaced a provably correct incumbent. Both
matched all 128 training predictions bit for bit.

This x86-64 study is an exploratory reuse of the 256 fresh cases from
[the ninth-start investigation](https://github.com/karlphillip/Genetik/commit/b32cf3ec94bef77b3789f8ce1feb47e22462dcb8).
The corresponding [ARM64 replay](https://github.com/karlphillip/Genetik/commit/132d8f4504d8134b165226bf967894df1315fdec)
used the same panel. It supplies portability evidence only. No new
statistical sample, production code change or default change is implied.

## Where the proofs came from

[The plan](PLAN.md), training implementation, native evaluator and data
were fixed in `8860e08f1db681cac7984025edef8573b4f1d22d` before fitting.
The input included exactly one N record for every prior fresh ID. N had
returned 50 continuous fits and 145 grid fits. The remaining 61 refusals
stay in the denominators. Each worker received the archived expression
and its training rows. No structural search was repeated.

| Training-only policy | Continuous proofs / 64 | Grid proofs / 192 | Total proofs / 256 | Strict numerical hits / 256 | Proof wins / losses vs N |
|---|---:|---:|---:|---:|---:|
| N, archived winner | 0 | 144 | 144 | 193 | — |
| P, independent QR center | 1 | 144 | 145 | 193 | 1 / 0 |
| I, P with local coefficient search | 1 | 143 | 144 | 193 | 1 / 1 |
| A, I with multiplication regrouping | 10 | 143 | 153 | 193 | 10 / 1 |
| U, A plus a tied-magnitude search | 28 | 144 | 172 | 194 | 29 / 1 |

A proof means equality of the restricted real polynomials over nested
sin, cos and exp atoms after exact rational conversion of each parsed
binary64 literal. A separate SymPy expansion agreed on every evaluated
alternative. Strict accuracy requires finite predictions on all four
splits and MSE at most 1e-24 on training, interpolation and outside
separately. For U, 22 of 194 strict hits still had counterexamples.
Twelve of the original 144 proved N identities matched every bit on
all four splits. Real equality allows evaluation orders with different
roundoff.

For continuous coefficients, P and I each matched only one training
vector. A matched 11, of which 10 were identities. U retained all 10
and proved another 18. U made 29 replacements, abstained on four
ambiguous searches, found no match on 17 and inherited 14 refusals.
Of the 28 proved replacements, 26 matched all 667 recorded output bits.
The only new strict numerical hit was `137900115`. Two approximations
with extra terms, `137900707` and `137900611`, became exact after the
small-term removal and coefficient search. No ablation isolates pruning.

| Continuous family | Scheduled | N returned | N strict | A proved | U proved | U strict |
|---|---:|---:|---:|---:|---:|---:|
| Sine-cosine product | 24 | 23 | 22 | 0 | 9 | 23 |
| Nonlinear product | 12 | 9 | 8 | 3 | 8 | 8 |
| Cosine contrast | 4 | 4 | 4 | 0 | 4 | 4 |
| Solo | 4 | 4 | 4 | 3 | 3 | 4 |
| Mixed argument | 4 | 4 | 4 | 2 | 2 | 4 |
| Trig times | 4 | 4 | 4 | 2 | 2 | 4 |
| Biased product | 4 | 2 | 2 | 0 | 0 | 2 |
| Sine offset | 4 | 0 | 0 | 0 | 0 | 0 |
| Triple sine | 4 | 0 | 0 | 0 | 0 | 0 |
| Total | 64 | 50 | 48 | 10 | 28 | 49 |

## Two errors at the edge of the search

The grid total hides one gain (`137900144`) and one loss (`137900158`).
These are the two U errors, showing the coefficient multiplying x2 inside
cosine. Each wrong coefficient is the immediately smaller binary64
neighbor of the generating value.

| Case | Tied QR center | Selected | Generating | Matching training / interpolation / outside / boundary predictions |
|---|---:|---:|---:|---|
| 137900139, continuous | 0.7519048296508296 | 0.7519048296508298 | 0.7519048296508299 | 128 / 248 / 225 / 27 |
| 137900158, grid | 0.8749999999999997 | 0.8749999999999999 | 0.875 | 128 / 249 / 212 / 19 |

For each case, the unique match was two representable steps above
the tied center. The true coefficient was **three** steps above it,
just outside the radius. The independent search had no matching
vector. In that same selected multiplication order, moving the cosine
coefficient up one step restores real equality and matches all 667
outputs. Both alternatives are indistinguishable on the 128 training
rows. A wider window can expose ambiguity. It cannot tell which
alternative generated the data.

For `137900158` the original grid equation was correct, with a different
evaluation order and only 126 bitwise matches on training. The proposed
replacement reduced the observed training loss to zero while destroying
the identity. This is a concrete risk of optimizing prediction bits.

## Oracle checks after the decisions closed

The 64 continuous generating trees reproduced all training labels on
this host. These controls have access to truth and are excluded from
selection.

- Thirteen of 624 single-literal one-step perturbations on 12 laws left
  every training prediction unchanged. For edits coupling equal magnitudes,
  12 of 536 perturbations on 11 laws were invisible. These two sets overlap.
  All invisible perturbations had real-function counterexamples.
- Of 434 alternative product groupings preserving the real expression,
  426 changed at least one training prediction. Every one of the 63 laws
  with alternative groupings had a change. The 3,648 changed row occurrences
  include rows counted in more than one layout.
- Adding the fixed real offset 2^-80 to each true expression changed no
  training bits in any of the 64 cases. This deliberately extends the
  class of functions. It is separate from perturbing existing literals.

## Retrospective sensitivity check

After seeing the errors, I examined every one of the 130 U replacements
with Genetik's native parser and evaluator, moving one literal at a time
by one representable step in either direction. Of 1,264 perturbed
expressions, 23 matched every training bit across 18 cases. Interval
witnesses separate each such pair as real functions. Both U errors were
flagged. So were 16 correct replacements.

A **post-hoc** count that retains N on all 18 flagged cases gives 26
continuous proofs and 145 grid proofs, 171 in all, with no prior proof
or strict hit lost and no wrong replacement observed. It gives up two
new continuous proofs and restores one displaced grid proof. These
counts reuse the closed N and U outcomes. There was no second fit,
threshold change or change to the original decision. This sensitivity
test can miss coupled perturbations, more distant alternatives and
different structural forms. Passing it gives no identity guarantee.

## Runtime and evidence

The single training run took 70.149 process-tree CPU seconds and
70.175 elapsed seconds including child startup. Largest child RSS was
16,988 KiB. The highest parent-observed CPU increment around one child
was 1.245 seconds. Of 195 returned models, 13 already matched training
bits. There were 182 independent and 164 additional tied scans.
The largest scan used 269,495 row checks. The largest layout count was
18. These counts describe the exact-match screen, excluding QR work.

The original offline assessment took 5.20 elapsed seconds. The
independent saved-center audit took 14.00 seconds. It reconstructed
5,090,825 vector-layout trials, 8,469,404 row comparisons and all 311
matching trials across 346 scans. A separate offline replay reproduced
all decisions, scores, controls and witnesses. The 183 unique main
witness records all disprove equality. They include oracle controls
and unselected alternatives, and exclude the separate 23 sensitivity
witnesses. Twelve local Python checks, six interval tests, native Release
and ASan/UBSan disposable checks passed. Leak detection was disabled
for the sanitizer smoke. These tests cover the probe. No claim is made
about production performance or a complete project test run.

[Per-case results](evidence/cases.csv) · [Summary](evidence/summary.json) ·
[Sensitivity and witnesses](evidence/sensitivity.json) ·
[Training ledger](evidence/meta.json) · [Reproduction](README.md)

## Decision for Genetik

Keep the released search and coefficient reconstruction unchanged.
The current comparison fails its preservation and zero-wrong-replacement
requirements. The next engineering question is whether a conservative
ambiguity test can explicitly decline these cases while keeping useful
precision gains. First replay this failure on ARM64. Any new selection
policy needs its own fixed criteria and disjoint validation before
production consideration. No amount of training-bit agreement here
certifies a unique real equation.
