# Source-divisor witness correction

This addendum corrects the selected-coordinate witness verifier in the frozen #88 report. It is an offline reassessment of the two saved witnesses only. No fit, search, or target execution was performed. The original assessor source and output remain byte-for-byte unchanged and retain their original SHA-256 values; they are historical output. The original divisor-validity booleans must not be read as having established the witness-domain property.

## Corrected rule

Parameterize the complete saved source tree once, numbering all signed literal occurrences in full-expression traversal order. Capture every divisor AST node during that traversal. Apply the complete witness assignment to the full tree and to every captured, original divisor. Fixed rank-aware literals are represented by exact rational values of their starting binary64 numbers. Require each substituted source divisor to be defined and nonzero throughout closed `[-1,1]`. Simplifying the final quotient or canceling common factors does not remove any source-level division restriction. The complete witness must also satisfy the coefficient bounds and exact identity check.

The new assessor is `assess_source_divisors.py`; its SHA-256 is recorded in `assessment.json`. The corrected output is separate from the historical output. The independent regression checker confirms the historical assessor and output hashes remain the original values.

## Reassessment of frozen witnesses

| Fit arm | Substituted original source divisor | Minimum absolute divisor value on closed `[-1,1]` | Bounds and identity | Domain decision |
|---|---|---:|---|---|
| Ordinary LM witness | `x + 4` | `3` | all coefficients in `[-8,8]`; exact identity with `(3-2*x)/(4+x)` | valid |
| Always-rank-aware LM witness | `x + 4` | `3` | all coefficients in `[-8,8]`; fixed literals match their exact starting binary64 values; exact identity | valid |

The fit outputs, held-out scores, and recovery decisions are unchanged. This correction confirms the retrospective representability certificates while preserving the original division restrictions. It does not show either optimizer traversed to the witness.

## Cancellation regressions

Both proposed witnesses simplify `(x-a)/(x-b)` to `1` wherever defined. The checker inspects the unsimplified source divisor `x-b`:

| Starting `a,b` | Proposed `a,b` | Substituted source divisor | Minimum absolute value | Decision |
|---|---|---|---:|---|
| `(2,2)` | `(0,0)` | `x` | `0` | reject: source denominator vanishes at `x=0` |
| `(0,0)` | `(2,2)` | `x - 2` | `1` | accept: source denominator has no zero on the interval |

The original records, package receipts, ledger, assessor bytes, and existing checksum manifest are preserved. `verify_correction.py` runs the corrected assessment and checks both regressions as well as the unchanged historical hashes.
