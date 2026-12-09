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

The neither-legal fixture intentionally supplies candidates that do not meet
the grammar's constant-exponent restriction, then verifies that one failed
proposal returns both original parents and records one rejection/fallback. It
tests bounded exhaustion behavior directly; ordinary initialized populations
are grammar-valid.

## Runner and scorer path

Disposable input: frozen `t01` train/held-out CSVs. The ordinary compiled
`genetik_regression_search` CLI ran pinned to CPU 0 with seed `202612101`,
population 64, 16,000 evaluation/loss caps, node/depth limits 31/6, the frozen
default grammar, and `--no-fit`. It ended normally at the internal training
loss threshold after one published generation, 128 candidate evaluations,
128 training-loss attempts, and 65,536 row attempts. The selected equation was
`(x0 - (x1 * (-2.0)))`; its training MSE was 0 and the CLI's post-selection
held-out report recorded MSE 0 over 2,048 rows. The runner emitted the final
equation before exit and the capture adapter wrote `candidate.json`.

The existing independent `verify_export.py` accepted that saved equation and
recomputed training MSE `5.258351222224022e-32` and held-out MSE
`6.065007670833878e-32` from the frozen CSVs. This is scorer-path qualification
on synthetic data. Elapsed process time was 0.028 seconds, user CPU 0.013
seconds, system CPU 0.009 seconds, measured under the proposed 45-second caps.
The timed run exited 0; it was an internal threshold stop, not an externally
forced timeout. This qualifies normal final export and held-out scoring, but
does not claim to qualify signal-driven supervisor cleanup.

Durable stdout, stderr, candidate JSON, and timing outputs are retained under
`evidence/runner/`; `EVIDENCE.SHA256` pins those files alongside the generator
and all fixtures. The 72 paired target searches remain unstarted pending
independent review and separate authorization.
