# Fixed-work rational initializer refinement diagnostic

Base: `e5dd724e89623babe42398eeebf2db56c48e93a2` (post-#96 merge, fetched `origin/main`). No production code or defaults changed. The study uses only the two published #96 synthetic fixtures and their 31-row training / disjoint 32-row held-out grids. It excludes #95 target data.

## Result

The four **actual public `symbolicRegression` calls** all completed and consumed all 120 candidate evaluations. The rational provider offered and search admitted one model in every run. Search returned the offered model in all four cases; it improved neither training error nor held-out error. With `refineWithLM=false`, task A recovered to normalized RMSE `1.49e-16`. With `refineWithLM=true`, neither task recovered; the selected model had collapsed to a quadratic polynomial (denominator degree zero). Task B did not recover under either setting because its reference includes a sine term.

The frozen metric is held-out RMSE divided by `max(1, training-target RMS)`, with recovery at `<=1e-6`. Training-target RMS values were `0.9842055912` for A and `0.9453865480` for B, so the divisor was 1 for both. The scorer evaluated returned equations after each winner was frozen and did not refit them.

| Task / mode | Provider status / stop detail | Provider work | Offered degree (num/den) | Offered equation | Offered = winner? | Held-out NRMSE offered → winner | Search improved seed (train / held-out) | Recovered? | Search work: candidates / loss fits / LM objective, Jacobian, math ops | CPU: provider / whole executable | Bounded charge CPU (includes supervisor) |
|---|---|---:|---|---|---|---|---|---|---|---|---:|
| A / `refineWithLM=false` | `resource_limit` / `design operation allowance` | 3,689 | 2/1 | `(((0.80000000000000004 + ((-0.29999999999999971) * x0)) + (0.19999999999999976 * powi(x0,2))) / (1.0 + (0.25000000000000033 * x0)))` | yes | `1.49468349e-16 → 1.49468349e-16` | no / no | **yes** | 120 / 1,587 / 1,570, 711, 984,959 | 0.006627 / 0.486327 s | 3.493264 s |
| A / `refineWithLM=true` | `resource_limit` / `prediction evaluation allowance` | 3,800 | 2/0 | `(((0.79788122583526444 + ((-0.55452831148566029) * x0)) + (0.34459113020973392 * powi(x0,2))) / 1.0)` | yes | `0.0133714865 → 0.0133714865` | no / no | no | 120 / 2,269 / 2,246, 981, 1,337,526 | 0.003987 / 0.670661 s | 3.679082 s |
| B / `refineWithLM=false` | `resource_limit` / `design operation allowance` | 3,689 | 2/1 | `(((0.81887751022240785 + (0.44269105659474778 * x0)) + (0.06566810128195788 * powi(x0,2))) / (1.0 + (0.730462449749815 * x0)))` | yes | `0.0205032256 → 0.0205032256` | no / no | no | 120 / 1,337 / 1,314, 597, 699,934 | 0.007591 / 0.375585 s | 3.382452 s |
| B / `refineWithLM=true` | `resource_limit` / `prediction evaluation allowance` | 3,800 | 2/0 | `(((0.79788122583526444 + ((-0.30100243915924974) * x0)) + (0.34459113020973392 * powi(x0,2))) / 1.0)` | algebraically yes; winner omits `/1.0` | `0.0456046803 → 0.0456046803` | no / no | no | 120 / 1,609 / 1,583, 669, 858,125 | 0.004573 / 0.435559 s | 3.444582 s |

Every offered model was admitted. The fitted rational degree shown is after reduction; both `refineWithLM=true` offers are degree 2/0. Original source-divisor checks on closed `[-1,1]` found no zeros: minimum absolute divisor values were 0.75 (A/off), 1 (A/on), 0.2695375503 (B/off), and 1 (B/on). The full equations and independent assessment are in [`results/SCORECARD.md`](results/SCORECARD.md) and [`results/refinement-assessment.json`](results/refinement-assessment.json).

Search counters describe fitting during the public GA call, distinct from provider work. Candidate fitting had respectively 1,587, 2,269, 1,337, and 1,609 loss attempts, with LM counters shown above. The provider API exposes its status/detail and aggregate charged work, but not a per-family LM breakdown; the adapter captured those fields from the actual provider invocation rather than making another fit. The whole-executable CPU is process CPU; the separate bounded charge includes the supervisor allowance.

## First observed failure stage

For `refineWithLM=true`, both provider calls report `resource_limit: prediction evaluation allowance` at the full 3,800-unit cap. In `RationalFunctionRegression.hpp`, the LM-refined expression is materialized, then the cap check can return at the prediction-scoring guard before training SSE is computed and before the model is appended to the list of completed models ([guard and model insertion](../../genetik/RationalFunctionRegression.hpp)). The public provider's resource-limit path returns the best fully scored model retained so far ([provider selection](../../genetik/RationalSymbolicRegression.hpp)). The observed degree-2/0 offers are therefore the retained completed models, not the interrupted family. The public result does not expose the in-progress degree family, so this evidence cannot identify that exact family.

With refinement disabled, task A's selected degree-2/1 equation is already at numerical recovery despite the later `design operation allowance` stop. That status reflects the cap being reached while trying later families; the completed model remains available and is admitted. On task B, rational fitting alone cannot represent the sine component, and the 120-evaluation search did not improve the seed.

## Invocation accounting correction

The original study allowance was a lifetime cap of **four bounded process invocations**. The first v1 invocation (receipt preserved under `frozen/runs/task-A-refine_off/`) failed before calling either the provider or `symbolicRegression`: its adapter required compact JSON while the runner supplied valid pretty-printed JSON. It consumed one of those four invocations (return code 2; 3.004839 charged CPU seconds and 3.090920 charged wall seconds), but performed **zero fit and zero public searches**. The v1 protocol, ledger, stdout/stderr, and receipt are preserved.

After correcting the adapter, the four numerical results were produced by four successful searches under the new v2 program ID. Those results are verified exploratory diagnostics, but continuing with four v2 invocations after the charged v1 failure brought the total to **five bounded process invocations**, exceeding the original lifetime allowance by one. The v2 ledger records its four successful receipts; it does not erase or replace the charged v1 invocation. Both program IDs, ledgers, hashes, and receipts remain available, and the original allowance overrun is part of the evidence.

## Recommendation

Keep production defaults unchanged and do not enable refinement under this 3,800-unit cap based on these results. The first observed limitation is fitting work allocation: LM refinement uses the allowance before the candidate's training score is completed, leaving the initializer to offer a lower-degree previously completed model. A follow-up should investigate a bounded per-family work reserve or completion policy before changing defaults. The mixed rational-plus-sine task separately requires structural fitting/search beyond the rational initializer topology.

## Frozen artifacts and verification

- V1 protocol hash: `03410d7f1bf3d01553797614392793581262799b2ba907a8ce4bcbffc629a5be`.
- V2 protocol hash: `301d8308e2049c98b6281c47b7e34df7659af29bdf403d20ecc1e4b803d32f28`.
- V2 bounded runner verified four completed receipts; charged totals were 13.999380 CPU s and 14.323335 wall s.
- The full protocol, data, build source, archived executable hashes, outputs, receipts, and canonical ledger snapshots are retained in this directory. Rebuilding the corrected adapter from the recipe produced a byte-identical binary.
- `python3 research/rational_initializer_refinement_20261203/verify_evidence.py` checks the frozen evidence read-only. `python3 scripts/research_execution.py verify-program --protocol-dir research/rational_initializer_refinement_20261203/frozen-v2` verifies the bounded v2 receipts against the local canonical ledger.
