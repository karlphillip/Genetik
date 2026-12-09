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
direction. This easy fixture did not produce a one-sided event and therefore
does not test the scientific hypothesis.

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
