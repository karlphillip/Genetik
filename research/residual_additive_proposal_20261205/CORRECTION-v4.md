# Additive point-certificate correction v4

This correction preserves v1-v3 unchanged and recomputes all point witnesses
from the 16 frozen winner equations. No search, fit, target execution, or
production change was made.

The v4 assessor retains rational arithmetic through all four endpoint
quotients, selects their exact extrema, and only then rounds outward to the
128-bit dyadic grid. Its sine enclosure uses 256 Taylor terms and the correct
Lagrange remainder `|x|^513 / 513!`, plus the input interval radius through the
1-Lipschitz bound. An independent regression encloses `sin(1/2)` between exact
rational consecutive alternating-series partial sums. The v3 remainder was
undersized and fails the exact upper-bound assertion.

Reassessment confirms all 16 candidate-minus-target intervals exclude zero.
The distinction is:

- Historical symbolic assessor: 10 proven non-identities and 6 unresolved.
- Combined evidence: all 16 winners demonstrably differ from their targets at
the specified point. This does not revise the historical symbolic labels.
- Component-family recognition remains a separate partial recognition
assessment and is not complete structural recovery.

The recomputed intervals and regression record are in
[`evidence/v4/point-differences.json`](evidence/v4/point-differences.json);
the corrected display table is [`SCORECARD-v4.md`](SCORECARD-v4.md). The frozen
protocol, equations, scores, receipts, and prior assessments remain intact.
