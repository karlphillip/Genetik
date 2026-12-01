# Negative-start fixed-tree fitting diagnostic

## Scope and frozen plan

This retrospective diagnostic makes exactly one new target fit call on the saved task A / seed 96103 generation-zero tree. The base is merged `main` SHA `97d2d482d4900dddf56f43d8a2f904a6ff5fa6a7`, containing PR #88 merge `97d2d482d4900dddf56f43d8a2f904a6ff5fa6a7`. The target package was frozen before the target call as protocol SHA-256 `db1085343e3997a3148e43ac07360e1e0e16de1cf6da9fba32ceb0da8caa0a24`.

The input topology and all seven literal positions are preserved. The sole start change is node 17 (`g`), reflected from `+3.9645280381674475` to `-3.9645280381674475`; the other six literals, the original 15 training rows, `[-8,8]` coefficient bounds, rank tolerance `1e-10`, always-rank-aware mode, disabled fallback, 170-unit shared/per-fit cap, 170 loss-attempt cap, and LM caps (64 objective evaluations, Jacobians, and iterations; 1,000,000 mathematical operations) match #88. The witness coefficients were not used.

The bounded package rehearsed the actual adapter on the distinct synthetic equation `y=2*x+1` before the target call. The rehearsal passed in ordinary and rank-aware modes. The target output was frozen before the held-out rows were read. Both invocations completed, and `research_execution.py verify-program` returned `valid` for both receipts. The preserved process ledger charged 6.188091 CPU seconds and 6.323891 wall seconds including supervisor allowance.

## Results

The comparator is the frozen positive-start always-rank-aware result from #88. The negative-start run changed only its initial `g` sign and used the same selected-coordinate set. Both fits stopped at the evaluation limit and used all 170 shared-work units.

| Measure | Positive start (frozen #88 comparator) | Reflected negative start (new fit) |
|---|---:|---:|
| Selected literal nodes | `[1, 5, 12, 17]` | `[1, 5, 12, 17]` |
| Starting training MSE | 0.6714375814477503 | 4.169017305548031 |
| Final training MSE | 0.000021258008168631318 | 0.0004658967928008441 |
| Returned `g` | +2.6992236960807174 | -6.923924622893832 |
| Native / public stop | `evaluation_limit` / `evaluation_limit` | `evaluation_limit` / `evaluation_limit` |
| Selector work | 105 evaluations; 7,517 operations | 105 evaluations; 7,517 operations |
| LM work | 64 objective evaluations; 27 Jacobians; 27 iterations; 39,045 mathematical operations | 64 objective evaluations; 27 Jacobians; 27 iterations; 39,045 mathematical operations |
| Shared work | 170 / 170 | 170 / 170 |
| Target process CPU / wall | 0.090537 s / 0.159488 s | 0.093362 s / 0.161356 s |
| Held-out RMSE / `max(1, training-target RMS)` | 0.004814484299821334 | 0.020436836011398656 |
| Recovery at `1e-6` | no | no |
| Whole-domain validity on closed `[-1,1]` | yes | yes |
| Exact identity with `(3-2*x)/(4+x)` | no | no |

The new returned equation is:

```text
x0 - (((-0.46351471353285717 + x0) * (((5.8895605771711104 * 3.68437096941333) * 7.2971384348420685) + x0)) / (((2.090898672047889 * -6.5687571525847916) - x0) * -6.923924622893832))
```

The fit retained `g` as an adjustable coordinate. It remained negative and moved from `-3.9645280381674475` to `-6.923924622893832`. Exact rational interval checking of the original source divisor `g*(e*f-x)` gives `e*f = -13.734605607344613696`, with `min |e*f-x| = 12.734605607344613696` over `[-1,1]`; `g` is nonzero, so there is no pole on the closed interval. The exact lower bound and its checksum are in `outputs/offline-assessment.json`.

## Positive-start finite-difference check

Using the 15 saved training rows as exact decimal rationals, the positive comparator's starting `g` was perturbed by the configured initial step of 1 while the other six literals stayed fixed. The exact-rational starting MSE is `0.67143758144775030104`; it is `0.77892867043859719825` at `g+1` and `0.61421004400127121677` at `g-1`. The maximum absolute per-row prediction changes on that grid are `0.22304275603309966441` and `0.37351713385074092698`, respectively. Exact-fraction hashes are retained in the offline assessment. This is a finite-grid one-step check with the other literals fixed, not a global bound on optimizer behavior.

## Conclusion

The reflected start substantially improved its own training fit, from MSE 4.1690 to 0.0004659, but it did not recover the target and performed worse at this budget than the positive-start comparator: its final training MSE is about 21.9 times higher and held-out normalized RMSE about 4.25 times higher. It kept the reflected sign of `g` and spent the same selector and LM work. This single fixed-tree diagnostic does not establish a general advantage for either sign or justify changing production defaults.

## Reproduction and evidence

The saved source and exact inputs are in this directory. The fitted adapter binary SHA-256 is `97f7e9ca1e963626c50073afd527936d27efb7eb5963e0584e8cc335bed9c0f1`; runner SHA-256 is `a9143db2d1360ee53a6e63fc0dc2b08f62fc62ba554e39c3e44bbb1a858d3697`. The offline assessor source SHA-256 is `eb68768ac5d6ef7ed8297d6a90f29ddffb44dc31c2951861f059667f6d7d68ff`, and its result SHA-256 is `8ea2ce17f56db52c0da92fb038d34d70466bac038b6589fe8c00b8ab6eb90392`.

Run `python3 scripts/research_execution.py verify-program --protocol-dir research/negative_g_start_diagnostic_20261201/evidence/v1/plan/frozen-program` to verify the bounded receipts and ledger. Run `python3 research/negative_g_start_diagnostic_20261201/evidence/v1/source/offline_assess.py` to reproduce the post-freeze assessment. The frozen protocol, outputs, receipts, and copied process ledger are preserved under `plan/frozen-program/` and `ledger/`.
