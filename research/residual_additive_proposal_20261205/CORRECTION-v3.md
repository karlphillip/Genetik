# Additive evidence correction v3

This offline correction uses the 16 frozen winner equations, saved target
formulas and previous assessments only. It adds no search, fit, target run, or
change to the frozen package. The original protocol, executable provenance,
receipts, scores, v1/v2 assessors and checksum files remain preserved.

## Pointwise distinction

The new assessor evaluates every saved equation with outward-rounded exact
rational interval arithmetic at `x0 = 1/2` for task A and
`(x0, x1) = (1/2, 1/2)` for task B. Numeric literals are interpreted as their
exact binary64 dyadic values. Addition, subtraction, multiplication, division,
and integer powers use 128-bit outward-rounded dyadic intervals. Sine uses a
256-term Maclaurin enclosure with the Lagrange remainder bound
`|x|^513 / 513!`; the input interval's radius is added using the 1-Lipschitz
bound for sine. All 16 candidate-minus-target intervals exclude zero. The
exact intervals and assessor output are in
[`evidence/v3/point-differences.json`](evidence/v3/point-differences.json).

This pointwise result is a simple witness that none of the 16 full equations
is identical to its task's generating formula. It is not a replacement for
the separate algebraic assessment or the held-out numerical scores:

- **Exact full-equation identity:** historical assessor: 0 proven identities,
  10 proven non-identities, 6 unresolved. The v3 point check independently
  proves a nonzero discrepancy for all 16 at the stated points; it does not
  resolve the six historical symbolic-proof timeouts.
- **Component recognition:** the historical recognizer reported a partial
  task B residual-arm signature for seed 73020299. That presence heuristic
  does not establish the absence of extra components or complete identity.
- **Held-out numerical recovery:** remains 0/8 in both arms at normalized
  RMSE `<= 1e-6`.

## Corrected divisor and lineage statements

Task A has no source divisors in five winners. Three winners contain seven
source-level division occurrences in total; v2 interval assessment certifies
all seven nonzero throughout `[-1,1]`. Their smallest reported minimum
absolute divisor enclosure is approximately `1.4981579220478984`. Thus all
eight task A winners are certified valid on the declared subdomain, but the
earlier statement that they had no source divisors was wrong.

The historical `lineage` / `Guided lineage` field is an **expression-text
heuristic** that propagates labels through text-keyed candidates. It is not a
trace of actual candidate ancestry. Actual winner ancestry is **unverified**;
the historical `yes` values must not be read as proof that the winning
candidate descended from a residual-guided proposal.

## Proposal funnel and outcome

The saved counters give this complete funnel across the eight residual-arm
runs:

| Stage | Count |
|---|---:|
| Residual proposal attempts | 235,894 |
| Grammar or expression-limit rejection counter events | 223,990 |
| Generated and completed fitted proposals | 11,904 |
| Of completed fits, invalid fit outcomes | 904 |
| Valid fitted outcomes | 11,000 |
| Valid fitted outcomes with lower training loss than the mutated parent | 9,205 |
| Valid fitted outcomes without a training-loss improvement | 1,795 |

The aggregate counters reconcile as `235,894 = 223,990 + 11,904`; the saved
schema does not distinguish whether a rejection counter was incremented before
or after fitting, so the table does not assign that timing. Invalid outcomes
are a subdivision of the 11,904 completed fit outcomes. These are intermediate
training-loss outcomes, not final-winner wins. The
paired held-out comparison remains four residual-lower and four ordinary-lower
pairs, with no ties or incomplete pairs. Numerical recovery remains zero for
both arms. Candidate throughput remains lower in the residual arm
(1,257,152 vs. 2,349,600 candidate evaluations), while residual fitting used
105,729 shared loss attempts.

The old scorecard and assessments remain byte-for-byte historical records.
[`SCORECARD-v3.md`](SCORECARD-v3.md) is the corrected human-readable summary.
The additive v3 verifier checks these point intervals against saved equations
and verifies that production API/header and prototype-only test/CI files match
the frozen base. The original read-only evidence verifier still checks the
frozen package and historical checksums.
