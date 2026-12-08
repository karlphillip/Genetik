# PR #110 missed-law search diagnosis: corrected current report

The current analysis uses the six saved PR #110 target captures and a disposable synthetic supervisor diagnosis. Read [revision 04](revision_04/REPORT.md) for the corrected six-capture component analysis, the reciprocal matcher regressions, snapshot score diagnostics, capture limits, reused synthetic supervisor measurements, and evidence manifest. It preserves the original reports and does not rerun targets.

The original admission-refusal report follows unchanged below; its bytes are also preserved at [REPORT.initial.md](revision_03/REPORT.initial.md).

## Status

The six-run diagnosis did not reach target execution. The mandatory bounded synthetic admission stage failed on its first invocation, so there are no new observations for I.13.12 or I.12.11, no new winners, and no held-out scores. No recommendation about which part of ordinary search to change is supported by this attempt. The diagnosis remains unresolved.

The frozen target plan was for the existing #109 Genetik configuration and splits, two tasks in this order (`feynman_I_13_12`, `feynman_I_12_11`), and seeds `202612061`, `202612062`, `202612063` per task. It allowed exactly six target searches at up to 120 seconds each including startup, with 110 seconds internal graceful-stop time and a 117-second bounded worker ceiling plus supervisor reserve. No target run was reserved or launched. `outputs/raw/` has no target-run directories.

## Why admission failed

The synthetic runner successfully generated its five-input CSV, then the adapter exited before search setup with `adapter_error=unexpected training header`. The adapter parses the seven-line run configuration into `config`, but calls `readRows(argv[2])`; `argv[2]` is the configuration path. It must read the training path held in `config.training`. This is a research-adapter defect, not evidence about either target task.

The bounded runner recorded the failed `preflight-runner` invocation under protocol SHA256 `91d653d29f70fb38e276f5d2ba247d10bc2b459083b4d7d399131644d764eb59`. Its target wall time was 0.457821 seconds and charged wall time was 3.457821 seconds, including the reserved supervisor allowance. Target CPU was 0.407868 seconds and charged CPU was 3.270748 seconds. The failure consumed one of the protocol's 13 invocation slots. The ledger has no pending invocation and remains `preflight_pending`; `verify-program` reports `incomplete` with one `nonzero_exit` receipt.

The qualification stopped during the first fixed-work, trace-on rehearsal. Thus the planned 128-evaluation trace-on/off parity and forced-timeout/latest-snapshot checks were not completed. No trace, snapshot, candidate output, or qualification receipt was produced. The exact stderr, reservation, receipt, frozen inputs, synthetic inputs, and ledger state are retained under `outputs/qualification/failed-admission/`.

After the refusal, hosted CI identified a formatting issue in the optional trace hook. The changed lines were formatted on the PR branch. The exact pre-format `ConstantFitting.hpp` bytes used by the frozen adapter are retained as `outputs/qualification/failed-admission/ConstantFitting.hpp.preformat` (SHA256 `263d6af0991afcde03f6f227a418be536f31a23c14cdc468aece76b6c39eb79e`). The frozen protocol points to that hash at the source path, so the current formatted header no longer matches its pinned input. The consumed protocol cannot be reused.

## Evidence and limits

The source commit is `a877a41b9ec34dc8c2e8d7509f2283c1545a569f`, fetched from `origin/main` into the task worktree before preparation. The two #109 training and held-out splits and their hashes are listed in `inputs/source-manifest.json`; target manifests expose training paths only. `plan/PRETARGET_FREEZE.json` and `plan/freeze-record.json` preserve the planned settings and work limits. `plan/bounded-program-protocol.json` is the exact frozen protocol. The one failed admission launch and its measured resources are not target-search work.

No symbolic scan, subtree assessment, domain-divisor check, or held-out scoring was run. For both tasks, stage of whole-law appearance, strongest partial expression, retention, final selection, valid accurate candidate losses, trace coverage, dropped trace count, and held-out recovery are all **unknown** because target search did not start. No claim can be made from #109's earlier benchmark about these new diagnostic runs.

## Next step

Correct the adapter to load `config.training`, rebuild it, and perform a newly frozen synthetic qualification that demonstrates five-input capture, fixed-work tracing-on/off parity, and recovery of the last on-time snapshot after forced timeout. The consumed bounded protocol must not be reused for a retry. A separately reviewed continuation authorization is required before any replacement qualification or target search is admitted. After that gate passes, launch the six predeclared target slots and apply the frozen offline symbolic and held-out assessment rules. Production defaults remain unchanged.
