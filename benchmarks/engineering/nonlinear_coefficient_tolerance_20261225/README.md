# Nonlinear coefficient tolerance diagnosis

This is a post hoc, fixed-work replay of the 79 observed cases from the nonlinear full-pool continuation. It changes no production code and runs no evolutionary search. The frozen plan is in [PLAN.md](PLAN.md); the detailed interpretation and limitations are in [REPORT.md](REPORT.md).

The raw arm records, per-start fit histories, frozen pair lists and runner accounting are in [`nonlinear-tolerance-raw.tar.gz`](nonlinear-tolerance-raw.tar.gz). `results/` contains the exact rescore rows, interval witness rows, native boundary check rows and deterministic JSON summary. The prior 19 MB and 3.7 MB input archives were not duplicated or modified; their hashes and source commits are pinned in the plan.

## Replay from the pinned inputs

Use the Jetson toolchain and a clean scratch directory. The supplied `stage_probes.py` checks the pinned probe and refinement source hashes before generating each arm. The command below builds serial strict-FP binaries. Compilation is separate from the numerical allowance.

```sh
R=/path/to/Genetik-worktree-at-518dbb1853c9598e67c26af2b73f223f7b995955
W=/path/to/this-results-branch-worktree
D="$W/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225"
P="$R/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
C="$R/benchmarks/engineering/nonlinear_confirmation_continuation_20261224"
B=/tmp/nonlinear-tolerance-build
mkdir -p "$B"
python3 -B "$D/stage_probes.py" "$D/pinned-source" "$B/variants"
cmp "$B/variants/base.cpp" "$D/pinned-source/probe_fresh.cpp"
for arm in base gradient step both; do
  g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
      -I"$W/genetik" -I"$D/pinned-source" "$B/variants/$arm.cpp" -o "$B/$arm"
done
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
    -I"$W/genetik" "$D/domain_batch.cpp" -o "$B/domain_batch"
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
    -I"$W/genetik" "$D/domain_contract.cpp" -o "$B/domain_contract"
"$B/domain_contract"

python3 -B "$D/run_replay.py" \
  --fresh "$P/fresh-confirmation-raw.tar.gz" \
  --continuation "$C/continuation-raw.tar.gz" \
  --probe-dir "$B" --output "$B/raw"
python3 -B "$D/summarize_replay.py" \
  --raw "$B/raw" \
  --fresh-archive "$P/fresh-confirmation-raw.tar.gz" \
  --continuation-archive "$C/continuation-raw.tar.gz" \
  --probe "$B/base" --witness "$D/witness.py" \
  --diagnose "$D/diagnose.py" --domain-check "$B/domain_batch" \
  --output "$B/results"
python3 -B "$D/test_results.py" "$B/results/summary.json" "$B/raw"
```

`run_replay.py` refuses an existing output directory unless `--resume` is explicit. On the original execution, 2026129527's original slot file was in the fresh archive while its cap and completed fit history were in the continuation archive. The runner binds that split provenance directly. Archive links are never extracted or followed; required members must be regular files. One prior runner stopped after 260 completed arm calls at this input mapping. The complete raw output retained those 260 calls, and resumption executed only the remaining 56. No candidate fit or ID was retried.

`summarize_replay.py` checks score equality against the unchanged native probe, applies the pinned interval counterexample checker after selection, evaluates the two frozen wrong-law controls, and checks selected candidates at the center/faces and zero-axis points in C++. `--reuse-diagnostics` uses already-created rescore, witness and domain records for summary-only code changes.

## Independent source checks

The probe staging script verifies SHA-256 for `pinned-source/probe_fresh.cpp` and `assembly_refine.cpp`. The base staged file must compare byte-for-byte to the pinned probe. The LM configuration defaults are in `genetik/LevenbergMarquardt.hpp`. The included signed-zero reproducer exercises the known 2026129513 division-domain defect; it is retained as a boundary regression and was not corrected by this fitting-only investigation.
