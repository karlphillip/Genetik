# Residual-guided additive proposal study

## Result

The opt-in proposal produced thousands of useful training-fit candidates, but
did not establish more complete generating-form recovery. Both arms had zero
held-out numerical recoveries. Each task had two paired lower-error winners per
arm, with no ties. One mixed-task residual winner contained the expected three
component signatures, but also had extra terms and was not exactly equivalent
to the target. This is a partial structural signature rather than recovery.
The measured proposal work cut candidate throughput almost in half. Keep the
option disabled by default; this screen does not justify promoting it as a
supported improvement.

The complete per-seed equations, numerical errors, structural and domain
labels, lineage, work, CPU, and elapsed-time scorecard is
[`SCORECARD.md`](SCORECARD.md).

## Frozen design

- Fresh task worktree from origin/main at `c1332905371cf28a375cd45fb65a851fba34e580`, which contains PR #104's merge.
- Noiseless task A: `0.6 + 1.1*x0/(1 + 0.2*x0) + 0.35*sin(2*x0 + 0.25)`; 41 training rows and 32 disjoint held-out rows.
- Noiseless task B: `0.45*x0*x1 + 0.6*sin(x0) + 0.25*x1^2`; 49 training rows and 64 disjoint held-out rows on the declared `[-1,1]^2` domain.
- Four paired seeds: `73020261`, `73020273`, `73020287`, `73020299`. The frozen balanced run order is in `plan/target-v1/run-matrix.json`.
- Both arms use ordinary initialization, the same arithmetic, `sin`, and integer-square grammar, coefficient bounds `[-8,8]`, population 32, two elites, node/depth/math-operation limits 63/8/16,384, 10,000,000 candidate and shared training-loss caps, one CPU, and a 20-second internal search stop inside a 30-second bounded run. Only the residual option differs; its proposal probability is 0.2.
- A proposal fits one scalar `c` for `f + c*g` with ordinary LM, bounds `[-8,8]`, at most 48 shared objective loss attempts per proposal, 64 iterations/objectives/Jacobians and 1,000,000 mathematical operations. Rank-aware selection and fallback are disabled. Fit loss and row work use the same search `TrainingObjective` and allowance.
- Primary numerical measure: held-out RMSE / `max(1, training-target RMS)`; recovery at `<= 1e-6`. Paired errors within absolute `1e-12` are ties.
- Algebraic equivalence is assessed on the complete equation using exact symbolic simplification after parsing literals as their displayed numeric values. A proof timeout or unsupported expression is `uncertain`. The pre-frozen family recognizer checks task A's affine-sine and nonconstant-rational components, and task B's interaction, `sin(x0)`, and `x1^2` components. That component recognizer does not prove there are no additional terms; full equation identity is reported separately.

The formulas are present only in the frozen input generator and independent
assessor. Search executables received training CSV paths only; held-out inputs
were read only after every winner had been captured. Inputs, source hashes,
protocol, run order, and settings are pinned in the frozen package and
`plan/target-v1/pre-target-admission.json`. The full program SHA-256 is
`7020c832d6f6f9d7aa851ebf33ac839b0d34783a6c67854711c77a857d3e8b57`.

## Synthetic qualification and accounting

The final unrelated synthetic qualification is retained at
`rehearsal/direct6/`. It ran two different synthetic tasks through both real
search arms, then through the bounded verifier, scorer, aggregator, and
re-verifier. All 8 invocations completed and the frozen package verified as
valid; its charged totals were 29.316449 CPU seconds and 31.480445 wall
seconds. Earlier disposable package-preparation attempts are retained too:
their receipt hashes and bounded charges are summarized in
`rehearsal/attempt-history.json`. The 41 prequalification invocations include
36 completed and 5 nonzero exits, charging 145.727795 CPU seconds and 154.956116
wall seconds. Their duplicate disposable packages were removed after the final
qualification passed. Those preparation issues were resolved before target
freeze.

All 16 target searches ran in frozen order through the bounded runner. Each
bounded receipt and child process completed, captured an equation, and returned
the frozen internal `cancelled` stop; there are no missing candidates or
incomplete pairs. The package verifier reports 16 reserved invocations, valid
status, 288.326371 charged CPU seconds and 372.672966 charged wall seconds.
Across target processes alone, process-tree CPU was 258.235165 seconds. The
held-out scoring and structural/domain review used the frozen winners and did
not refit.

For all runs, proposal loss attempts and fitting row attempts are emitted.
LM objective and Jacobian counts are also retained. Although each individual
LM fit obeyed the frozen 1,000,000 mathematical-operation cap, the adapter did
not export the aggregate LM mathematical-operation counter; that measurement is
unavailable and is not inferred. Candidate evaluations and shared objective
loss attempts remain reported separately.

The v1 independent-assessor output is preserved unchanged. An additive v2
domain review uses exact-rational interval arithmetic over binary64 literal
values and preserves original source divisors. It found two task B winners
with an observed zero, two uncertain cases, four task B winners with certified
nonzero divisor enclosures, and no source divisors in any task A winner. No
invalid expression was repaired by cancellation. The v2 output is
`evidence/v2/domain-and-structure.json`; the offline evidence verifier checks
the raw winner receipts, frozen input hashes, scores, pair decisions, and both
checksum manifests without writing files.

## Recommendation

Residual-guided fitting is a useful candidate generator: it completed 11,904
validated term fits, with 9,205 improving training loss, while charging
105,729 residual-fit loss attempts. Yet the final-error result was evenly
split (four residual-lower and four ordinary-lower pairs), numerical recovery
was zero in both arms, and complete structure recovery was not established.
Residual candidates also reduced total search candidate evaluations from
2,349,600 to 1,257,152 under the same time and work ceilings. Keep the feature
opt-in and disabled by default; a follow-up family-specific experiment would
need a predeclared test that can distinguish a full additive structure from a
partial component signature before the cost is justified.
