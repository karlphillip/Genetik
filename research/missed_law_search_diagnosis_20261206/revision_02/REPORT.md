# Missed-law diagnosis continuation, revision 02

## Status

The adapter fix and synthetic capture/pipeline qualification passed. The six target slots remain **not launched**. No target-stage observations exist for I.13.12 or I.12.11, so component appearance, whole-law evaluation, fitting/selection outcomes, trace coverage, held-out recovery, and an algorithm recommendation remain unknown.

The original failed package, frozen plan, receipt, ledger, source pins, and charge are preserved in the parent revision. This revision adds corrected copies under `source/`, synthetic inputs and outputs under `outputs/`, and this report. It does not edit the frozen plan or target selections.

## Adapter corrections and CLI regression

The adapter now reads the CSV path parsed into `config.training`. It strips a trailing carriage return from CSV lines so both LF and CRLF files are accepted. Candidate JSON now receives `best_generation`; snapshots identify their `run_id`, and each committed snapshot gets a separately fsynced commit record. Population snapshots retain invalid/unknown status with a null score rather than throwing while serializing an invalid candidate.

The CLI regression compiled and launched the actual adapter with distinct `distinct-run-config.tsv` and `training.csv` paths, then parsed `result.json` from disk. It passed with 128 candidate evaluations, `best_generation: 0`, equation `((x0 + 0.49999999999999994) * 2.0)`, training MSE `3.0814879110195774e-33`, 870 training-loss attempts, 0.030419 CPU-seconds, and 0.032770844 adapter wall-seconds. The regression exercised CRLF CSV output from Python's CSV writer. Its retained result-file SHA256 is `88fd7493e52521e6e714208423f719c452f3092254322b81df3ce008feedcd76`. The qualified executable is stored as the immutable Git blob at reviewed commit `eed30b677f707a24e75127323fa462a1693bbbe7`; `source/restore_search_adapter.py` restores it to an output path outside the source tree and verifies SHA256 `66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f`.

## Synthetic capture qualification

The five-input synthetic rehearsal ran the same seed and fixture with tracing on and off, with a fixed budget of 128 candidate evaluations in each arm. The actual trace file contained 128 ordered fit records; `trace_dropped` was zero. The trace-off arm reported zero trace records and created no trace file. The result and work counters matched exactly:

| Counter | Trace on | Trace off |
|---|---:|---:|
| Candidate evaluations | 128 | 128 |
| Training loss attempts | 1,279 | 1,279 |
| Fitting loss attempts | 1,279 | 1,279 |
| LM objective evaluations | 1,260 | 1,260 |
| LM Jacobian evaluations | 575 | 575 |
| LM arithmetic operations | 371,396 | 371,396 |
| Attempted / published generations | 0 / 0 | 0 / 0 |
| Best generation | 0 | 0 |
| Stop | `evaluation_budget` | `evaluation_budget` |
| Best equation | `((sin(x0) + x3) * 0.60017769389940978)` | same |
| Training MSE | 0.15925210692387554 | same |

The trace-on file SHA256 is `679eba631a5f01c8e003c6200be8946fe7bc008980eea6227605ca4826e18aa4`.

The forced-timeout run used its own `forced-timeout/` snapshot directory. Its process was killed after 20.018392 seconds. The latest committed snapshot was generation 160, identified as `run_id: forced-timeout`; its snapshot commit record states it was durably available at 19.964368789 seconds from child launch, before the outer cutoff. The snapshot file is retained at `outputs/synthetic-qualification-02/runner-work/capture-qualification/forced-timeout/snapshots.jsonl`. That run's trace file contains 20,642 records. Because the process was killed before it wrote a result, its final dropped-record counter and candidate-evaluation counter are unavailable; they are not inferred from the partial trace.

## Synthetic runner-to-aggregator check

The synthetic fixture used five anonymous inputs and the nonconstant law `y=x0`. Training and assessment x0 values were disjoint for both controls. Four actual adapter calls (two controls × two synthetic seeds) each completed 128 candidate evaluations and selected `x0`.

The actual runner candidate files were passed unchanged into the verifier, scorer, and aggregator. An independent AST evaluator recomputed every training and assessment prediction and MSE from the returned equation and source rows. All four training and assessment MSE values were zero and agreed with the pipeline records. Replacing the returned equation with zero yields assessment MSE `1.5833333333333333` for synthetic-a and `7.5` for synthetic-b, so the former zero-model shortcut fails both controls.

The first end-to-end attempt is retained at `outputs/synthetic-qualification/`. Its adapter runs and capture checks completed, but the verifier stage could not write its status file because the disposable work directory had not been created. Revision 02 creates stage directories before writing; the separate retry at `outputs/synthetic-qualification-02/` completed runner, verifier, scorer, aggregator, and independent recomputation with status `passed`.

The exact CSV bytes consumed by the adapters are stored losslessly as `.csv.gz` to keep CRLF bytes intact while avoiding text-diff line-ending ambiguity. `outputs/CSV-ARCHIVE.json` records each original CSV path, raw SHA256, compressed SHA256, and restoration path. All listed compressed files were decompressed and byte-compared before archiving.

For the passing revision-02 checks, known completed synthetic work totals 896 candidate evaluations: 128 for the CLI regression, 256 for the trace-on/off arms, and 512 across four runner-to-aggregator adapter calls. Their reported child CPU sums to 0.128894 seconds. The forced-timeout process's candidate and CPU counters are unavailable after external termination; its partial trace contains 20,642 records. These figures are synthetic qualification work, separate from the six target slots and from the preserved original ledger charge. The preliminary synthetic attempt also completed 768 known evaluations (256 fixed-work trace arms and four 128-evaluation candidate exports) before its verifier-status-directory error; its outputs remain preserved separately.

## Original charge, lifetime budget, and continuation admission

The original bounded package SHA256 is `91d653d29f70fb38e276f5d2ba247d10bc2b459083b4d7d399131644d764eb59`. Its immutable ledger still records one reserved and completed `preflight-runner` invocation with status `nonzero_exit`, no pending invocation, `qualification_status: preflight_pending`, charged CPU `3.270748` seconds, and charged wall `3.457821400021203` seconds. The failure receipt and event-chain head are unchanged. No target invocation was reserved; its target search work remains zero.

The live lifetime ceiling is 13 invocations, 1,800 CPU-seconds, and 1,800 wall-seconds. One invocation is already spent; its preserved charge is 3.270748 CPU-seconds and 3.457821400021203 wall-seconds. The continuation accepts the four passed synthetic qualification stages already evidenced in this revision: actual CLI/config-path regression; fixed-work trace-on/off parity; the four-call synthetic runner-to-verifier-to-scorer-to-aggregator pipeline with independent prediction/MSE recomputation; and forced-timeout own-run snapshot recovery. These remain separately recorded qualification work, not new lifetime invocations. The killed timeout's CPU and final evaluation counters remain unavailable.

The continuation must run six searches and three post-search stages (verifier, scorer, aggregator): nine additional invocations, ten total lifetime invocations, leaving three. Its available cumulative CPU and wall budgets before new charges are 1,796.729 CPU-seconds and 1,796.5421785999788 wall-seconds. The six target slots reserve 702 worker CPU-seconds and at most 720 startup-inclusive outer wall-seconds (six times 120); verification/scoring/aggregation and coordinator overhead must fit inside the remaining explicit lifetime budget. No new target invocation has been reserved.

`successor-program` currently refuses this charged predecessor, while the existing `continuation_plan` is fixed to a 49-invocation finite-domain campaign. The requested supported charged-ledger continuation is still awaiting a separate gate review and live-admission authorization. Until both happen, no target command can be issued safely. The exact predecessor identity/head and charge are recorded in `plan/CONTINUATION_REVIEW.md`; the live ledger has not been altered.

## Target slots

| Task | Seed | Status | Candidate evaluations | CPU / wall | Result |
|---|---:|---|---:|---|---|
| I.13.12 | 202612061 | not launched | 0 | 0 / 0 | unknown |
| I.13.12 | 202612062 | not launched | 0 | 0 / 0 | unknown |
| I.13.12 | 202612063 | not launched | 0 | 0 / 0 | unknown |
| I.12.11 | 202612061 | not launched | 0 | 0 / 0 | unknown |
| I.12.11 | 202612062 | not launched | 0 | 0 / 0 | unknown |
| I.12.11 | 202612063 | not launched | 0 | 0 / 0 | unknown |

Target-search total: **0 of 6 searches; 0 candidate evaluations; 0 target CPU-seconds; 0 target wall-seconds**. These totals exclude synthetic qualification and preserve the original 3.270748 CPU-second / 3.4578214 wall-second failed admission charge above.

Production defaults are unchanged. No scientific conclusion about either missed law is supported yet.
