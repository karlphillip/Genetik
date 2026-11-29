# Rank-aware fallback on clean `trig_sine`: admission failure

## Decision result

The paired target comparison did not run. The frozen bounded program's first
synthetic preflight runner was stopped by the isolated supervisor CPU limit
before it wrote candidate output. Its one-shot `preflight-runner` slot is
consumed, so the preflight cannot be completed under this frozen program. No
target training file was passed to Genetik, no target search was reserved, and
no target held-out score was calculated. Do not interpret this as a fallback
win, loss, or tie.

The worktree started from fetched `origin/main` at
`62de223c5366c9070454f774e31ba8b60020cd66`, containing PR #81 merge
`62de223c5366c9070454f774e31ba8b60020cd66`. The tree and `Genetik-data/`
were left untouched outside the task worktree.

## Frozen comparison

The frozen plan compared the public serial `symbolicRegression` entry point,
with ordinary LM in both arms. The only configured algorithm difference was
`rankAwareFallback=false` versus `true`. Each paired seed was to use the same
executable, data, grammar, initialization, fitting cadence and allowances;
the first arm alternated across the six seeds.

| Setting | Frozen value |
|---|---|
| Task | D7 clean `trig_sine`; target `2*sin(1.5*x+0.3)` |
| Training | `docs/d7/data/trig_sine-train-clean.csv`; SHA-256 `f1a555b6c5bd32fd872dbcfc1b434359b1633f27cac0572f52432a4b5d67366e` |
| Held out | `docs/d7/data/trig_sine-test.csv`; SHA-256 `7c1c2bdd458a45c9109ab2c8fe3b7710b6c2e32adbc0c2f953992440c8a87259` |
| D7 manifest | SHA-256 `b0770197be2162108720b45d43eaa1ace727d48879e601cca779e71be2822790` |
| Seeds | 93001–93006 in both arms; ordinary first on odd pair indices, fallback first on even pair indices |
| Search | Population 128; operators `+ - * / sin exp log`; initial/mutation depth 8; at most 25 nodes and depth 8; constants uniform in [-8, 8] |
| Fitter | Single-start LM; [-8, 8]; 64 loss attempts; 64 iterations, objective evaluations and Jacobian evaluations; 1,000,000 mathematical operations; rank tolerance 1e-10 |
| Per-run ceilings | One pinned CPU (CPU 0); outer wall 120 s; internal stop at 114 s to leave capture time; address space 512 MiB (the inherited hard limit) |
| Recovery | D7 clean RMSE threshold: `1e-6 * max(1, noiseless training target RMS)`; normalized RMSE uses the held-out noiseless target RMS |

The D7 historical default used coordinate fitting. This comparison froze LM
for both arms because the experimental variable is the fallback policy; this
is not a rerun of the historical D7 rows. The closed affine/quadratic fallback
study remains a separate historical record, and its disclosed seed-91001
pre-admission run is not part of this comparison.

## Admission and exact stop

Before freezing, disposable nonconstant synthetic data exercised the compiled
adapter and bounded supervisor, including internal-deadline capture. A
synthetic runner/verifier/scorer/aggregator regression passed: it independently
recomputed training loss, scored both equations on held-out synthetic rows,
reported one known pair (0 gains, 1 tie, 0 losses), and rejected swapped arm
labels, duplicate candidates and a missing arm. The executable and scripts are
identified by the hashes in `evidence/frozen-program/program.json`.

The frozen protocol is `d7-sine-rank-fallback-20261129-v1`, SHA-256
`db69172e265b4145dfae9cf0509ae4ca2c24279b2a4000b68585dd1432891c58`, under
the existing canonical ledger
`d7-sine-rank-fallback-20261129`. It allowed 20 one-shot invocations, 1,800
lifetime CPU seconds and 1,800 lifetime wall seconds. Its run-level limits
were 120 CPU/wall seconds and 512 MiB. The frozen phase plan assigned four
synthetic preflight stages, 12 target searches, then verification, scoring,
aggregation and a final verification.

The first invocation was the synthetic `preflight-runner`, started only through
`research_execution.py run-program`. Its receipt records:

* status `supervisor_cpu_limit`, return code `-24` (SIGXCPU), no stdout and no
  candidate output;
* worker process-tree CPU 3.017481 s and wall 4.934252 s;
* ledger charge 23 CPU seconds and 23 wall seconds (the failed 20-second
  preflight allowance plus the gate's 3-second supervisor envelope);
* one reserved/completed invocation, no pending reservation, and qualification
  still `preflight_pending`.

The governing local cap is in `scripts/bounded_process.py`:
`_enable_child_subreaper()` sets the isolated supervisor's `RLIMIT_CPU` soft
limit to 3 seconds. The package preflight stage exceeded that cap before the
runner returned. The frozen one-shot run ID cannot be retried.

There is also a frozen preflight binding defect. The package qualification
expects synthetic bindings `synthetic-affine-*` and `synthetic-quadratic-*`,
but the pinned scientific preflight spec lists `preflight-trig_sine-*` and
`preflight-synthetic_control_b-*`. Further, the package pins the v8 spec
(SHA-256 `ca470502bef4c0338e5f00c927682dd6f077670b2291f4b2a0ed870f2460cc2a`)
with the v7 receipt, whose recorded spec SHA is
`7aace31ff109de0a54125a191ff6ccf947639cdbf5af224fba0c92830fdf494d`. Thus
qualification would fail even if the runner stage had completed. The frozen
package cannot be changed or retried under the existing ledger; no new ledger
or replacement campaign was created.

## Target rows

All 12 authorized target slots remain unstarted. Since no model exists, the
equation, losses, recovery, family classification, work and runtime fields are
unavailable, rather than zero or a timeout. No paired outcome is available.

| Seed | First arm | Ordinary LM | LM + fallback | Paired result |
|---:|---|---|---|---|
| 93001 | ordinary LM | not launched | not launched | incomplete: neither target arm launched |
| 93002 | fallback | not launched | not launched | incomplete: neither target arm launched |
| 93003 | ordinary LM | not launched | not launched | incomplete: neither target arm launched |
| 93004 | fallback | not launched | not launched | incomplete: neither target arm launched |
| 93005 | ordinary LM | not launched | not launched | incomplete: neither target arm launched |
| 93006 | fallback | not launched | not launched | incomplete: neither target arm launched |

| Accounting | Count |
|---|---:|
| Authorized target searches | 12 |
| Target searches reserved/launched | 0 |
| Target candidate outputs | 0 |
| Target held-out scores | 0 |
| Complete target pairs | 0 |
| Consumed bounded invocations | 1 (synthetic preflight runner) |

## Reproduction and evidence

The adapter source is `research/rank_aware_fallback_d7_sine_20261129/run_genetik_fallback.cpp`.
It was built with GCC 13.3, C++20, `-O3 -DNDEBUG -fno-fast-math
-ffp-contract=off`, against the base headers. Frozen stage commands and run
bindings are in `evidence/frozen-program/program.json`; the exact failed
reservation, receipt and ledger snapshot are next to it. The scientific
preflight spec/receipt are also preserved byte-for-byte so their binding
mismatch remains inspectable.

Run the offline integrity check from the repository root:

```sh
python3 docs/d7/results/trig-sine-rank-fallback-20261129/verify_evidence.py
```

The synthetic bounded pipeline regression can be rerun with the pinned binary
available at `out/build/d7-fallback/run_genetik_fallback`:

```sh
PYTHONPATH=research/rank_aware_fallback_d7_sine_20261129 \
GENETIK_RANK_FALLBACK_BENCHMARK="$PWD/out/build/d7-fallback/run_genetik_fallback" \
python3 research/rank_aware_fallback_d7_sine_20261129/test_bounded_pipeline.py
```

No recommendation about fallback effectiveness follows from this unexecuted
target comparison. The first required engineering correction is to let the
isolated supervisor complete a small synthetic preflight without exceeding
its own CPU envelope, then freeze a package whose qualification spec and
receipt bind the exact same synthetic control matrix.
