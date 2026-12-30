# ARM64 intercept-preservation experiment

This benchmark tests one post-refusal profiled-intercept LM retry while preserving the original N result. It is benchmark-only and does not change Genetik code or defaults.

The input handoff is `investigation/intercept-preservation-audit-20261230` at `4a6b3e3d1f994c133735a36064ae89c189d8ab79`. Its predecessor refusal-attribution materials are from `investigation/guarded-upstream-attribution-20261230` at `51d63717bf90852e37ee81333d1177252eb7b746`; this branch preserves the full source bundle under `attribution_source/`, retains its original content hashes, and uses a sanitized relative-path checksum file. The exact pre-run protocol and one-shot schedule were frozen in commit `8ffef9621a2950b78ee3240efb28bb1762859725`. The schedule digest is `a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d`.

The prospective panel has completed once: 256 datasets, 768 fitting calls, with the frozen N/S/U schedule. The authoritative results and the post-fit scoring corrections are documented in [REPORT.md](REPORT.md). No Genetik production header or source was changed.

## Reproduction and audit

Fetch the pinned dependencies directly from GitHub. From the repository root:

```bash
set -euo pipefail
for branch in \
  investigation/intercept-preservation-audit-20261230 \
  investigation/guarded-upstream-intercept-20261230 \
  investigation/guarded-upstream-attribution-20261230 \
  investigation/ambiguity-confirmation-20261229; do
  git fetch --no-tags origin "refs/heads/$branch"
done
git fetch --no-tags origin main
d=benchmarks/engineering/intercept_preservation_arm64_20261230
build=$(mktemp -d)/build
bash "$d/build.sh" "$build"
python3 -B "$d/tests.py"
python3 -B "$d/smoke.py" "$build"
python3 -B "$d/verify_binary64.py" "$build/worker"
python3 -B "$d/replay.py" "$build/selector_test" "$(mktemp -d)/replay"
```

Compare the archived replay directory with `derived/`. Reproduce the pinned upstream attribution into a new temporary directory and compare its `summary.json` and `refusals.csv` byte-for-byte with `attribution_source/`. Verify source and artifact hashes with `sha256sum -c` from the directory in which each manifest's relative paths are based.

The scheduled fitting command below is retained for transparency, but its exact 256-case schedule has already been consumed. Do not execute it as part of this qualification again. Fitting was run once, serially, at the pre-run commit. The scorer was run again only to correct post-fit artifact and subgroup metadata; it never sends data back to the fitting worker.

To audit the published outcomes without any searches:

```bash
d=benchmarks/engineering/intercept_preservation_arm64_20261230
python3 -B "$d/audit_results.py" \
  "$d/schedule.json" "$d/results/training.jsonl" \
  "$d/results/scores.jsonl" "$d/results/verification.json" \
  --prior-scores "$d/results/scores-pre-audit.jsonl"
python3 -B "$d/analyze.py" \
  "$d/results/training.jsonl" "$d/results/scores.jsonl" \
  /tmp/intercept-summary.json /tmp/intercept-cases.csv
```

The initial scoring implementation rejected a legitimate repeated fixed-boundary assessment artifact for two cases with the same generating equation. It also omitted root-offset metadata on refusal rows. Neither issue changed fitting or selection. The final scorer permits assessment-to-assessment duplication while continuing to reject duplicate splits within one case and all training/assessment overlap. It attaches root-offset classification to refused outcomes, so refused N cases are not misclassified as zero-offset. `scores-pre-audit.jsonl`, the initial aggregate outputs and timing logs are retained and labeled as non-authoritative. The final scoring records and summary were regenerated with the corrected checks. A result comparison confirms that all previously scored expressions, MSEs, binary64 counts, proof dispositions and interval witnesses remained unchanged.

## Data flow and limits

The runner constructs each synthetic target only to generate the 128 training rows and sends only those rows, the policy and the scheduled draw to its child. It does not send target strings, held-out rows, identity classifications or scores into fitting. After the complete training log is written, the separate scorer creates 128 training, 256 interpolation, 256 outside-box and 27 boundary observations. Training/interpolation/outside strict recovery requires finite MSE `<= 1e-24` on each split; boundary error is reported separately. Mathematical identity uses the pinned exact-rational checker. Non-proven cases are challenged with an outward-rounded interval witness on `[-1.4,1.4]^3`. Binary64 prediction equality is scored separately and is not treated as proof.

All three policies use one strict-FP Release worker serially. Each child has 3 CPU seconds, 10 elapsed seconds and 512 MiB address space. The scheduled outer fitting limit is 600 process-tree CPU seconds and 900 elapsed seconds. Scoring plus analysis has a separate 180 CPU / 360 elapsed seconds allowance. The runner refuses output overwrite and makes no fit retry.

## Evidence files

- `PLAN.md`: pre-run frozen policies, acceptance criteria, statistical methods and resource ceilings.
- `schedule.json`: fixed 256-case schedule with pinned SHA-256.
- `results/training.jsonl`: all 768 raw fitting outputs, run bindings, attempts, profiling counters and per-child CPU/elapsed/RSS.
- `results/scores.jsonl`: final 1,024 N/S/U/N-prefix score rows, independent MSE, mathematical proof/witness and binary64 counts.
- `results/cases.csv`: paired per-case summary.
- `results/summary.json`: family/grid results, paired tests, Holm adjustment, bootstrap intervals and acceptance decision.
- `results/verification.json`: separate audit of identities, witnesses, bindings, caps and paired counts.
- `results/*pre-audit*`: preserved outputs from the scoring/aggregation correction sequence. These are not final results.
- `results/SHA256SUMS` and the top-level `SHA256SUMS`: checksums for the complete sanitized package.

The original archived 241-case replay is under `derived/` and is never overwritten. The upstream refusal inputs and attribution source are kept under `attribution_source/`.
