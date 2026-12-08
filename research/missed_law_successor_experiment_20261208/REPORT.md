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

Each target call will have a 117-second worker CPU cap and an 8-second supervisor CPU cap. The worker's 117-second elapsed deadline includes startup. The bounded supervisor keeps its separate 3-second hard-stop allowance, so 120 seconds from launch is the termination deadline that initiates cleanup. It is not a claim that cleanup takes no time. Supervisor CPU is a CPU budget, not an extra wall interval. Startup is charged inside the worker elapsed limit. The bounded-process observed CPU and wall charges include supervisor termination, descendant reaping, and final result handling; actual charges are measured from receipts and reconciled against the cumulative budget. Configured worker and supervisor amounts are reservations, not observed charges. No standalone startup duration is available.

## Invocation and lifetime budget decision

The seven existing receipts are preserved: one failed preflight charged 3.270748 CPU-seconds and 3.457821400021203 wall-seconds, plus six supervisor terminations charged 120 CPU-seconds and 120 wall-seconds each. Their total is **723.270748 CPU-seconds and 723.4578214000212 wall-seconds across seven invocations**. Individual failed-slot worker/supervisor CPU splits remain unavailable. Receipt hashes are listed in the proposal JSON.

The previous lifetime cap is 13 invocations, leaving six. The requested campaign needs nine additional invocations: six searches, campaign verifier, campaign scorer, and aggregator. Therefore it cannot be admitted under the current cap. The draft requests an explicit one-time amendment from **13 to 16 lifetime invocations**. The three unused slots in that cap do not grant any additional target search.

| New work | Worker CPU cap | Supervisor CPU allowance | CPU budget | Outer wall cap |
|---|---:|---:|---:|---:|
| Six searches | 6 × 117 = 702 | 6 × 8 = 48 | 750 reserved | 6 × 120 = 720 to termination deadline |
| Verifier | 60 | 8 | 68 reserved | 90 + 3 = 93 to termination deadline |
| Scorer | 117 | 8 | 125 reserved | 180 + 3 = 183 to termination deadline |
| Aggregator | 20 | 8 | 28 reserved | 30 + 3 = 33 to termination deadline |
| **New campaign total** | **899** | **72** | **971** | **1,029** |

With the original lifetime CPU and wall caps still at 1,800 each, the existing receipts plus the proposed new caps would total **1,694.270748 CPU-seconds** and **1,752.4578214000212 wall-seconds**, leaving **105.729252 CPU-seconds** and **47.5421785999788 wall-seconds** of headroom. The requested nine-slot continuation plus the seven prior receipts consumes all 16 lifetime invocations; none remain after it. The three-slot increase from 13 to 16 is allocated to the verifier, scorer, and aggregator after the six frozen searches. The successor admission gate binds the reviewed proposal, the predecessor protocol, the exact pinned predecessor event-chain head (`b48463e4850eae338ab4633ffcf667785a3bdab7c882d51d37529bed520b4fd4`), and each of the seven completed receipts to its run, stage, status, and charge. Its one-time amendment admits exactly the six frozen search slots followed by verifier, scorer, and aggregator. This PR does not change or write the live ledger.

## One bounded representative synthetic case

Before running it, the synthetic fixture and execution configuration were frozen in `plan/SYNTHETIC_FREEZE.json`. The fixture is nonconstant, five-input synthetic data with 512 training rows and a 256-row assessment set. The later overlap audit found 247 shared input tuples, corrected in the post-run assessment section below. The actual qualified adapter was reused at SHA-256 `66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f`. The run used one core, the proposed 117-second worker CPU and elapsed limits, 8-second supervisor CPU allowance, and a 120-second termination deadline.

The single search reached the adapter's 110-second graceful stop (`search_stop=cancelled` is the adapter's stop label), and the bounded runner returned `completed`. It wrote its own candidate export, 7,036 trace rows (zero dropped), and 54 snapshots. The candidate's training MSE was 0.4158095154. Its original synthetic assessment score, MSE 0.7440436637 and normalized RMSE 0.6183553582, is preserved as the historical result, but the original assessment fixture shared 247 of its 256 input tuples with training. The score is superseded for independent assessment by the post-run correction below. No search was repeated.

| Stage | Result | Worker/target CPU | Supervisor CPU (reported lower bound) | Total invocation wall |
|---|---|---:|---:|---:|
| Runner/search | completed, graceful stop | 96.417017 s | 5.886273 s | 110.390327 s |
| Campaign verifier | completed | 0.187697 s | 0.136105 s | 0.425715 s |
| Campaign scorer | completed | 0.153140 s | 0.123203 s | 0.365095 s |
| Campaign aggregator | completed | 0.109499 s | 0.123596 s | 0.323571 s |

The runner candidate export SHA-256 is `1a6bf70895f7cafaa25e9651061e1682e7fcee140d7188b6a35dde8d0a15dc69`; the trace SHA-256 is `166e95a0b31abb11fcd04ce19d1ff7664bfdb2af263a31c2ec498b033a6a5c95`; snapshots SHA-256 is `ebbab6ca52aa795e5dc4a39fa9db2c68c25cbac3ec0563b261a54cea7e507fca`. Verifier, score, aggregate, and all input/output hashes are in the copied, byte-preserving evidence bundle under `outputs/synthetic-case-01/`; a copy of the exact output bundle is also retained at `/home/karlphillip/workspaces/primeResearcher/Genetik-data/research-runs/genetik-successor-experiment-20261208/synthetic-case-01`.

The first orchestration attempt stopped after the search because its wrapper expected an `adapter_status` field that the campaign runner export does not include. The bounded runner receipt and candidate were intact. The saved candidate was then passed through verifier, scorer, and aggregator in separate bounded calls. A serializer issue after the verifier first wrote its receipt was also retained, and the final post-processing pass wrote separately named `r02` outputs. No second search was performed. `source/check_runner_export.py` validates the actual campaign export fields and establishes completion from the bounded runner receipt. It passes against the archived export: the receipt says `completed` with return code 0, while the candidate's `search_stop=cancelled` is its graceful-stop label. The historical `source/run_representative_synthetic.py` remains unchanged at its frozen SHA-256 `ab1d945a849d1cf58bfcd93be8aa3d019aff04f2acc1d484393082430da748ed`.

## Post-run assessment correction

The archived assessment generator used a 521-period coordinate lattice. Its 256 assessment tuples were unique, but 247 also appeared in the 512 training tuples. `source/prepare_corrected_assessment.py` now freezes a separate deterministic 1009-period lattice. Its 256 five-input tuples are unique and none matches training. Its regression detects the 247 historical overlaps and the zero corrected overlaps. The corrected generator SHA-256 is `46849f21ac5c58007b7b84b7e83cef03aee241ee2e1f91b9c616702937eec8e1`; corrected CSV SHA-256 is `5528328ac43bb7cba0bbb4e249c17d497bf0f0dc3427b5aaaa97804646fa9682`. Both are recorded in `plan/POSTRUN_ASSESSMENT_CORRECTION.json` and the verified evidence manifest.

The archived candidate was rechecked at SHA-256 `1a6bf70895f7cafaa25e9651061e1682e7fcee140d7188b6a35dde8d0a15dc69`. Without running a search, it was copied into a fresh output directory and passed through campaign verifier, scorer, and aggregator using the corrected assessment. All three bounded stages completed. `source/recompute_corrected_score.py` independently evaluated the exported equation over the corrected rows and reproduced the scorer: MSE `5.6959674393802056` (campaign serialization: `5.695967439380205`) and normalized RMSE `1.7108922780189681`. The independent recomputation artifact is included with the new output bundle. This is a post-run assessment correction; the original search, candidate, receipts, and original evidence remain intact.

| Corrected post-run stage | Status | Worker/target CPU | Supervisor CPU (lower bound) | Total invocation wall |
|---|---|---:|---:|---:|
| Campaign verifier | completed | 0.195540 s | 0.134477 s | 0.461403 s |
| Campaign scorer | completed | 0.153653 s | 0.124400 s | 0.315249 s |
| Campaign aggregator | completed | 0.112093 s | 0.123275 s | 0.328834 s |

`source/run_saved_candidate_corrected_assessment.py` is the corrected runnable entry point. It validates the saved campaign export and bounded runner receipt with `check_runner_export.py`, then copies the unchanged candidate, archived runner outcome, trace/snapshot inputs, training CSV, and corrected assessment into a new output directory before running verifier, scorer, and aggregator. Running it with the archived successful candidate and runner output completed all three stages and returned the same corrected score. The regression invokes the entry point with those archived files and runs the actual campaign stage CLI for verifier, scorer, and aggregator in sequence. It confirms the corrected CSV reaches scoring and no search is launched.

The corrected entry-point run's durable outputs are under `outputs/synthetic-case-01-corrected-entrypoint/`. Its entrypoint result SHA-256 is `9abfd67133f3c63445bfd192fc5b26ab18ff57ce5e8f1d216d2b722721828b8b`; candidate SHA-256 remains `1a6bf70895f7cafaa25e9651061e1682e7fcee140d7188b6a35dde8d0a15dc69`. The verifier, scorer, and aggregator completed with total invocation wall times 0.487435 s, 0.442074 s, and 0.381423 s. Their worker/target CPU measurements were 0.196894 s, 0.162026 s, and 0.119152 s; supervisor CPU lower bounds were 0.163667 s, 0.137511 s, and 0.127879 s. The assessment SHA-256 was `5528328ac43bb7cba0bbb4e249c17d497bf0f0dc3427b5aaaa97804646fa9682`.

The four prior synthetic qualification checks are reused, not repeated: the actual CLI with separate config/CSV paths; 128-evaluation trace-on/off parity; the real adapter export through runner/verifier/scorer/aggregator with independent prediction and MSE recomputation; and same-run snapshot recovery after forced timeout. Their saved digests are recorded in the proposal. The forced-timeout final CPU/evaluation counters remain unavailable.

## Review boundary

The requested draft PR contains the six-slot frozen protocol, charge and cap arithmetic, archived supervisor rationale, and a complete synthetic execution record. It does not admit the successor, run target data, alter production defaults, or consume target invocation slots. Live admission and all six target executions remain pending independent review of the invocation amendment and append-only gate.
