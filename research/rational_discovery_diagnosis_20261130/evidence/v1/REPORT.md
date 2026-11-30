# Autonomous pole-free rational discovery: corrected evidence report

## Frozen study and evidence integrity

Base: `50024c2c298204a751395233fb50cd406bc7a8b9` (fresh `origin/main`, including PR #84 merge).
Frozen program SHA256: `b2942e1c3264b39fb85f4dd97eef2c833f672399f7b60fad4cb9de828b0be0be`. Winner-freeze SHA256: `c7b7763de48c4f4636f2f220dc65b9a079386d9b2ce738657f416563daed013a`. The eight target invocations and two rational controls ran once. Raw inputs, outputs, traces, receipts, manifests, ledger, binary, freeze files and original assessor output are retained unchanged.

Tasks used shared noiseless training and disjoint held-out inputs on `[-1,1]`, paired seeds `95101–95104`, ordinary serial search, grammar `+,-,*,/`, and frozen settings. A: `(1+2*x)/(2+x)`. B: `(1+2*x)/(2+x*x)`. Search manifests contain training data only. The rational fitter control ran once per task, outside the genetic population, with degree ceilings 2/2.

Frozen recovery metric: held-out RMSE divided by `max(1, training-target RMS)`; threshold `<=1e-6`. It is not held-out-target-RMS normalization. Exact symbolic equivalence, numerical recovery, and pole-free status are distinct outcomes.

## Corrected diagnosis: execution instrumentation invalidated the searches

The prior report incorrectly attributed `exit_2` to the genetic search throwing while evaluating invalid trees. The captured traces and the actual trace-instrumentation patch show a different failure. `ConstantFitting.hpp` instrumentation printed `result.loss.score()` unconditionally after preparation returned. For an `Invalid` fitness, `Fitness::score()` throws `logic_error("fitness has no valid score")`. Each terminal trace ends at `loss=` followed by the adapter error, precisely at this logging expression. Thus the failing process was terminated by the research-only tracing code after an invalid preparation result, not by ordinary search’s evaluator. The run outcomes cannot establish the first algorithmic obstacle to recovery.

All eight terminal candidate expressions contain an identically zero divisor (`x0-x0`, or a product containing it). Their baseline training loss is mathematically invalid, so the fitter returns an invalid-start/no-usable-fit result; the logger then throws while serializing that invalid state. For trees with adjustable constants, the ordinary LM path obtains an invalid initial objective and no accepted parameter update; for the constant-free terminal A/95101 tree, the fitter takes its no-constant baseline path. One terminal baseline loss evaluation is inferred from the frozen fitter control flow; it was not emitted as a completed trace record. Earlier completed `TRACE_PREP` rows do record their fit stops and work, but they do not provide a valid run endpoint.

The literal tree `x0/(x0+x0)` was also generated. **Correction:** `x0+x0=2*x0` has a zero at `x0=0`. The frozen training grid excludes zero, so this tree can be evaluated on those training rows, but it violates the whole-domain pole-free requirement. It is not the terminal expression that caused the captured logger exception. Its presence does not establish a target-capable tree.

## Per-run observed scorecard

All eight processes exited `2` during trace serialization and emitted no selected equation. Under the frozen decision rule these emitted outputs have no recovery decision with a model; they are **incomplete runs**, not valid algorithmic misses. Held-out normalized RMSE and exact equivalence are unavailable; whole-domain status is not assessed for a returned model. The table reports completed trace records plus the terminal invalid preparation recovered from the partial line. Fit work is fitting baseline/probe loss attempts: prior complete trace total plus one terminal baseline attempt inferred from the frozen fitter source. The terminal stop is invalid start; the logger exception prevented normal result output. The official search candidate counter is absent on the exception path.

| Task | Seed | Returned equation | Normalized held-out RMSE | Threshold result | Candidate count | Process / terminal event | Prior completed fit stops / improvements | Fit records (complete + terminal) | Fitting loss attempts (recorded + terminal) | Terminal divisor behavior | Captured tree records (unique topologies; unclassified) | Child CPU / wall (s) |
|---|---:|---|---:|---|---|---|---|---:|---:|---|---|---:|
| A | 95101 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 106, no_constants 27, evaluation_limit 2; improved 48 | 135+1 | 959+1 | `0` identically zero | 650 (182; 182) | 0.022686 / 0.023665 |
| A | 95102 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 17, no_constants 7; improved 5 | 24+1 | 85+1 | `0` identically zero | 176 (93; 93) | 0.006776 / 0.007694 |
| A | 95103 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 24, no_constants 8; improved 4 | 32+1 | 75+1 | `0` identically zero; `x0*(2*x0 - 1)` has a zero on [-1,1] | 192 (90; 90) | 0.007376 / 0.007945 |
| A | 95104 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 46, evaluation_limit 3, no_constants 16; improved 22 | 65+1 | 460+1 | `x0` has a zero on [-1,1]; `0` identically zero | 258 (92; 92) | 0.013551 / 0.014214 |

Task A child CPU total: **0.050389 s**; **4/4 early exits**, none reached the 114-second internal stop.

| B | 95101 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | evaluation_limit 4, minimum_step 183, no_constants 46; improved 67 | 233+1 | 1303+1 | `x0` has a zero on [-1,1]; `0` identically zero | 846 (182; 182) | 0.030003 / 0.030959 |
| B | 95102 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 17, no_constants 7; improved 5 | 24+1 | 82+1 | `0` identically zero | 176 (93; 93) | 0.006557 / 0.007166 |
| B | 95103 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 24, no_constants 8; improved 4 | 32+1 | 66+1 | `0` identically zero; `x0*(2*x0 - 1)` has a zero on [-1,1] | 192 (90; 90) | 0.007289 / 0.007768 |
| B | 95104 | — | — | incomplete; no frozen winner | unavailable (exception path) | `exit_2`; trace logger threw after invalid start | minimum_step 48, no_constants 16, evaluation_limit 1; improved 22 | 65+1 | 449+1 | `x0` has a zero on [-1,1]; `0` identically zero | 258 (92; 92) | 0.012806 / 0.013375 |

Task B child CPU total: **0.056655 s**; **4/4 early exits**, none reached the 114-second internal stop.

## Trace coverage and capability classification

After the winner freeze, the offline symbolic assessor classified each captured topology without changing the search outputs. It reports 414 distinct topologies per task, zero explicit bounded coefficient witnesses, and all 414 per task unresolved/not established (A: 316 not established, 98 uncertain; B: 330 not established, 84 uncertain). Traces are complete: A bytes by seed `73895, 16513, 20951, 24143`; B `99149, 16508, 20949, 24137`. Tree-record counts appear in the scorecard. No capable topology was established, but these unresolved trees cannot support a claim that none appeared.

The witness rule assigns each constant occurrence a real coefficient in `[-8,8]`, requires exact rational identity to the target, and checks every original division node remains defined and nonzero on the closed interval `[-1,1]`. “Uncertain” and “not established” do not mean incapable. A retrospective classifier fix now explicitly checks roots in the domain; the older assessor output is preserved as historical offline output.

## Rational control and package validation

The two deterministic control fits executed once, but the adapter formatted each already-quotiented model expression divided by its auxiliary denominator again. Independent training verification rejected the serialized control candidates. Raw control outputs and the failed verifier receipt remain preserved; no control was repeated. No reliable control score is reported.

The original synthetic preflight rehearsal used `method: preflight_stub` for both `task_A` and `task_B` in runner, verifier, scorer, and aggregator receipts. It exercised stage sequencing and receipt wiring, but bypassed the instrumented C++ search executable and did not execute the rational-control exporter. Therefore it did not qualify either C++ path. The preflight receipts and frozen package files remain unchanged. The final frozen-package verifier is not clean: current package verification also detects an offline assessor source hash mismatch, because the retrospective assessor was corrected after the program was frozen. The original frozen program/artifacts are preserved and were not rewritten. Therefore package qualification is incomplete, in addition to the trace contamination and control serialization issue.

The bounded ledger contains 15 invocations: four preflight, eight search, two controls, and one failed verifier. It records `97.11981` charged CPU seconds and `48.1562675419` charged wall seconds. All target search processes exited well before the deadline; their tiny charges do not show ordinary-search runtime performance.

## Recommendation

The first demonstrated obstacle is in the target-blind trace logger: it dereferences invalid fitness while formatting it, masking normal invalid-start behavior and aborting each process. Fix the logger to serialize fitness state before score, and requalify the evidence package before authorizing a fresh rational search. The current eight runs cannot tell whether ordinary search generates, fits, or selects a capable pole-free tree; they provide no evidence for changing production behavior or defaults.
