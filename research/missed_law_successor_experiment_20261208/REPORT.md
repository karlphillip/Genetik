# Successor experiment proposal: missed Feynman laws

**Status: draft proposal.** This report proposes a comparable six-slot follow-up for the two laws missed in the prior Genetik campaign. No live admission, target search, or live ledger write was performed. The source branch starts from Genetik `main` merge `5e3a87f5213a27b7e14a5b8ca9dd38c938aa7808`.

## Frozen campaign carried forward

The proposal retains the six original task/seed pairs, exact data splits, ordinary Genetik configuration, and scoring procedure from `research/missed_law_search_diagnosis_20261206/plan/PRETARGET_FREEZE.json` (SHA-256 `c445c5045576836c8334ab7e49c3946133d3c50bf4d9ec24eca2f4aba1bd10d6`). The existing splits are unchanged:

| Task | Training rows (SHA-256) | Held-out rows (SHA-256) |
|---|---|---|
| I.13.12 | 512 (`331ae70e57d60c7cceab85aa513cb5bdb3c0d977354ccf08e4394a1d122ed321`) | 2,048 (`5fee8d10a77558cb07c1ba567369c7aa62e1af80ad755def8271ec0cb9b421f6`) |
| I.12.11 | 512 (`761f4651782df6be33a305d406eaa4c18b8a9d2d3fa61a8704388451d44819eb`) | 2,048 (`46bf3cd4cca579214b99e937f0e7bbe8477d0475f32d932ab348f36b20328227`) |

Search sees only the 512 training rows. Inputs remain anonymous `x0`…`x4`; operator set `{+, −, ×, ÷, sin}`; population 128; max depth 8; max nodes 25; mutation 0.35; crossover 0.9; two elites; continuous literals in `[-8,8]`; and the original ordinary serial Levenberg–Marquardt fitting, generation, and selection settings. The held-out 2,048 rows remain sealed until each winner is frozen. Numerical recovery remains held-out normalized RMSE `≤ 1e-6`, with the original scale and source-divisor validity checks. Symbolic whole-law checks and component diagnosis retain the frozen assessment rules.

The exact order is:

| Slot | Task | Seed |
|---:|---|---:|
| 1 | I.13.12 | 202612061 |
| 2 | I.13.12 | 202612062 |
| 3 | I.13.12 | 202612063 |
| 4 | I.12.11 | 202612061 |
| 5 | I.12.11 | 202612062 |
| 6 | I.12.11 | 202612063 |

Every scheduled slot remains accounted for, including a timeout, missing export, or failure; retry policy is none. The complete machine-readable frozen protocol is `plan/SUCCESSOR_PROPOSAL.json`.

## Supervisor allowance and enforceable time limits

The archived revision-03 synthetic measurements compare the same trace-heavy workload under 3 and 8 seconds of supervisor CPU allowance. With 3 seconds, the supervisor hit `supervisor_cpu_limit` at 106.648 seconds; it had recorded 5,261 trace entries and 41 snapshots, but wrote no candidate. The failed run did not retain separate worker or supervisor CPU counters. With 8 seconds, it reached the adapter's 110-second graceful stop and completed in 110.429943 seconds: supervisor CPU was 3.610160 seconds, worker/target CPU was 73.875865 seconds, and 5,439 trace entries plus 42 snapshots accompanied a candidate export. Archived 1-second worker CPU and wall controls also terminated their burners. These data support an 8-second supervisor CPU reservation; they do not justify relaxing the outer elapsed-time fallback.

Each target call will have a 117-second worker CPU cap and an 8-second supervisor CPU cap. The worker's 117-second elapsed deadline includes startup. The bounded supervisor keeps its separate 3-second hard-stop allowance, so outer elapsed time is capped at 120 seconds from launch. Supervisor CPU is a CPU budget, not an extra wall interval. The actual enforcement code and configuration pins are recorded in the proposal. No standalone startup duration is available; startup is charged inside the 117-second worker wall limit and the 120-second outer wall limit.

## Invocation and lifetime budget decision

The seven existing receipts are preserved: one failed preflight charged 3.270748 CPU-seconds and 3.457821400021203 wall-seconds, plus six supervisor terminations charged 120 CPU-seconds and 120 wall-seconds each. Their total is **723.270748 CPU-seconds and 723.4578214000212 wall-seconds across seven invocations**. Individual failed-slot worker/supervisor CPU splits remain unavailable. Receipt hashes are listed in the proposal JSON.

The previous lifetime cap is 13 invocations, leaving six. The requested campaign needs nine additional invocations: six searches, campaign verifier, campaign scorer, and aggregator. Therefore it cannot be admitted under the current cap. The draft requests an explicit one-time amendment from **13 to 16 lifetime invocations**. The three unused slots in that cap do not grant any additional target search.

| New work | Worker CPU cap | Supervisor CPU allowance | CPU budget | Outer wall cap |
|---|---:|---:|---:|---:|
| Six searches | 6 × 117 = 702 | 6 × 8 = 48 | 750 | 6 × 120 = 720 |
| Verifier | 60 | 8 | 68 | 90 + 3 = 93 |
| Scorer | 117 | 8 | 125 | 180 + 3 = 183 |
| Aggregator | 20 | 8 | 28 | 30 + 3 = 33 |
| **New campaign total** | **899** | **72** | **971** | **1,029** |

With the original lifetime CPU and wall caps still at 1,800 each, the existing receipts plus the proposed new caps would total **1,694.270748 CPU-seconds** and **1,752.4578214000212 wall-seconds**, leaving **105.729252 CPU-seconds** and **47.5421785999788 wall-seconds** of headroom. The requested nine-slot continuation plus the seven prior receipts consumes all 16 lifetime invocations; none remain after it. The three-slot increase from 13 to 16 is allocated to the verifier, scorer, and aggregator after the six frozen searches. The current gate would require an independently reviewed append-only amendment binding all seven completed receipts, and an implementation that admits exactly the six frozen search slots and three scoring stages. This PR does not change or write the live ledger.

## One bounded representative synthetic case

Before running it, the synthetic fixture and execution configuration were frozen in `plan/SYNTHETIC_FREEZE.json`. The fixture is independent, nonconstant, five-input synthetic data with 512 training rows and a disjoint 256-row synthetic assessment set. The actual qualified adapter was reused at SHA-256 `66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f`. The run used one core, the proposed 117-second worker CPU and wall caps, 8-second supervisor CPU allowance, and 120-second outer wall limit.

The single search reached the adapter's 110-second graceful stop (`search_stop=cancelled` is the adapter's stop label), and the bounded runner returned `completed`. It wrote its own candidate export, 7,036 trace rows (zero dropped), and 54 snapshots. The candidate's training MSE was 0.4158095154. Its independent synthetic assessment MSE was 0.7440436637 and normalized RMSE was 0.6183553582, correctly failing the `1e-6` recovery threshold. The test demonstrates the execution and evidence path, not model quality on either target law.

| Stage | Result | Worker/target CPU | Supervisor CPU (reported lower bound) | Total invocation wall |
|---|---|---:|---:|---:|
| Runner/search | completed, graceful stop | 96.417017 s | 5.886273 s | 110.390327 s |
| Campaign verifier | completed | 0.187697 s | 0.136105 s | 0.425715 s |
| Campaign scorer | completed | 0.153140 s | 0.123203 s | 0.365095 s |
| Campaign aggregator | completed | 0.109499 s | 0.123596 s | 0.323571 s |

The runner candidate export SHA-256 is `1a6bf70895f7cafaa25e9651061e1682e7fcee140d7188b6a35dde8d0a15dc69`; the trace SHA-256 is `166e95a0b31abb11fcd04ce19d1ff7664bfdb2af263a31c2ec498b033a6a5c95`; snapshots SHA-256 is `ebbab6ca52aa795e5dc4a39fa9db2c68c25cbac3ec0563b261a54cea7e507fca`. Verifier, score, aggregate, and all input/output hashes are in the copied, byte-preserving evidence bundle under `outputs/synthetic-case-01/`; a copy of the exact output bundle is also retained at `/home/karlphillip/workspaces/primeResearcher/Genetik-data/research-runs/genetik-successor-experiment-20261208/synthetic-case-01`.

The first orchestration attempt stopped after the search because its wrapper expected an `adapter_status` field that the campaign runner export does not include. The bounded runner receipt and candidate were intact and showed a completed run. The saved candidate was then passed through the verifier, scorer, and aggregator using separate bounded calls; each returned completed. A serializer issue after the verifier first wrote its receipt was also retained, and the final post-processing pass wrote separately named `r02` outputs. No second search was performed. The final result JSON records this recovery explicitly. This wrapper correction is part of the evidence revision and does not change the frozen target configuration.

The four prior synthetic qualification checks are reused, not repeated: the actual CLI with separate config/CSV paths; 128-evaluation trace-on/off parity; the real adapter export through runner/verifier/scorer/aggregator with independent prediction and MSE recomputation; and same-run snapshot recovery after forced timeout. Their saved digests are recorded in the proposal. The forced-timeout final CPU/evaluation counters remain unavailable.

## Review boundary

The requested draft PR contains the six-slot frozen protocol, charge and cap arithmetic, archived supervisor rationale, and a complete synthetic execution record. It does not admit the successor, run target data, alter production defaults, or consume target invocation slots. Live admission and all six target executions remain pending independent review of the invocation amendment and append-only gate.
