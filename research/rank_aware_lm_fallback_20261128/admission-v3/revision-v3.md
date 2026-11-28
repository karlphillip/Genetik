# Admission v3 chronology correction

This record corrects the earlier statement that no target search had occurred.
After the revised synthetic rehearsal work, one direct Genetik benchmark call
was run on the affine training file with seed 91001 and ordinary LM, before a
bounded package was frozen or a canonical lifetime reservation existed. It
returned `((2.9999999999999978 + x0) + x0)`, training MSE
`4.2204058429324129e-30`, 50 candidates, 180 objective calls, 1,230 LM
arithmetic operations, zero fallback attempts, and approximately 0.0022
seconds CPU and wall time. No held-out data was passed to this command and no
held-out scoring was performed. The run is disclosed as an ad hoc training-only
execution, not as an admitted study outcome.

The corrected synthetic rehearsal itself passed: the actual C++ benchmark
executable was invoked by the training-only runner for all 32 synthetic
matrix entries, then the separate verifier, held-out scorer, and paired
aggregator completed. The receipt under this directory records the exact
protocol binding, executable and stage hashes, and outputs. The phase plan
requires 39 invocations and 4,797 seconds of aggregate CPU/wall allowance
including 3 seconds of supervisor allowance per invocation; it fits the
revised 40-invocation, 5,000-second ceilings. The per-run address-space ceiling
is 512 MiB, matching the authorized revision.

The target comparison was stopped before freeze. The prior direct target
search occurred before admission, violating the specified prospective order.
It cannot be counted as an admitted run, and running the remaining entries
would leave an incomplete, non-prospective comparison. Thus zero of the 32
planned searches were executed through an admitted package, one ad hoc
training-only target search occurred, no held-out target scoring occurred,
and no bounded-program package or lifetime reservation was created. The
original submission, refusal, and checksums remain untouched.

## Reproducibility checks

The v3 receipt's protocol binding is
`f4c740fb70355ffaf33b5f38a3f992868eb476ec36e390a96677e09b004b4877`, matching
`protocol_binding(protocol.json)`. The synthetic affine control used inputs
`[-2, 0, 2]`, and both actual search arms returned `x0` with predictions
`[-2, 0, 2]`. Returning literal zero would be rejected by the independent
training-loss verifier and held-out scorer.
