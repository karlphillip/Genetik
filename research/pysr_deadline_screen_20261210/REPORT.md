# Current result: r07 captures assessed in r11 (2026-12-11)

The six r07 target searches remain the only target runs. All six timed out, but each left complete, deadline-qualified Hall-of-Fame captures. The r11 assessment-only continuation scored the unchanged training-frozen selection from every slot, then assessed the verified capture inventory for exact laws. It did not rerun searches or change selection. The complete per-slot machine-readable result is [`revision_11/RESULTS.json`](revision_11/RESULTS.json); the score, exact-check, aggregate, and capture-inventory files are independently pinned in [`EVIDENCE.SHA256`](EVIDENCE.SHA256).

| Task / seed | Search | Returned runner export | Eligible captured equations | Train MSE diagnostic | Held-out MSE diagnostic | Held-out NRMSE | Exact law in inspected pool | Inspected captures / observations / unique equations | Unresolved checks |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| I.13.12 / 061 | timed out | no | yes | 8.1955e-30 | 1.0507e-29 | 3.3950e-16 | proved | 27 / 333 / 69 | 4 |
| I.13.12 / 062 | timed out | no | yes | 8.0713e-30 | 9.5184e-30 | 3.2313e-16 | proved | 24 / 299 / 64 | 4 |
| I.13.12 / 063 | timed out | no | yes | 8.5329e-30 | 1.1945e-29 | 3.6197e-16 | proved | 35 / 461 / 105 | 0 |
| I.12.11 / 061 | timed out | no | yes | 6.9794e-29 | 9.0503e-29 | 3.2190e-16 | proved | 26 / 263 / 60 | 0 |
| I.12.11 / 062 | timed out | no | yes | 7.3807e-29 | 9.9559e-29 | 3.3762e-16 | proved | 23 / 241 / 53 | 0 |
| I.12.11 / 063 | timed out | no | yes | 6.8156e-29 | 9.2587e-29 | 3.2559e-16 | proved | 29 / 368 / 73 | 0 |

The six held-out NRMSE values are far below the frozen `1e-6` numerical-recovery threshold. Scores are diagnostics for the equations frozen from training information; they do not turn the missing runner exports into completed returns. Availability is explicitly split: `returned_runner_export_available=false` for all six, and `eligible_captured_equations_available=true` for all six. Exact discovery is separately `proved` for all six because each inspected pool contains at least one valid exact witness.

The frozen equations and earliest exact witnesses are in `revision_11/RESULTS.json`. The frozen laws are `x4*x0*x1*(1/x3 - 1/x2)` for I.13.12 and `x0*(x1 + x2*x3*sin(x4))` for I.12.11. The source-divisor rule was preserved over the declared domain `x0..x4 ∈ [1,5]`: each accepted witness has a proved nonzero source divisor, and no invalid-divisor candidate was accepted. The captured pool contained 424 per-slot unique equations across 164 complete captures and 1,965 candidate observations including repeats. The authoritative six `pool_coverage` rows classify 13 as proved, 403 as disproved, and **8 as unresolved**; these counts sum to all 424 inspected equations. The retained comparison checkpoint has 413 noncached comparison records; 11 repeated task/domain/expression comparisons reused their saved classifications. Of the eight unresolved outcomes, two symbolic comparisons reached their individual check deadline and six source-divisor proofs remained uncertain. Unresolved checks do not negate a separate valid witness in the same slot. The per-slot inspected denominators and classifications remain visible in the JSON.

| Slot | Smallest proved exact witness in its inspected pool |
|---|---|
| I.13.12 / 061 | `(x2 - x3) * (x1 * ((x4 / (x3 / x0)) / x2))` (complexity 13) |
| I.13.12 / 062 | `((x1 / (x3 / x0)) / (x2 / x4)) * (x2 - x3)` (complexity 13) |
| I.13.12 / 063 | `(x2 - x3) * ((x1 / x3) * ((x4 * x0) / x2))` (complexity 13) |
| I.12.11 / 061 | `(((x3 * x2) * sin(x4)) + x1) * x0` (complexity 10) |
| I.12.11 / 062 | `(x1 + ((x3 * x2) * sin(x4))) * x0` (complexity 10) |
| I.12.11 / 063 | `x0 * (x1 + ((x3 * x2) * sin(x4)))` (complexity 10) |

Scores were written durably before any exact-law checks. The selection freeze predates held-out reads and remained byte-identical. Normalization remains `max(1, sqrt(mean(training_target^2)))`. Exact comparison used a task/domain/expression-bound cache, durable per-comparison checkpoints, and a 0.25-second wall limit per symbolic check. The bounded exact stage inspected every unique expression in each verified capture pool; checks that exceeded the individual or stage budget remain unresolved.

## HOF publication evidence and correction to the earlier explanation

The earlier r05 diagnosis incorrectly stated that the pinned PySR path publishes a HOF only after search completion. That statement conflated the final model-return/export path with the separate HOF CSV that the capture adapter watched. The archived Julia Manifest pins SymbolicRegression 2.7.2 to tree `8e0d7abcac61502142da0e66ee500eef27df49be`. Its manifest and the relevant pinned `SymbolicRegression.jl` and `SearchUtils.jl` sources are preserved under `revision_11/inputs/pinned-runtime/` and hashed by the evidence manifest. In that source, each completed worker cycle updates the HOF and calls `save_frontier_if_changed!`; that function writes the HOF CSV when its Pareto frontier changes. This permits complete HOF CSV updates during an active search.

The six capture logs show multiple distinct, complete HOF contents acknowledged durably before their 120-second cutoffs. The first-to-last acknowledgements were 70.135–116.237 seconds (I.13.12/061), 70.189–114.105 (I.13.12/062), 70.833–111.704 (I.13.12/063), 71.690–116.022 (I.12.11/061), 73.528–111.473 (I.12.11/062), and 67.669–116.709 (I.12.11/063), measured from each adapter's monotonic start. These were 27, 24, 35, 26, 23, and 29 distinct complete captures, respectively. Their receipts ended by timeout, and none contains a returned `candidate_outputs` slot. The capture log timestamps the observer's durable acknowledgement, not the exact producer write/rename time; that precise instant remains unknown. The evidence establishes repeated in-search HOF publication and capture, while fit completion and returned campaign export remained absent.

## Assessment charges and remaining prospective allowance

The failed original bounded r07 scorer is preserved unchanged at `revision_07/outputs/package-r07/runs/campaign-scorer/receipt.json` (SHA-256 `99dc4f3e2545aa57ba9100c9a515c4e3238bb975c774e50cb6e5feb30b0bc36c`): 78 CPU-seconds and 30.027292 elapsed seconds charged, timed out before scores were written. Its original campaign aggregator was not run. Three explicitly packaged assessment repairs then failed before scoring and remain charged: r08, 3.280962 CPU / 3.353800 elapsed; r09, 3.283378 / 3.362023; r10, 3.291216 / 3.370277. r08 used the wrong inventory binding, r09 incorrectly required only six archived runner receipts, and r10 expected a `target` column instead of the frozen `y` column. Their receipts and package inputs are preserved in revisions 08–10 and in the evidence manifest. The r11 package fixed these issues.

The supported r11 supplemental assessment package is bound to protocol/package digest `c9d7040c233119191f8f9926c149ba1014ccc0f28713c3cff46efad170b60085`; it allowed two invocations with a maximum combined charge of 74 CPU / 47.4 elapsed seconds. The existing 8 / 8 orchestration reserve remains separate for admission, validation, and evidence updates. Those control steps are not bounded invocation receipts, so their cost is not individually measured; the reserve is a cap, not an observed charge. `assessment-combined-r11` durably saved all six numerical scores before the bounded exact checks; it charged 13.002143 CPU / 13.387327 elapsed seconds. `assessment-aggregate-r11` completed and charged 3.136770 CPU / 3.212246 elapsed seconds. The combined actual worker CPU was 10.002143 seconds and aggregator worker CPU was 0.136770 seconds; actual supervisor CPU was 0.575315 and 0.138684 seconds, respectively (the supervisor counter is a lower bound). Each invocation includes a separate 3 CPU-second and 3 elapsed-second gate reservation in its charge. Total r11 charges are 16.138913 CPU / 16.599573 elapsed seconds. `verify-program` reports both receipts completed, no pending reservation, and a valid chain ending at `0439ef2d02accb130bf638ea8830cb077e81c6ecc87d18f50229fe62941bc7e1`.

The prospective baseline before r11 was 836.175092 CPU / 856.642189 elapsed seconds, including the refused r06 admission and the r08–r10 failed assessments. After r11, prospective metered totals are 852.314005 CPU / 873.241761 elapsed seconds. Including the reserved 8 / 8 orchestration buffer, the totals are 860.314005 / 881.241761 against caps of 927 / 918. Remaining prospective headroom is 66.685995 CPU / 36.758239 elapsed seconds. Historical charges of 205.682812 CPU / 244.101102 elapsed remain separately preserved; the standalone probe remains CPU unknown and elapsed lower bound 31.2 seconds, so the historical lifetime total is not certified. No remaining headroom authorizes another search.

## Dated history and preserved earlier stops

The sections below preserve earlier states and their receipts as history. They are superseded by the r07/r11 results above where they describe current assessment availability. No historical receipt or ledger has been rewritten.

## Outcome

The campaign stopped before any target search. The required real-adapter synthetic qualification timed out before it durably captured a complete Hall of Fame. This is a qualification failure, not a PySR target result. No target run was launched and no target HOF was assessed.

The frozen comparison remains two laws, three seeds each, with the archived #114 Genetik exports as comparator. The frozen runtime was PySR 2.7.2 / Julia 1.10.3 / SymbolicRegression.jl 2.7.2 under CPython 3.12.3, deterministic serial execution on one CPU. The four operators were +, −, ×, ÷ and unary sin. Target search settings, data hashes, training-only HOF selection (native loss, complexity, then lexical equation), and slot order are recorded in `PRETARGET_FREEZE.json` and the r05 frozen package. The actual six-row assessment input was preflighted successfully: exact order and comparator bindings passed, and held-out values were not read. The capture-contract tests passed (4 tests): complete pre-cutoff artifacts qualify; partial and late files do not; an earlier valid capture survives a later interrupted write. Those tests did not substitute for a successful live PySR adapter qualification.

## Historical status before r07 execution (2026-12-11)

The successor budget approval was recorded, but the newly authorized qualification was not admitted through `run-program`. The existing `synthetic-pysr-capture-qual` receipt is archived attempt r01 among the five attempts below; its 9.002599 CPU / 7.425198 elapsed charge is already included in the prior 205.682812 / 244.101102 totals. It is not a new qualification.

During setup, a separate unbounded import probe used the pinned PySR virtual-environment interpreter and frozen import environment. Python entered Julia/PythonCall and CondaPkg initialization; I interrupted it with SIGINT before `PySRRegressor` import returned. The tool wait intervals total about 31 seconds. Process CPU and exact wall duration were not metered. This probe produced no bounded receipt, HOF, or candidate and is not a qualification pass. It was outside the normal gate and is disclosed as unmetered setup overhead.

The approved ceiling was 1,107 CPU-seconds / 1,141 elapsed seconds, inclusive of prior metered charges and the 8/8-second orchestration buffer. The frozen future reservations require 893 CPU / 888 elapsed seconds plus that buffer. The probe exceeded the elapsed buffer by about 23 seconds; its CPU use is unknown. The remaining campaign therefore cannot be certified within the approved ceilings. No target slot or assessment stage was admitted or launched. A new decision is needed to raise the total elapsed ceiling to at least 1,164 seconds using the observed tool-time lower bound, and to provide an additional CPU allowance after the probe's CPU can be bounded. Alternatively, stop the campaign. The unmetered probe does not replace the required normal-path qualification.

`APPROVED_EXECUTION_STATUS.json` records this stop separately from the five preserved bounded attempts. Their receipts, outputs, and charges remain unchanged.

## Historical qualification failure in attempts r01–r05 (2026-12-10)

The bounded invocation `synthetic-pysr-capture-qual-r05` used the real PySR adapter on the synthetic training fixture. Its 17-second worker wall limit plus 3-second gate allowance charged 25 CPU-seconds and 20.104334 wall-seconds. It timed out (worker return code -15), with 14.748253 seconds charged CPU, 13.994462 seconds target CPU, and 0.753791 seconds supervisor CPU. It wrote a 3,041-byte Julia checkpoint and `capture-protocol.json`; it did not write a run record or complete HOF capture. The read-only qualification checker was exercised and failed because `capture/captures.jsonl` did not exist; its recorded result is `outputs/qualification/raw/synthetic-pysr-capture-qual-r05/qualification-check.json`. Thus no complete deadline-qualified artifact can be accepted. The failed receipt is preserved at `outputs/package-r05/runs/synthetic-pysr-capture-qual-r05/receipt.json`; the corresponding raw directory is preserved under `outputs/qualification/raw/`.

## Historical five-attempt timeline and capture-path diagnosis (2026-12-10)

The table is reconstructed from each bounded receipt, its pinned `capture_runner.py`, saved `capture-protocol.json`, the r04 `run-record.json`, and the r05 stderr/checker. Receipt reservation and completion are wall-clock timestamps; they do not timestamp the exact `exec` launch. The adapter's `supervisor_started_monotonic_ns` is an exact monotonic origin. Julia initialization, first HOF publication, and observer poll times were not logged. No attempt has a durable capture acknowledgement or `captures.jsonl`.

| Attempt | Receipt reservation → completion (UTC) | Adapter monotonic start | Search/fit evidence | Stop and preserved artifact | HOF observation / durable acknowledgement |
|---|---:|---|---|---|
| r01 | 19:24:28.464 → 19:24:33.029 | 1314958538970014 | PySR import failed before `fit()` | `nonzero_exit` after 4.425 worker-wall s: `/usr/bin/python3.12` could not import `pysr` | None / none |
| r02 | 19:29:59.553 → 19:30:56.729 | 1315289611547114 | `fit()` start and Julia startup not recorded; only 0.75 s target CPU is charged | 57 s worker-wall cap, 3 s gate allowance, SIGTERM; 57.048 worker-wall s and orphaned group | None / none |
| r03 | 19:35:14.083 → 19:37:06.960 | 1315604171679103 | `fit()` start and Julia startup not recorded | 60 s worker-CPU cap; 120 s total charged wall; SIGKILL. A 3,044-byte checkpoint is preserved, not an HOF | None / none |
| r04 | 19:41:54.368 → 19:42:05.627 | 1316004457560026 | `fit()` entered at +10.127070 s, then raised `ValueError: tournament_selection_n parameter must be smaller than population_size`; no search completed | Nonzero exit 2; 9.050 worker CPU s and 11.112 worker-wall s | `run-record.json` says capture_count 0 / none |
| r05 | 19:45:40.245 → 19:45:57.475 | 1316230303594423 | No run record; checkpoint present, but no timestamped Julia-init or fit-start event | 17 s worker-wall cap plus 3 s gate allowance; SIGTERM while Julia was in LLVM; 17.104 worker-wall s, orphaned group | Qualification checker records no capture index / none |

The r02 stop is established as the 57-second worker-wall cap, but its cause before that cap is **unknown**. Its low CPU charge does not distinguish Julia initialization from delayed search start, HOF publication, or capture latency. The earlier freeze's phrase “during runtime startup” is not established by the saved receipt. r03 is a CPU-limit stop. r04 exits with a PySR parameter validation error; the exact effective values are unavailable because its run record omits them and only the old adapter hash, not its bytes, was archived. The frozen summary lists population_size=8, while the later pinned r05 source uses tournament_selection_n=3 and population_size=8; that does not establish what r04 passed. r05 is an elapsed-limit stop before the adapter could write its final run record. r01 is an environment/import failure. The checkpoint mtimes for r03 and r05 are ordinary filesystem timestamps, not monotonic lifecycle events, and do not establish Julia initialization or search start.

The observer polls every 100 ms while `model.fit()` blocks. The earlier conclusion that the pinned PySR path publishes a HOF only at search completion was incorrect. The pinned SymbolicRegression 2.7.2 source updates the HOF after each completed worker cycle and calls `save_frontier_if_changed!`, which writes the CSV when the frontier changes. The r07 run receipts and capture logs now confirm multiple complete, durably acknowledged HOF versions during each active search (details above). Those logs timestamp durable observer acknowledgements, not the exact producer write/rename instant. A final returned campaign export still requires `fit()` to return; none of the six target `candidate_outputs` receipt slots exists. The four original synthetic capture-contract tests establish the capture writer's hashing, cutoff, and interrupted-write behavior, while the six target capture histories provide direct run-bound evidence that this PySR path produced changing HOF files during search.

The five earlier attempts did not produce qualifying capture records, but the later r07 evidence shows that this was not because the pinned PySR version categorically withholds HOF publication until search completion. The r04 parameter validation failure is explicit, but its effective parameter values and adapter bytes remain unavailable; the later r05 source does not establish what r04 passed. The earlier records alone still cannot establish whether most r02/r05 time was startup, search, or HOF/capture latency.

For a successor, the minimum additional instrumentation is one run-bound `CLOCK_MONOTONIC` event stream recording: supervisor exec and deadline; adapter imports complete; Julia backend initialized; fit entry/return; search start/stop; producer HOF publication after close/rename (path, inode, generation, size, SHA-256); observer first-seen, stability, writer-open check, validation, copy begin/end; durable acknowledgement after snapshot, index, and directory fsync; and supervisor signal/process-group exit. This separates startup, production, and copy/ack latency without using file mtimes. Events must carry run ID, training hash, and HOF hash/candidate count.

## Historical successor budget decision before the amended campaign (2026-12-10)

The frozen r05 allocation gave synthetic qualification 17 worker CPU-seconds and 17 worker-wall seconds, with an 8 CPU-second supervisor allowance and a 3 elapsed-second gate allowance. It therefore reserved 25 CPU / 20 elapsed seconds for the qualification invocation. The cap was intentionally short to preserve the six 120-second startup-inclusive search reservations and assessment reservations inside the 995 CPU / 1,020 elapsed ceiling while leaving about 8 seconds for unmetered orchestration margin. It did not test a 120-second qualification path. The earlier 17-second stop is charged and will not be replayed as a target run.

The prior measured subtotal is 205.682812 CPU-seconds and 244.101102 elapsed seconds: 18.356 / 22.412 from external synthetic pipeline preflights and 187.326812 / 221.689102 from five bounded synthetic qualification invocations. The preflights already passed and are reused. The requested successor has one new synthetic qualification, then the same six frozen searches and three assessment stages:

| Component | Worker CPU | Supervisor CPU | Total CPU reservation | Worker elapsed | Gate elapsed | Total elapsed reservation |
|---|---:|---:|---:|---:|---:|---:|
| One synthetic qualification | 104 | 8 | 112 | 117 | 3 | 120 |
| Six target searches | 624 | 48 | 672 | 702 | 18 | 720 |
| Verifier, scorer, aggregator | 100 | 9 | 109 | 39 | 9 | 48 |
| Prior measured charges | — | — | 205.682812 | — | — | 244.101102 |
| Explicit orchestration buffer | — | — | 8 | — | — | 8 |
| **Requested total** |  |  | **1,106.682812** |  |  | **1,140.101102** |

The bounded gate needs integer ceilings: **1,107 CPU-seconds and 1,141 elapsed seconds total**, which is an amendment of **112 CPU-seconds and 121 elapsed seconds** over the current 995 / 1,020 ceilings. Without the explicit 8 / 8 orchestration buffer, the arithmetic minimum would be 1,098.682812 CPU / 1,132.101102 elapsed, but that cannot cover previously unmetered local orchestration. The buffer is a proposed reservation, not an observed cost. Saved receipt charges and external preflight CPU/elapsed are metered; future assessment charges, local file/hash/protocol overhead, and the five attempts' startup/publication/capture latencies are unavailable.

Each PySR search is capped at 104 worker CPU-seconds plus 8 supervisor CPU-seconds, and 117 worker elapsed seconds plus 3 gate seconds. The 13-second gap between the 104-second worker CPU cap and 117-second worker elapsed cap has two parts: 8 seconds are explicitly reserved for supervisor CPU, and the remaining 5 seconds reflect the global CPU budget after prior charges, fixed assessment/search reservations, and the retained headroom. Worker elapsed remains 117 seconds. The archived #114 Genetik plan reserved 117 worker CPU-seconds per search under the same 120-second outer elapsed cap. Thus the wall-time limits are comparable, but a CPU-bound PySR run may receive 13 fewer worker CPU-seconds; this is a capped wall-time screen, not an equal-CPU comparison. The separately recorded supervisor allowance is inside the 120-second elapsed cap through the 3-second gate reservation; it is not an extra elapsed window.

The exact six-slot assessment matrix, comparator hashes, and entrypoint were preflighted successfully before target execution; the saved check confirms the expected order and does not read held-out values. The saved `outputs/preflight/pysr-deadline-screen-20261210-e17419b201c06c43/pipeline/actual-six-slot-assessment-preflight.json` confirms six ordered rows, six comparator hashes, both training hashes, and `heldout_values_read=false`. That valid preflight is reused. The later ceiling approval authorized one synthetic qualification and conditional target execution, but the normal-path qualification was not admitted after the unmetered import probe exceeded the reserved orchestration margin. No target execution followed.

## Six scheduled rows

Every slot remains in the denominator. “Missing evidence” means no target execution occurred; it does not mean a candidate was disproved or symbolically unresolved. The Genetik values are from the six verified archived #114 exports.

| Task | Seed | PySR outcome | PySR exact | PySR selected NRMSE | Genetik held-out NRMSE |
|---|---:|---|---|---:|---:|
| feynman_I_13_12 | 202612061 | Not run (successor qualification not admitted) | Missing evidence | — | 0.405518341738 |
| feynman_I_13_12 | 202612062 | Not run (successor qualification not admitted) | Missing evidence | — | 0.506082721619 |
| feynman_I_13_12 | 202612063 | Not run (successor qualification not admitted) | Missing evidence | — | 0.357621652952 |
| feynman_I_12_11 | 202612061 | Not run (successor qualification not admitted) | Missing evidence | — | 0.244513161609 |
| feynman_I_12_11 | 202612062 | Not run (successor qualification not admitted) | Missing evidence | — | 0.279915183533 |
| feynman_I_12_11 | 202612063 | Not run (successor qualification not admitted) | Missing evidence | — | 0.156257495481 |

Exact discovery counts are **0 proved, 0 disproved, 0 unresolved, and 6 missing evidence**. Selected-equation performance has **0/6 finite PySR scores** and **0/6 numerical recoveries**; the recovery denominator remains six, with all six outcomes missing. Both task-level paired means are unavailable because no PySR selected score exists for any seed.

The proposed engineering decision is not evaluable. Neither the requirement for at least 2/3 exact successes on each law nor the per-law lower selected-mean-NRMSE comparison was measured. Do not infer either failure or success from the absence of runs.

## Budget reconciliation

| Measure | Charged so far / components | Remaining r05 reservations if targets had been permitted | Combined maximum | Ceiling |
|---|---:|---:|---:|---:|
| External synthetic pipeline preflight CPU / elapsed | 18.356000 / 22.412000 | — | — | — |
| Bounded synthetic PySR qualification CPU / elapsed | 187.326812 / 221.689102 | — | — | — |
| Charged subtotal CPU / elapsed | 205.682812 / 244.101102 | — | — | — |
| Target search reservations CPU / elapsed | — | 672 / 720 | — | — |
| Assessment reservations CPU / elapsed | — | 109 / 48 | — | — |
| CPU seconds | 205.682812 | 781.000000 | 986.682812 | 995 |
| Elapsed seconds | 244.101102 | 768.000000 | 1012.101102 | 1,020 |

Charged-to-date includes nine external synthetic pipeline preflight attempts and all five bounded synthetic PySR qualification invocations across preserved disposable packages. The r05 receipt consumed one invocation; nine remain in its ledger, corresponding to six searches and three assessment stages. No target slots were reserved or launched. The r05 package’s remaining search reservations were 112 CPU seconds and 120 elapsed seconds per slot (104 worker CPU + 8 supervisor CPU; 117 worker elapsed + 3 gate elapsed). Assessment reservations total 109 CPU and 48 elapsed seconds. The cumulative hypothetical maximum for metered external preflights and bounded invocations is 986.682812 CPU-seconds / 1012.101102 elapsed seconds. Local protocol-generation, filesystem, hash-check, and unit-test overhead was not individually timed, so its aggregate cost is unavailable and cannot be certified against the remaining 8.317188 CPU / 7.898898 elapsed margin. The qualification precondition failed; unused budget does not authorize bypassing that gate.

## Evidence

`RESULTS.json` is the machine-readable six-row result. `EVIDENCE.SHA256` pins the protocol, inputs, comparator evidence, all five bounded qualification receipts, the preserved failure outputs, the approved execution stop record, and this report. No target PySR run, new bounded qualification, assessment invocation, or ledger write occurred during the approved execution attempt.

## Follow-up authorized attempt (2026-12-10)

The owner then authorized the remaining work under prospective hard caps of 901 CPU-seconds and 896 elapsed seconds, inclusive of the 8/8-second orchestration allowance. The historical metered charges remain separate and unchanged at 205.682812 CPU-seconds / 244.101102 elapsed seconds. The standalone import probe remains separately recorded as CPU unknown and elapsed lower bound 31.2 seconds; the historical lifetime total remains uncertified.

I invoked the normal `freeze-program` admission command once for a fresh r06 package. It refused before initializing the r06 process ledger: `research-execution: refused: artifact identity is missing or hash-mismatched: admission-preflight-spec`. The pinned artifact expects SHA-256 `1ebdcced289aba4f1504883ecc0df1b8d899a8439035cb3eb8f6676d258aac52`; the only saved `plan/synthetic-pipeline-preflight.json` available is `0de03cfebc3e851fdc65be148fa237398270541362efa1847e4c07149e681df3`. The retained passed receipt-06 has SHA-256 `a3e092263952842bb7385efde9a9ed9d5719399b71e8df0e42f840ea841d31ad` but does not contain the pinned expected spec hash. Searches of the saved preflight artifacts and checkout found no copy of the exact expected bytes. I preserved the pin and stopped rather than re-pinning or substituting the current spec.

The admission attempt itself used 0.588038216 prospective CPU-seconds and 0.643389170 elapsed seconds, including the orchestration driver. The gate created no process ledger or bounded receipt, so its ledger charge was zero. This overhead is separate from the historical charges and fits within the authorized prospective ceilings. No qualification process, target search, verifier, scorer, or aggregator started; the six scheduled rows remain missing. Exact bindings and the attempted protocol digest are recorded in `EXECUTION_ATTEMPT_R06.json`; raw command timing is in `revision_06/outputs/execution/CAMPAIGN_EXECUTION.json`.

## r06 artifact-resolution repair and successor budget (2026-12-11)

I inspected the generator, all 37 unreachable commits, and all 421 unreachable Git blobs in this repository for receipt 06's declared spec and dependency bytes. The exact spec SHA-256 `1ebdcced289aba4f1504883ecc0df1b8d899a8439035cb3eb8f6676d258aac52` and exact `capture_runner.py` SHA-256 `a483369983de00e0a8b14e4813eea8ac260050187d358a5bd61adf6078b0cd5b` were not found. The retained receipt-06 SHA-256 is `a3e092263952842bb7385efde9a9ed9d5719399b71e8df0e42f840ea841d31ad`; it attests to protocol binding `d75e52e01e1a41f808fb0c7ea2d770d5ab0cb1a5e742c0cbac8e51ed352ca852` and the old runner identity. The available r06 spec file hashes to `0de03cfebc3e851fdc65be148fa237398270541362efa1847e4c07149e681df3`, binds protocol `01641bdf30985c6069a732e280b7879ecb4cdc8612c14fa58e87589f304cf905`, and pins runner `1923f9c7294790610cbe411382d903c2ca232224dbde5979622c72508eeb2f2f`. Those mismatches cannot be repaired by substituting either file.

The first failed gate check names `admission-preflight-spec`. Further inspection showed that r06's four dependency paths under `revision_06/source/` are absent as well. The r06 attempt and receipt remain unchanged. I did not repeat the known-failing admission.

I prepared an r07 successor preflight package in `revision_07/`: four byte-pinned adapter files, copied training/held-out and qualification inputs, the six archived Genetik exports, the comparator, and a paired protocol/spec. The protocol binding is `1db6c749537a29444b7bd7bdbd629d7ca88f2321c70a915c914c5c255330fa36`; the frozen spec SHA-256 is `8814d5acaa128bcfaa8db293439a1745cc6651ab58f659dad85410801e5bab80`. `scientific_pipeline_preflight.validate_spec` accepted the spec against that protocol: four controls and six ordered runs. All 25 protocol artifact references resolved and matched their pinned hashes in the prepared checkout; this will be repeated from a clean checkout after the revision is committed. The `PREPARATION.json` inventory records the files, expected receipt destination, and exact command. No receipt is fabricated: the fresh r07 receipt is pending because its bounded preflight reservation does not fit the current caps.

### Exact budget decision required

The approved prospective cap is 901 CPU-seconds / 896 elapsed seconds, including the 8/8 orchestration reservation. The refused r06 attempt already charged 0.588038216 CPU-seconds / 0.643389170 elapsed seconds. The frozen remaining invocation reservations are 893 CPU / 888 elapsed. Thus the original cap leaves a 0.588038216 CPU / 0.643389170 elapsed shortfall even before a new preflight. The frozen r06 package allocates 25 CPU / 21 elapsed seconds to an external synthetic pipeline preflight. Repeating that preflight with the r07 spec would bring the total required envelope to 926.588038216 CPU / 917.643389170 elapsed seconds. The minimum integer cap amendment is therefore **26 CPU-seconds and 22 elapsed seconds**, raising the prospective ceilings to **927 CPU-seconds / 918 elapsed seconds**. This retains all six target slots, the single 120-second startup-inclusive synthetic PySR qualification, and the three frozen assessment reservations; it does not authorize retries or extra searches.

The added reservation funds this one command only, within the external-preflight reservation of 25 CPU / 21 elapsed seconds recorded in the existing package arithmetic:

```sh
python3 -B scripts/scientific_pipeline_preflight.py \
  --protocol research/pysr_deadline_screen_20261210/revision_07/plan/protocol.json \
  --spec research/pysr_deadline_screen_20261210/revision_07/plan/synthetic-pipeline-preflight.json \
  --receipt research/pysr_deadline_screen_20261210/revision_07/outputs/preflight/receipt-07.json
```

Once that receipt exists and its digest is pinned beside the spec, the r07 bounded package can be finalized and checked by the normal gate before admission. The approved PySR runtime, capture semantics, six slots, 120-second target deadlines, selection/scoring rules, and all stage reservations remain as frozen. Until the budget amendment covers the fresh preflight, admission, synthetic qualification, target searches, and assessments remain unstarted. Historical charges remain 205.682812 CPU / 244.101102 elapsed; the standalone import remains CPU unknown and elapsed lower bound 31.2 seconds; historical lifetime total remains uncertified.


## Historical r07 execution record before supplemental assessment (2026-12-11)

The r06 spec and dependency bytes were not recoverable at their pinned hashes, so execution used the reviewed r07 successor package. The final r07 preflight protocol, spec, source dependencies, inputs, and receipt are pinned together in `revision_07/`. The admitted package digest is `3386ab6bb03e72e046d43bf7cc629ef5c93a7dcb8564da3353af012f7621cbe9`. Its fresh admission receipt is `revision_07/outputs/preflight/receipt-07-final2.json` (SHA-256 `54d5e51497bfa188e94e7f37e2523c0be97e0ac2d495e83f209eed1c2099f9ff`), bound to protocol `fc6998c477174834403d5bbb9db180028e464bd81b40647e2c6d2ed6b8f867e4` and spec `e97f2d0241156ac994d5d63d66dc6f7ee42b699eb19dacde8793286e82690f4a`.

The external synthetic pipeline preflight had four bounded attempts while correcting its evidence-root path and stale r05 phase-plan reference. The first attempt failed path validation (0.421 CPU / 0.445 elapsed seconds). Two intermediate passes were retained but superseded as they were bound to earlier protocol bytes. The final r07 preflight passed. Across all four attempts, metered use was 5.705 CPU / 5.811 elapsed seconds, below the frozen 25 / 21 reservation. No target data were passed to this preflight.

### Qualification

The normal gate admitted and froze r07. The single approved real-PySR synthetic qualification completed successfully: exit 0, 66.611 CPU-seconds charged and 85.386 elapsed-seconds charged by the gate. It durably captured a complete seven-candidate HOF (`f271007856af1ac14df02b24cf57d55dfe1c51f863755d7728823ef6f93e21d0`) before its 120-second monotonic cutoff. The capture record, run receipt, and qualification output are preserved under `revision_07/outputs/`.

### Six target slots

Each frozen search slot ran once in order and timed out at its 117-second worker wall limit plus the three-second gate allowance. Every run left multiple complete HOF snapshots durably recorded before its own cutoff. None returned from `fit()` with a campaign candidate export. The verifier froze the training-only selection from each slot's latest deadline-qualified HOF before any held-out values were read.

| Slot | Termination | Export | Complete deadline HOFs | Training-selected equation MSE | Held-out / exact-law assessment |
|---|---|---:|---:|---:|---|
| I.13.12 / 061 | timed out | missing | 27 | 8.20e-30 | unavailable |
| I.13.12 / 062 | timed out | missing | 24 | 8.07e-30 | unavailable |
| I.13.12 / 063 | timed out | missing | 35 | 8.53e-30 | unavailable |
| I.12.11 / 061 | timed out | missing | 26 | 6.98e-29 | unavailable |
| I.12.11 / 062 | timed out | missing | 23 | 7.32e-29 | unavailable |
| I.12.11 / 063 | timed out | missing | 29 | 6.81e-29 | unavailable |

The selected equations and content hashes are recorded in `revision_07/RESULTS.json` and `outputs/assessment/selection-freeze.json`. These are diagnostic selections from deadline HOF snapshots; they are not returned campaign exports. The frozen bounded scorer timed out after 27.027 worker elapsed seconds (78 CPU / 30.027 elapsed charged including allowances) before writing `outputs/assessment/scores.json`. Consequently held-out NRMSE, numerical recovery, and domain-checked whole-law discovery were not assessed. The campaign aggregator was not invoked because its required scores file is absent. No score was inferred from the training equations or mutable PySR files.

### Charges and final state

The new bounded ledger verifies with nine of ten invocations reserved: one qualification, six searches, verifier, and the timed-out scorer. It has no pending reservation and ends at head `c99dbc4e0de8381dcaba4715bc9186d1bb2f1730e893de310d59b64c0fa11fae`. Gate charges are 820.026498 CPU-seconds and 840.101699 elapsed-seconds. The single remaining allowlisted invocation is the aggregator, which cannot run without scorer output.

The prospective totals include the preserved r06 refusal (0.588038216 CPU / 0.643389170 elapsed), all r07 preflight attempts (5.705 / 5.811), bounded stage charges (820.026498 / 840.101699), and the 8 / 8 orchestration reservation. Metered work plus that reservation is 834.319536 CPU / 854.556088 elapsed, within the approved 927 / 918 caps. The remaining aggregator reservation is 13 CPU / 8 elapsed seconds. The earlier historical total of 205.682812 CPU / 244.101102 elapsed remains separate; the standalone import probe remains CPU-unknown with elapsed lower bound 31.2 seconds, so the historical lifetime total remains uncertified.

The formal campaign is incomplete: six target slots ran and timed out, zero exports were returned, the verifier succeeded, the scorer timed out, and the aggregator was not run. The captures support later review of search progress, but the frozen selected-equation performance and exact-discovery outcomes are unavailable from this execution. No target slot was retried.
