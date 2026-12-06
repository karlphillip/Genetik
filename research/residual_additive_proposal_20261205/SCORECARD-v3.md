# Corrected evidence scorecard v3

This additive scorecard supersedes earlier narrative statements about task A
divisors and proposal ancestry. It does not change any frozen winner, score,
paired label, or historical assessment.

## Frozen results unchanged

| Task | Residual-lower pairs | Ordinary-lower pairs | Ties | Incomplete | Numerical recovery ordinary / residual |
|---|---:|---:|---:|---:|---:|
| A | 2 | 2 | 0 | 0 | 0/4 / 0/4 |
| B | 2 | 2 | 0 | 0 | 0/4 / 0/4 |

The frozen exact-equivalence assessment remains 0 proven identities, 10 proven
non-identities, and 6 uncertain results. Historical component recognition is
reported separately and is not full-structure proof. Task B residual seed
73020299 has the one historical component-presence signature, but its full
equation has additional terms and exact identity was assessed false. The
pointwise interval check in `evidence/v3/point-differences.json` independently
shows a nonzero candidate-minus-target interval for every winner.

| Task | Seed | Arm | Approximate value at assessment point: winner minus target |
|---|---:|---|---:|
| A | 73020261 | ordinary | -0.002349813436897113 |
| A | 73020261 | residual | -0.004638771502626219 |
| A | 73020273 | ordinary | -0.001788326863163890 |
| A | 73020273 | residual | -0.000358701663590343 |
| A | 73020287 | ordinary | -0.002370088549972185 |
| A | 73020287 | residual | -0.005782550352336680 |
| A | 73020299 | ordinary | -0.001893289784217062 |
| A | 73020299 | residual | +0.000293563917817563 |
| B | 73020261 | ordinary | +0.014134244636218209 |
| B | 73020261 | residual | -0.019095042583097900 |
| B | 73020273 | ordinary | -0.009495267709388529 |
| B | 73020273 | residual | +0.002116043178660632 |
| B | 73020287 | ordinary | +0.000974821848072909 |
| B | 73020287 | residual | -0.020699058961264227 |
| B | 73020299 | ordinary | -0.056700694312831520 |
| B | 73020299 | residual | +0.002722975696602650 |

These decimal values are display approximations. The saved JSON records the
exact rational interval bounds used to prove each difference is nonzero.

## Corrected domain and provenance interpretation

Task A: 5/8 winners have no source division; 3/8 contain 7 source divisor
occurrences total. All seven have exact-rational interval enclosures excluding
zero on `[-1,1]`, with smallest minimum absolute enclosure about
`1.4981579220478984`. The earlier “no source divisors” summary is corrected.

Task B's saved v2 classification remains: four winner equations have all
source divisors certified nonzero, two contain an observed zero, and two are
uncertain. Source-domain validity is a separate outcome from finite held-out
error and structural recovery.

The historical lineage field is an expression-text heuristic. Actual winner
ancestry is unverified. No winner should be described as descended from a
residual proposal on the basis of that field.

## Full residual-proposal funnel

| Funnel stage | Count |
|---|---:|
| Attempts | 235,894 |
| Grammar / expression-limit rejection counter events | 223,990 |
| Generated and completed fit | 11,904 |
| Invalid fit outcomes (subset of completed fits) | 904 |
| Valid fitted outcomes | 11,000 |
| Valid fits with lower training loss than the mutated parent | 9,205 |
| Valid fits without lower training loss | 1,795 |

Lower training loss means an individual residual proposal improved on the
mutated parent used for that proposal. It does not mean the final search
winner improved. At the final-winner level, paired held-out error was evenly
split 4–4 and numerical recovery was 0/8 in both arms. Equal time ceilings
produced 1,257,152 residual-arm candidate evaluations versus 2,349,600 in
ordinary search; residual fitting charged 105,729 shared loss attempts.

The aggregate attempt counters reconcile as `235,894 = 223,990 + 11,904`.
The archived counters do not identify whether each grammar/limit rejection
occurred before or after a fit, so rejection timing is left unclassified.

Per-seed equations, original score values, fit work, elapsed time, and paired
decisions remain in the original [`SCORECARD.md`](SCORECARD.md).
