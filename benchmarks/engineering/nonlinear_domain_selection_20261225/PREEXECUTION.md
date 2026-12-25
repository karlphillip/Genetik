# Pre-execution qualification

- Pinned assignment: `c39c6ef3c55e4dac373b4edcd33fbf45e5fef691`.
- Results worktree base: `origin/main` / `28e9be6b5f930e6ea876e6fa4800df934cc769fb`.
- Inputs: G `5dee970c27ec0b82751a8c4c743ec1e52aca0c78`; C `518dbb1853c9598e67c26af2b73f223f7b995955`; T `eacb10ba445b04a2463d6d200517d5722959c8cb`.
- Production-header trees at G and current main compare byte-identically.
- `prepare.py` verified all pinned source digests and regenerated a schedule byte-identical to G's `schedule.tsv`.
- `stage.py` generated the guard, argument-tree, product and random variants from that verified source. No source was changed in the production checkout.
- Strict-FP build flags: `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`; compiler: `$(g++ --version)` recorded with result files. All eight native programs compiled. SHA-256 values are recorded in the results manifest.
- `contracts.cpp` passed. The Python harness tests passed (3 tests); syntax compilation passed.
- The README audit replay produced byte-identical `summary.json`, `stages.tsv` and `assessment-box-witnesses.jsonl`; it reports 360 supplemental witness dispositions (216 refits disproved, 71 ordinary disproved, one unresolved, 72 controls disproved). The adjacent audit tests passed (5 tests). The full audit took 8.660 wall seconds (8.034 user + 0.586 system, from the shell `time -p` record); this is charged to the authorized numerical allowance.
- No fresh data, search, fit, score or witness result was consulted to alter this plan. Executable ordering and resource caps are fixed in `run_five_arms.py` and `PLAN.md`.

## Build and run

After pinning G/C/T/D and extracting the archived input, use the commands in `JETSON_TASK.md`. The orchestration command is:

```bash
python3 -B run_five_arms.py --binaries "$B" \
  --archive "$B/archive/fresh-screen-20261225" \
  --schedule "$D/schedule.tsv" --out "$B/results"
```

The runner is serial, enforces per-child CPU limits and stops with reserve before crossing its cumulative allowance. The input archive is the immutable one from G; this branch preserves the new results rather than replacing that historical archive.
