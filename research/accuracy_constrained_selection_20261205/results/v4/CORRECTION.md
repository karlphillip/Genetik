# Additive v4 exact-literal interval correction

This offline correction preserves v1–v3 protocols, packages, outputs, receipts,
assessments, and checksums. No target search or fit was run. The failed bounded
freeze, unavailable original assessor bytes, and unknown offline cost remain as
recorded in v3.

## Square shortcut rule

The interval evaluator uses the square shortcut only when both operand trees
have identical recursive source signatures. Numeric terminals in that
signature are represented by their exact decimal `Fraction`, not by the
rounded Python `ast.Constant.value`. All other multiplication uses ordinary
four-product interval multiplication. Thus binary64-equivalent Python AST
values do not incorrectly establish an exact square.

The new regression checks
`1 / ((1.0 * 1.0000000000000001) - (1.0000000000000001 * 1.0))`.
Its denominator is exactly zero under source-literal semantics, and the
reciprocal is classified `invalid_zero`. The two multiplication operands have
different exact source signatures even though their rounded Python AST
literal values coincide. The existing `h=2^-54` endpoint-hole regression and
strictly positive nearby control remain and pass.

## Archived reassessment

The revised assessor was rerun across all 160 candidates in the eight archived
sets, all 24 selector rows, and all eight paired outcomes. The saved v3
assessment remains the frozen comparison point. The corrected pass reports no
changed candidate eligibility, selected equation/availability, held-out score,
recovery decision, or paired outcome. The original source-divisor proof rule
continues to require a sound interval enclosure excluding zero or an exact
polynomial proof on the closed domain.

Run `python3 research/accuracy_constrained_selection_20261205/source/v4/verify_evidence_v4.py`
for the read-only verification. Its additive v4 checksum manifest is separate
from both the original and v3 manifests.
