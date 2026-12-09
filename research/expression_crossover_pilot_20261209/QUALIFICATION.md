# Synthetic qualification

Base source: `9cba0d74a18eded7599e56dc99b18b286f50527b`.

## Structural contract

`genetik_strict_arithmetic` passes with the additional deterministic crossover
cases. It exercises both-legal, left-only, right-only, a neither-legal
one-proposal exhaustion, and a real one-member `GeneticAlgorithm` population
that publishes/scores only the single child occupying its last slot. The
default parity case compares equations, cached training scores, legacy
`VariationStatistics`, and the `mt19937` state between omitted and explicit
`retainSingleLegalCrossoverChild=false` settings at fixed work.
Attribution-on versus attribution-off full searches with the same seed also
match the selected equation, training score, loss/row work, candidate count,
stop reason, legacy variation counters, and final random-engine state.

The neither-legal fixture intentionally supplies candidates that do not meet
the grammar's constant-exponent restriction, then verifies that one failed
proposal returns both original parents and records one rejection/fallback. It
tests bounded exhaustion behavior directly; ordinary initialized populations
are grammar-valid.

## Runner, attribution, and scorer path

Disposable input: frozen `t01` train/held-out CSVs. The ordinary compiled
`genetik_regression_search` CLI ran pinned to CPU 0 with seed `202612101`,
population 64, 16,000 evaluation/loss caps, node/depth limits 31/6, the frozen
default grammar, and `--no-fit`. A paired synthetic qualification ran the
baseline with `--record-crossover-attribution` and the variant with both that
flag and `--single-legal-crossover-child`. Both used the same fixture, seed,
and limits. Each stopped normally at the internal training
loss threshold after one published generation, 128 candidate evaluations,
128 training-loss attempts, and 65,536 row attempts. The selected equation was
`(x0 - (x1 * (-2.0)))`; its training MSE was 0 and the CLI's post-selection
held-out report recorded MSE 0 over 2,048 rows. The runner emitted the final
equation before exit and the capture adapter wrote `candidate.json`. Both
attribution JSON lines parsed; each run recorded 31 crossover calls and 30
proposal attempts, all both-legal, with 31 inserted/scored children per
direction under the original counter meaning (offspring slots, including the
no-proposal clone). Those archived `left/right_inserted` and `left/right_scored`
values are historical and are not comparable to the corrected crossover-child
counters defined below. This easy fixture did not produce a one-sided event and
therefore does not test the scientific hypothesis.

The existing independent `verify_export.py` accepted that saved equation and
recomputed training MSE `5.258351222224022e-32` and held-out MSE
`6.065007670833878e-32` from the frozen CSVs. This is scorer-path qualification
on synthetic data. The earlier uninstrumented capture completed in 0.028
seconds wall (0.013 user CPU, 0.009 system CPU). The instrumented baseline and
variant completed in 0.026 and 0.025 seconds wall, with user/system CPU of
0.009/0.013 and 0.014/0.009 seconds, respectively. All ran under the proposed
45-second caps. Timed runs exited 0; these were internal threshold stops, not
externally forced timeouts. This qualifies normal final export, attribution
capture, and held-out scoring, but does not claim to qualify signal-driven
supervisor cleanup.

Durable stdout, stderr, candidate JSON, and timing outputs are retained under
`evidence/runner/` and `evidence/paired-{baseline,retain}/`; `EVIDENCE.SHA256`
pins those files alongside the generator and all fixtures. The 72 paired target searches remain unstarted pending
independent review and separate authorization.

## Rebased review qualification

The original CLI, export, and scorer qualification above remains tied to source
base `9cba0d74a18eded7599e56dc99b18b286f50527b`; its saved artifacts and
checksums were not regenerated or reattributed. After rebasing onto
`bd9a40f2926beca9bdf531c46b69bb601332889e`, the reviewed implementation and
focused qualification are at
`d61cabdb31d8f508d2889af7f14df5a3525d05d6`. The focused strict-arithmetic test
was rerun with a normal `GeneticAlgorithm` generation and an actual one-sided
legal proposal. The deterministic case uses parents `x0` and
`((x0 + x0) + (x0 + x0))`, training labels 1 for inputs 1, 2, and 3, seed 5,
one crossover proposal, and mutation rate 1. The retained left child is changed
by mutation to `(x0 - (x0 - 1.0))`; its scored MSE is 0, compared with the best
pre-generation parent MSE of 1.6666666666666667. The child is inserted at slot
0 and ranked at slot 1. The test verifies that the improvement count is 1 from
the tagged child's score; reading ranked slot 0 as the old implementation did
would miss the improvement.

The same test verifies that a child which is never inserted/scored in the
one-slot tail contributes no child score, and existing fixed-work parity checks
still compare equations, cached scores, candidate/loss/row work, stop results,
variation counters, and random-engine state with attribution off/on. Fitting is
disabled in the frozen pilot configuration. The transient candidate tag is
preserved through candidate replacement/fitting if callers enable preparation,
and is excluded from expression identity and checkpoint serialization.
Fixture hashes and the historical evidence manifest were verified on the
rebased tree; no synthetic CLI artifact was replaced and no target search ran.

## Rebased CLI, export, and scorer recheck

On implementation commit `d61cabdb31d8f508d2889af7f14df5a3525d05d6`, the ordinary
`genetik_regression_search` CLI was rebuilt
and run on frozen `t01` with seed `202612101`, CPU affinity 0, the frozen
population/work/structural limits, `--no-fit`, and both attribution policies.
Each arm completed normally at the internal training threshold after one
published generation (128 candidate evaluations, 128 loss attempts, 65,536
row attempts). Both emitted the same equation and a separately saved candidate
JSON with SHA-256
`eb76316af292434af70dfbdbce594d0af4e532921287f6220c17b755b17cdbd1`.
Independent training and held-out verification returned MSEs
`5.258351222224022e-32` and `6.065007670833878e-32` for each arm. The corrected
attribution record reports 31 calls, 30 triggered proposals, 30 both-legal
proposals, and 30 inserted/scored crossover children per direction; the fixture
still has no natural one-sided event.

Startup-inclusive search wall/CPU seconds were baseline `0.02036` / `0.01947`
and opt-in `0.02795` / `0.01987`, both below the frozen 45-second per-run caps.
The two independent CSV scoring calls per arm are reported separately in
`evidence/rebased-review/*/assessment.json`; their combined wall/CPU were
baseline `1.454` / `2.141` seconds and opt-in `1.524` / `2.218` seconds. These
are normal threshold-stop exports and scorer runs, not an externally forced
deadline termination. No pilot task/seed search was run.
