# Nonlinear full-pool continuation

This folder contains the frozen continuation addendum, bounded runner and unit tests, offline reconciliation/scoring-input tools, the complete result report, and sanitized continuation records. It makes no production changes.

## Result at a glance

The full eligible-term `SdivScale` policy outscored the top-32 policy at the joint training/interpolation `1e-12` endpoint: **60/80 vs 14/80 scheduled**, with 46 wins, 0 losses and 34 ties (`p = 2.8422e-14`). Per-family scheduled counts were log/radical **38/40 vs 8/40** and exponential product **22/40 vs 6/40**. Wider assessment medians and invalid predictions also favor full-pool selection. However, the original failed wrapper for log/radical ID `2026129401` remains missing, and the frozen continuation addendum requires complete coverage for formal final fixed-work acceptance. The decision is therefore **inconclusive / not accepted**, not a pass. No missing run was retried.

See [REPORT.md](REPORT.md) for per-family thresholds, paired uncertainty, fixed-work results, costs, controls, mathematical witnesses, gate-by-gate assessment and limitations. The result is a numerical fitting result; no output was proved mathematically equivalent.

## Reproduction and integrity checks

The assignment reference is `73d2a8c3a039856c1d7bd3b2a5d32b432c2354d4`. The prior result branch at `16691cc39b17a673a8d580285fee03c08d7d4514` holds the unchanged original archive. Its Git blob is `3b112988ffa2c9efd819721b70a4367558a5d6e9`; the archive SHA-256 is `4832471acb3ca66f155b90ec1ad765a4126b12244635bcd1640fc7de464d9cfb`.

The continuation archive SHA-256 is `ecf4e3491de540712295c951fac9df4ea9cf5c636f7352baeaa3ea82fae50355`. It contains new and resumed stage outputs, raw scorer input/output, all 1,187 candidate/control score rows and interval-witness rows, accounting, failure records and machine-readable summaries. The archive includes only regular files; generated symlinks to temporary work paths are omitted. It deliberately omits the 189 MiB extracted copy of prior raw data; the old raw archive is preserved on the prior investigation branch and read by the offline summarizer.

Example using disposable local paths:

```sh
D=benchmarks/engineering/nonlinear_confirmation_continuation_20261224
P=/path/to/prior-results/benchmarks/engineering/nonlinear_full_pool_replay_20261224
OUT=/tmp/nonlinear-continuation-replay
mkdir -p "$OUT"
tar -xzf "$D/continuation-raw.tar.gz" -C "$OUT"
python3 -B "$D/test_continuation.py"
python3 -B "$D/test_audit.py" "$P"
python3 -B "$D/audit.py" "$P" | cmp - "$D/partial.json"
python3 -B "$D/summarize_continuation.py" \
  --retained "$P/fresh-confirmation" "$OUT"
```

The final command independently validates candidate-to-raw expression/score bindings, recomputes paired/family/threshold summaries, and loads the unchanged prior archive into the disposable output folder when absent. Its summary should match the archived `analysis/summary.json` except for the machine-specific `analysis-runtime.tsv` measurement. **Do not execute `continuation.py` against the published IDs to reproduce this report**: it is the one-shot numerical runner and would repeat consumed work. The original reportable raw records are already present in the archive.

The pinned C++ binaries were built Release/strict-FP from trace source revision `fec7d48342e081314035a360cc64a17eaf7210b6`. The focused contract executable passed. The Python wrapper tests passed (5 tests), the retained audit tests passed (7 tests), and the audit JSON matched byte-for-byte. The archived continuation summary is strict JSON (non-finite missing-as-infinity values are encoded as strings).

## Accounting

The continuation meter reports 45.333249 process-CPU seconds and 44.407905 elapsed seconds, including the conservative four-second pre-meter charge recorded in the addendum. This is within the newly authorized 180/360 seconds. Compilation is separately accounted. The prior 1,200.288636-second charged accounting is unchanged and separately reported; no claim is made about the unknown true aggregate CPU from the prior stage.

The initial safe-extraction preflight failed on an archived symlink. It was recorded, charged in the pre-meter allowance, and the extractor was changed to omit links while still rejecting unsafe paths. The original temporary failed output and old branch evidence were not modified. The successful continuation used a separate output directory. See `preflight-failures.tsv` and the archived `failures.tsv`.
