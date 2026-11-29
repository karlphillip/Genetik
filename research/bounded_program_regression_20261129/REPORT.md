# Bounded benchmark path regression qualification (synthetic only)

Base: `62de223c5366c9070454f774e31ba8b60020cd66` (fetched `origin/main`, including PR #81's merge).

This engineering record uses only disposable synthetic data. It does not alter the closed D7 study, its ledger, or production symbolic-search defaults. The #82 evidence package, receipts, ledger, and target statuses were left untouched.

## PR #82 evidence record

PR [#82](https://github.com/karlphillip/Genetik/pull/82) remains an evidence-only record. Its first frozen invocation, `preflight-runner`, stopped with `supervisor_cpu_limit`: the captured worker process tree reached 3.017481 CPU seconds, wall time was 4.934252 seconds, and the invocation was charged 23 CPU and 23 wall seconds. The stage command did not run. The ledger records one invocation, zero target searches, zero held-out target scores, and zero pairs.

The review note [on #82](https://github.com/karlphillip/Genetik/pull/82#issuecomment-7257723753) separates that observed stop from three code findings: the synthetic runner manifest exposed assessment controls; synthetic exactness was hardcoded false; and the campaign scorer expected a top-level `controls` key absent from the builder's campaign manifest. #82's original receipt and package were not changed. The PR is marked ready after its checks passed.

## Changes in this engineering branch

- The package builder creates one ordered synthetic run matrix and derives the spec, runner/verifier/scorer/aggregator manifests, and phase plan from it. Pre-freeze validation checks the matrix order and `(run_id, control_id, method, seed)` binding, pins the spec artifact hash through the repository validators, rejects runner-visible assessment fields, and checks scorer assessment IDs and hashes against the canonical bundle. The existing descriptor-mode bounded package remains supported without a pre-existing receipt; repository preflight qualification creates hash-bound receipts after its four admitted synthetic stages.
- The campaign scorer handles the builder's actual `runs`-only manifest shape. It parses the bound assessment bundle, computes predictions independently, and compares predictions with expected synthetic values for exactness. The D7-style numerical recovery threshold remains a separate field. A wrong assessment prediction is rejected by the deterministic test.
- The supervisor's process-tree sampler now polls procfs every 50 ms instead of every 5 ms. It retains the CPU, wall, memory, output, cleanup, and ledger mechanisms. The lower-frequency sampling bounds measurement lag to one 50 ms polling interval.
- The bounded synthetic regression exercises the runner, verifier, scorer, and paired aggregator by their command-line entry points. It covers a valid pair, wrong prediction, assessment binding mismatch, swapped arm labels, duplicate candidate, missing arm, and an explicitly incomplete aggregate. For the wrong-prediction control, the verifier accepts the independently matching training loss for `(x0 + 1)`, while the scorer returns predictions `[-1, 1, 3]`, assessment MSE `1`, `exact=false`, and `recovered=false`.

The host had no inherited `RLIMIT_AS` or `RLIMIT_CPU`, 8 visible CPUs, and no cgroup memory/CPU maximum. The frozen program applied its own 512 MiB address-space limit per invocation; normal stages were limited to 10 CPU / 8 wall seconds, while the deadline probe used 20 CPU / 30 wall seconds. The complete 15-invocation plan reserved 185 seconds of CPU and wall allowance under 200-second lifetime ceilings.

## Before and after: outer supervisor

| Evidence | Result |
|---|---|
| #82 frozen `preflight-runner` | `supervisor_cpu_limit`; worker tree 3.017481 CPU seconds; 4.934252 wall seconds; charged 23 CPU / 23 wall seconds; stage command not launched |
| Completed synthetic v7 `preflight-runner` | `completed`; child CPU 0.940776 s; supervisor CPU 0.273766 s (reported as a lower bound); worker-tree CPU 1.234475 s; invocation wall 1.092579 s; charged 3.940776 CPU / 3.982614 wall seconds |
| Completed synthetic v7 deadline capture | `completed`; inner search stopped as `cancelled` at 0.600648 wall / 0.601133 CPU seconds with a valid incumbent; outer invocation wall 1.638830 s; independent held-out MSE 6.263031590082966 |

The v7 ledger completed 15 reserved stages. Final program verification returned `valid`; total billed usage was 60.425224 CPU and 61.023229 wall seconds. Across receipts, measured target CPU summed to 15.425224 seconds, supervisor CPU lower bounds to 4.582324 seconds, worker-tree CPU to 20.428687 seconds, and peak observed process-group RSS was 71,643,136 bytes. Charged totals include the frozen per-invocation supervisor allowance.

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
- The frozen program, full ledger, inputs, manifests, outputs, raw stage streams, receipts, and benchmark executable are archived under [`evidence/v7`](evidence/v7). `SHA256SUMS` covers the committed evidence tree.
- The direct synthetic command-line regression passed, including the incorrect-prediction, assessment-binding, swapped-arm, duplicate, missing, and incomplete-pair controls. It is registered as the `genetik_bounded_study_pipeline_contracts` CTest with a Release-built Genetik executable.
- The 47 bounded-program execution tests passed (one skipped), including CPU-limit distinction, process cleanup, and target-vs-supervisor accounting.
- Additional failed disposable engineering rehearsals (v1–v6 and v8) remain in ignored `out/` directories with their separate ledgers. They used no D7 data and did not consume or modify #82's ledger. The successful v7 record is the qualifying acceptance package.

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
