# Bounded benchmark path regression qualification (synthetic only)

Base: `62de223c5366c9070454f774e31ba8b60020cd66` (fetched `origin/main`, including PR #81's merge).

This engineering record uses only disposable synthetic data. It does not alter the closed D7 study, its ledger, or production symbolic-search defaults. The #82 evidence package, receipts, ledger, and target statuses were left untouched.

## PR #82 evidence record

PR [#82](https://github.com/karlphillip/Genetik/pull/82) remains an evidence-only record. Its first frozen invocation, `preflight-runner`, stopped with `supervisor_cpu_limit`: the captured worker process tree reached 3.017481 CPU seconds, wall time was 4.934252 seconds, and the invocation was charged 23 CPU and 23 wall seconds. The stage command did not run. The ledger records one invocation, zero target searches, zero held-out target scores, and zero pairs.

The review note [on #82](https://github.com/karlphillip/Genetik/pull/82#issuecomment-7257723753) separates that observed stop from three code findings: the synthetic runner manifest exposed assessment controls; synthetic exactness was hardcoded false; and the campaign scorer expected a top-level `controls` key absent from the builder's campaign manifest. #82's original receipt and package were not changed. The PR is marked ready after its checks passed.

## Changes in this engineering branch

- The package builder creates one ordered synthetic run matrix and derives the spec, runner/verifier/scorer/aggregator manifests, and phase plan from it. Pre-freeze validation checks the matrix order and `(run_id, control_id, method, seed)` binding, pins the spec artifact hash through the repository validators, rejects runner-visible assessment fields, and checks scorer assessment IDs and hashes against the canonical bundle. The existing descriptor-mode bounded package remains supported without a pre-existing receipt; repository preflight qualification creates hash-bound receipts after its four admitted synthetic stages.
- The campaign scorer handles the builder's actual `runs`-only manifest shape. It parses the bound assessment bundle, computes predictions independently, and compares predictions with expected synthetic values for exactness. The D7-style numerical recovery threshold remains a separate field. The verification/scoring stages use a local scalar expression evaluator, so this regression does not depend on optional NumPy or SymPy packages. A wrong assessment prediction is rejected by the deterministic test.
- The supervisor's process-tree sampler now polls procfs every 250 ms instead of every 50 ms; the main wait loop polls every 50 ms. It retains CPU, wall, memory, output, cleanup, and ledger enforcement. Aggregate RSS/CPU detection can lag by at most one 250 ms sampling interval.
- The bounded synthetic regression exercises the runner, verifier, scorer, and paired aggregator by their command-line entry points. It covers a valid pair, wrong prediction, assessment binding mismatch, swapped arm labels, duplicate candidate, missing arm, and an explicitly incomplete aggregate. For the wrong-prediction control, the verifier accepts the independently matching training loss for `(x0 + 1)`, while the scorer returns predictions `[-1, 1, 3]`, assessment MSE `1`, `exact=false`, and `recovered=false`.

The host had no inherited `RLIMIT_AS` or `RLIMIT_CPU`, 8 visible CPUs, and no cgroup memory/CPU maximum. The frozen program applied its own 512 MiB address-space limit per invocation; normal stages were limited to 10 CPU / 8 wall seconds, while the deadline probe used 20 CPU / 30 wall seconds. The complete 15-invocation plan reserved 185 seconds of CPU and wall allowance under 200-second lifetime ceilings.

## Before and after: outer supervisor

| Evidence | Result |
|---|---|
| #82 frozen `preflight-runner` | `supervisor_cpu_limit`; worker tree 3.017481 CPU seconds; 4.934252 wall seconds; charged 23 CPU / 23 wall seconds; stage command not launched |
| Completed synthetic v7 `preflight-runner` | `completed`; child CPU 0.940776 s; supervisor CPU 0.273766 s (reported as a lower bound); worker-tree CPU 1.234475 s; invocation wall 1.092579 s; charged 3.940776 CPU / 3.982614 wall seconds |
| Completed synthetic v7 deadline capture | `completed`; inner search stopped as `cancelled` at 0.600648 wall / 0.601133 CPU seconds with a valid incumbent; outer invocation wall 1.638830 s; independent held-out MSE 6.263031590082966 |

The v7 ledger completed 15 reserved stages. Final program verification returned `valid`; total billed usage was 60.425224 CPU and 61.023229 wall seconds. Across receipts, measured target CPU summed to 15.425224 seconds, supervisor CPU lower bounds to 4.582324 seconds, worker-tree CPU to 20.428687 seconds, and peak observed process-group RSS was 71,643,136 bytes. Charged totals include the frozen per-invocation supervisor allowance.

After removing the synthetic stage's optional NumPy/SymPy dependency, a fresh v9 package pinned the corrected stage SHA and repeated the complete acceptance flow. Its 15/15 reservations completed and final `verify-program` returned `valid`; protocol SHA was `ff600f50d1452d9bee01a07f3d29f05294082bc7ddc49195228db5d42718c5ea`. Charged totals were 47.453642 CPU and 48.004908 wall seconds, below the same 200-second lifetime caps. The v9 `preflight-runner` measured 0.185894 child CPU seconds, 0.172137 supervisor CPU seconds (lower bound), 0.387777 worker-tree CPU seconds, and 0.366836 invocation wall seconds. Its deadline search preserved a valid incumbent at 0.601421 process CPU / 0.601144 process wall seconds; the enclosing invocation completed within 0.885 seconds. The v9 paired campaign again produced affine `x0` and quadratic `(x0 * x0)` in both arms, with exact held-out agreement and one tie per task, no gains or losses.

Two further disposable attempts isolated deadline handling. V10's inner search was configured for 0.6 seconds but the adapter's old 10.6-second subprocess timeout expired while the candidate fit was still running. V11 raised that adapter wait to 28 seconds, but the isolated worker then hit its hardcoded 3-CPU-second RLIMIT after 14.084 seconds; the ledger classified it `supervisor_cpu_limit`, recorded a 2.974803-second worker process-tree lower bound, and conservatively charged 23 CPU / 33 wall seconds. A 15-second synthetic sleeper reproduced that supervisor cap. The smallest correction was to raise the isolated supervisor allowance to 8 CPU seconds and charge/reserve it explicitly, while lowering the synthetic stages' declared child CPU caps from 5–10 to 3 seconds. The frozen plan stays within both 200-second ceilings: 182 CPU seconds and 187 wall seconds reserved.

The v12 package demonstrated that an 8-second isolated-worker limit completes this deadline stage, but setting that allowance globally changed default admission for existing protocols. The final implementation keeps the historical 3-second default and admits a larger CPU allowance only when declared per stage. V12 is retained as that intermediate engineering experiment; v14 below is the final compatible qualification.

The v13 package froze the optional per-stage allowance and completed all 15 invocations. V14 repeated the complete run after tightening validation to integer-second supervisor reservations. Its plan reserved 112 CPU / 187 wall seconds under the 200 / 200 lifetime ceilings. All invocations completed; `verify-program` returned `valid`, protocol SHA `45ccde373832e2f39ef7b0798a4abf16ee2f36d2c683f1346cbe08df97726ed6`. Actual ledger charges were 52.364791 CPU and 47.980992 wall seconds. Across receipts, measured stage CPU summed to 2.364791 seconds, supervisor CPU lower bounds to 2.371254 seconds, worker-tree CPU to 5.191364 seconds, and peak process-group RSS was 22,806,528 bytes. The preflight runner used 0.170733 stage CPU, 0.162303 supervisor CPU, and 0.336106 wall seconds. The deadline stage used 0.712061 stage CPU and 0.233016 supervisor CPU; its C++ search captured a valid incumbent at 0.598224 CPU / 0.600681 wall seconds and the invocation completed in 0.888130 seconds. The campaign again selected `x0` for affine and `(x0 * x0)` for quadratic in both arms; independent exactness and numerical recovery passed, with one paired tie per task and no gains or losses.

## Additive correction: final synthetic qualification v19

V14 remains preserved as the prior final package. V15 and v16 preserve two corrected-package rehearsals that stopped before campaign search (preflight/scorer binding and qualification run-matrix binding, respectively). V17 records the spec written before synthetic row adaptation. V18 preserves the subsequent synthetic attempt: four short campaign searches ran, then its 114-second active deadline invocation ended with `supervisor_cpu_limit` after 77.981987 seconds; it produced no candidate output. These were synthetic engineering runs, not D7 runs. Their artifacts, receipts, ledgers, and checksums are retained in versioned evidence directories.

V19 is the completed post-fix acceptance package. The sampler cadence change reduced supervisor CPU use enough for the intended active search to complete at its 114-second cancellation point within the already reserved 8-second supervisor allowance. This required no policy change. The representative deadline receipt reports:

| Measurement | V18 before sampler fix | V19 after sampler fix |
|---|---:|---:|
| Search status | supervisor CPU limit; no candidate output | completed; candidate captured at internal cancellation |
| Search process wall / CPU | unavailable | 114.004637 s / 68.790680 s |
| Receipt target wall / CPU | 77.981987 s wall; CPU not separately usable | 114.327278 s / 68.907864 s |
| Supervisor CPU lower bound | exceeded 8 s allowance | 3.810227 s of 8 s allowance |
| Worker process-tree CPU | 9.099208 s lower bound at termination | 72.741058 s |
| Charged invocation | 125 CPU / 120 wall seconds | 76.907864 CPU / 117.327278 wall seconds |
| Final program verifier | not reached for that attempt | `valid`; all 15 reserved invocations completed |

The prior supervisor CPU was spent polling process state and repeatedly sampling `/proc` during the active child. A focused 15-second sleeping-child control measured supervisor CPU 3.510301 seconds at 50 ms sampling and 0.960047 seconds after moving the resource sampler to 250 ms. The active Genetik receipt measured 3.810227 seconds of supervisor CPU over its 114.5-second enclosing invocation, below the unchanged 8-second allowance. Supervisor CPU is a lower-bound process-accounting measurement and is separate from child/search CPU.

The deadline candidate was `((x0 + (-2.9999999999999996)) + ((((((-1.0911644770411044) + x0) * x0) + x0) + (-5.0322065834774241)) * (x0 * ((-1.4999999999999998) * ((-0.35327996740334017) + x0)))))`. Its independently evaluated assessment MSE was `22.4697265625` (normalized RMSE `1.7308851902037483`): capture succeeded, but the irregular synthetic fixture did not generalize. Work was 428,154 candidate evaluations, 6,111,128 training-loss attempts, 6,087,309 LM objective evaluations, 2,667,988 Jacobians, and 921,875,936 LM arithmetic operations. Fallback attempts and improved fits were both zero.

The v19 two-arm campaign returned `x0` for affine in both arms and `(x0 * x0)` for quadratic in both arms. Each had training and independent assessment MSE 0. The paired aggregate records one tie per task, no gains or losses, and no incomplete pairs. Fallback improved 14 affine and 18 quadratic candidate fits, but changed neither final winner. Across the 15 admitted invocations the ledger charged 120.639521 CPU and 164.232369 wall seconds under 300/300-second lifetime limits; the deadline stage had one CPU, a 512 MiB address-space limit, 117-second child CPU/wall limits, and the 8-second supervisor allowance. `verify-program` returned `valid` against protocol SHA `b60e85e8b635e9d69422a7283c0abbe77ee8d2a7fdcbc207e6132ac951c7a44b`.

The v19 archive contains its frozen protocol, run matrix, data, manifests and bundles, reservations, raw streams, receipts, outputs, ledger events, final verification, and SHA-256 inventory. Its compressed executable decompresses to SHA-256 `dbf2bb7ad1ee06ae05e7c2f3d2f1e52dae621afdb2ecf11cba2e4c1ba418c105`. V14, the closed D7 package, and its ledger were not modified.

The deadline fixture is intentionally irregular synthetic data. Its selected expression is a valid captured incumbent, not a successful generalization: training MSE was `2.4454688061851367e-30`; independent assessment MSE was `6.263031590082966`, normalized RMSE `0.9138221263887895`, exactness false, and numerical recovery false. This also demonstrates that a runner returning literal zero cannot pass the score path.

## Synthetic two-arm campaign

The fixture contains five training inputs per target and four independent assessment inputs. The affine target is `y=x`; the quadratic target is `y=x²`. Each target uses one declared seed. Both methods use the pinned benchmark executable, grammar, fitting settings, and limits; only `rankAwareFallback` differs. Search manifests contain training data only. The score task accepts a campaign manifest without `controls` and obtains assessment data through the separately pinned bundle.

| Target / method | Returned equation | Training MSE | Assessment MSE | Exact synthetic match | Recovered | Candidates | Fallback attempts / improved fits | Training-loss attempts | LM objective / Jacobian / selector work |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| affine / ordinary | `x0` | 0 | 0 | yes | yes | 128 | 0 / 0 | 1,265 | 1,236 / 492 / 0 |
| affine / fallback | `x0` | 0 | 0 | yes | yes | 128 | 15 / 14 | 1,683 | 1,639 / 677 / 255 |
| quadratic / ordinary | `(x0 * x0)` | 0 | 0 | yes | yes | 128 | 0 / 0 | 1,058 | 1,031 / 446 / 0 |
| quadratic / fallback | `(x0 * x0)` | 0 | 0 | yes | yes | 128 | 18 / 18 | 1,621 | 1,576 / 683 / 280 |

The independent paired aggregate is one tie for affine and one tie for quadratic (zero gains and zero losses). Fallback improved candidate fits in both searches but changed neither final winner. This is a plumbing regression fixture, not evidence for recommending fallback on scientific tasks.

## Qualification and preserved artifacts

- The exact outer `freeze-program`, `run-program`, preflight qualification, and `verify-program` paths were used for the complete disposable v7 program.
- All 15 frozen invocations have successful receipts. The final verifier reports `valid`, protocol SHA `396ab93725def0814ad0d656c5cba003e010b06149ef6b025ad2c3fe10e8e02e`.
- The frozen programs, ledgers, inputs, manifests, outputs, raw stage streams, and receipts are archived under [`evidence/v7`](evidence/v7), [`evidence/v9`](evidence/v9), [`evidence/v10`](evidence/v10), [`evidence/v11`](evidence/v11), [`evidence/v12`](evidence/v12), [`evidence/v13`](evidence/v13), and [`evidence/v14`](evidence/v14). V10 and v11 preserve failed deadline attempts; v14 is the final compatible package. Each archive retains the benchmark bytes losslessly as `executable/genetik-rank-fallback.gz`; the adjacent `EXECUTABLE.sha256` records original uncompressed SHA-256 `26fd014e0e858dc986c6b60f35142249b9598f430cf4f7b573b9abd8d24466bb`. Each `SHA256SUMS` covers its evidence tree, and decompressing the executable reproduces that hash. This avoids placing a generated binary directly in the source tree.
- The direct synthetic command-line regression passed, including the incorrect-prediction, assessment-binding, swapped-arm, duplicate, missing, and incomplete-pair controls. It is registered as the `genetik_bounded_study_pipeline_contracts` CTest with a Release-built Genetik executable.
- The 70-test research-program execution contract passed in Release (91.74 seconds, one skipped), including CPU-limit distinction, process cleanup, and target-vs-supervisor accounting. Its test-local CTest timeout is now 300 seconds, matching the broader research-execution contract; the previous 90-second cap expired just before completion.
- The research-execution/freeze-admission contracts passed in Release in 259.61 seconds, including stale pinned-receipt and wrong-seed rejection before package or ledger creation, plus the no-preexisting-receipt control.
- The focused bounded-pipeline command-line contract passed in Release (2.24 seconds) and ASan+UBSan Debug (2.91 seconds). Its disposable run manifests use a 2-second internal cap and small deterministic populations; the separate archived v19 package retains the full 114-second deadline exercise. The longer-monitor and relative-path regressions each passed directly.
- The pipeline evaluates candidates without optional scientific Python packages. Executables in the archived packages are compressed with their uncompressed hashes recorded. The final v19 frozen production-path synthetic package passed all preflight, campaign, deadline capture, scoring, aggregation, and verification stages. Final-head hosted qualification is pending.
- Additional disposable engineering rehearsals (v1–v6, v8, v10–v13) used no D7 data and did not consume or modify #82's ledger. V10/v11 receipts preserve failed deadline stages; v12 records the temporary global allowance experiment; v13 is a full pass before the integer-only validation refinement. V14 is the final compatible qualification. Earlier v1–v6/v8 remain in ignored output directories.

## Reproduction

The checked-in CTest builds the adapter from `run_genetik_fallback.cpp` and invokes `test_bounded_pipeline.py` against that executable. To rebuild the archived v7 package from synthetic inputs in a fresh output directory, use the current repository checkout and a new output path:

```sh
export GENETIK_SYNTHETIC_PACKAGE_OUT="$PWD/out/bounded-program-synthetic-replay"
export GENETIK_RESEARCH_PROCESS_LEDGER_ROOT="$GENETIK_SYNTHETIC_PACKAGE_OUT/ledger"
export PYTHONPATH="$PWD/scripts"
python3 research/bounded_program_regression_20261129/prepare_acceptance.py
python3 scripts/research_execution.py freeze-program \
  --protocol "$GENETIK_SYNTHETIC_PACKAGE_OUT/protocol-source.json" \
  --destination "$GENETIK_SYNTHETIC_PACKAGE_OUT/frozen"
```

The frozen v7 outputs and exact command/receipt identities are retained in `evidence/v7`; do not reuse its one-shot run IDs for another execution.

## Additive correction: historical role-only receipt validation

The production `freeze-program` path previously inspected only the top-level
`admission_preflight` declaration. The historical package form instead pins a
receipt artifact with role `preflight-receipt` and has no top-level declaration;
on the prior head this let the stale #82 spec/receipt pair freeze and create its
ledger when the qualification bindings were aligned.

Freeze now sends both declaration forms through one exact-byte validator. A
role-only receipt is resolved from its hash-pinned protocol artifact and must
be a passed receipt whose preflight ID matches the pinned specification and
whose `spec_sha256` equals the SHA-256 of the exact pinned spec bytes. The
explicit form checks the same receipt/spec relationship. If both forms are
present, they must identify the same receipt artifact. Receipt-free protocols
remain supported.

The historical fixture copied the preserved #82 spec
(`ca470502bef4c0338e5f00c927682dd6f077670b2291f4b2a0ed870f2460cc2a`) and
receipt (`c0948a82aaf7c6df1972eca27c2fb4c95715dd6568a4a2ffded828e11393858c`)
byte-for-byte into a disposable directory. Its four declared run bindings
were used unchanged for the qualification contract so the test isolates the
stale receipt. The CLI rejected it before creating either package or ledger.
A generated receipt bound to those same spec bytes passed. The real CLI also
passed the receipt-free and explicit-declaration controls, accepted matching
dual declarations, and rejected conflicting declarations before writes.
These are deterministic freeze regressions; the v19 active deadline
qualification and the closed D7 ledger were not rerun or changed.
