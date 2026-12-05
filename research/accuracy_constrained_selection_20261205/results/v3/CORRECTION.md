# Additive v3 assessor correction

## Scope and unchanged frozen record

This is an offline reassessment of the eight already captured candidate sets. It launches no search and performs no fit. The v1/v2 protocols, archived candidate stdout, historical assessments, receipts, failed bounded freeze receipt, and original evidence manifest are retained unchanged. The original freeze stage failed with `NameError: select is not defined`; the historical pinned assessor bytes remain unavailable. Cost for the later offline rescoring remains unknown.

## Source-divisor proof rule

`valid_proven` now requires either (a) a sound enclosure of the original source-level divisor that excludes zero, or (b) an exact polynomial proof on the closed interval. Numeric tokens are read from their original decimal source text as exact rationals, so interval arithmetic uses exact rational endpoints. `sin` uses the sound range `[-1,1]`. Division produces an enclosure only when the divisor interval excludes zero. If an enclosure includes zero, exact polynomial root counting is allowed only when the original divisor syntax is polynomial; simplification cannot erase nested division or transcendental source restrictions. Original divisor ASTs and source text are retained before symbolic cancellation. An undecidable case remains `uncertain`.

The requested adversarial divisor uses `h=2^-54` and the exact finite decimal for `1-h`: `((x+1)+((0.999999999999999944488848768742172978818416595458984375)-1))+0.000000000000000055511151231257827021181583404541015625`.

It simplifies mathematically to `x+1`, so its value at `x=-1` is exactly zero and its reciprocal is rejected (`invalid_zero`, root `-1`). The nearby positive control adds one further `h`; it is proven positive on `[-1,1]` with minimum `h=5.551115123125783e-17`.

## Reassessment of frozen candidate sets

The corrected assessor evaluated all **160 distinct archived candidates** from the eight frozen sets and then reran training-only selection and held-out scoring. There were **zero eligibility changes**, **zero selected equation or availability changes**, and **zero paired outcome changes**. The equation text, held-out scores, and recovery decisions are unchanged. Twenty-four candidate records now display the original decimal source text for at least one divisor rather than the historical assessor's `ast.unparse` rendering; this is a source-label precision correction, not an eligibility change.

| Task | Lowest-loss recovery | Strict-selector recovery | Strict smaller and recovered | Missing strict qualifier |
|---|---:|---:|---:|---:|
| A | 4/4 | 4/4 | 4/4 | 0 |
| B | 4/4 | 3/4 | 1/4 | 1 |

Across all eight pairs, the strict selector returned fewer nodes and retained held-out recovery in **5/8** pairs. Two other available B pairs tied size and retained recovery. B/202612714 had no strict qualifier. Full candidate-by-candidate classifications, selectors, recomputed scores, and pair decisions are in this directory's JSON files.

The earlier failed bounded freeze, unavailable original pinned assessor, and unknown offline-stage charges remain explicit limitations. These retrospective results do not alter the prospective execution record.

## Snapshot callback stop contract

The public `generationSnapshot` comment now specifies that returning `true` requests cancellation at that committed boundary. The callback observes the initialized population at generation zero; a request there returns the initialized incumbent with zero attempted/published generations, the configured population's candidate evaluations, and `SearchStop::Cancelled`. A deterministic request at committed generation two returns that snapshot's incumbent with two attempted and published generations, three populations' candidate evaluations, and the same stop reason. The pre-existing observation-only parity test remains in place and still checks identical winner, score, work, and RNG state when the callback always returns false.

Focused checks:

- `build/release/tests/genetik_symbolic_tests` — passed.
- `python3 research/accuracy_constrained_selection_20261205/source/test_assess_select_sound_domain.py` — passed for the zero-at-endpoint case and nearby positive control.
- `python3 research/accuracy_constrained_selection_20261205/source/verify_evidence_v3.py` — verifies both the unchanged historical manifest and the additive v3 manifest, all 160 candidate assessments, 24 selected score rows, and eight paired outcomes.

The initial broad `ctest -R symbolic` invocation selected five other tests whose executables had not been built in the target-only build; those entries were `Not Run`. The built symbolic regression executable itself ran successfully as noted above.
