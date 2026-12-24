# Nonlinear refitting investigation

This is a benchmark-only investigation based on current `origin/main` at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. It preserves the exact supplied reference branch/commit in `reference-source/` and the fresh source, inputs, outputs, contract checks and per-seed records. No production headers or defaults were changed.

Read `PLAN.md` for the settings frozen before fresh trajectories. `REPORT.md` contains the results, acceptance assessment and limitations. The archived replay first reproduces the supplied four-trajectory observation, then the fresh 40-dataset screen tests selective LM, diversity, scale and random-control mechanisms.

## Jetson reproduction

Use a clean worktree of this branch on Linux with GCC, Python 3 and Git. The supplied archive replay script exports pinned repository objects to a new disposable build directory and checks its input hashes:

```bash
bash benchmarks/engineering/nonlinear_refit_budget_20261224/reference-source/replay.sh
```

Build the fresh diagnostic executables with strict optimized floating-point settings:

```bash
bash benchmarks/engineering/nonlinear_refit_budget_20261224/fresh/build.sh
```

Run the C++ contract tests and the independent interval witness tests:

```bash
build/refit_contract_tests
python3 -m unittest discover \
  -s benchmarks/engineering/equation_discovery_20261221/equation_witness \
  -p 'test_*.py'
```

The supervised fresh driver regenerates the predeclared traces, pair slots, deterministic ten-seed refit chunks, and post-selection assessments. It charges child process CPU, applies 30 CPU-second child limits, and stops before its 600 CPU-second / 1,200 elapsed-second envelope. It is intended for a fresh output directory (do not mix partial old output files with a new run):

```bash
python3 benchmarks/engineering/nonlinear_refit_budget_20261224/fresh/run_fresh.py
```

The complete archived and fresh outputs are already retained here. `fresh/screen-output/supervisor.tsv` records the first supervised screen, including the failed whole-screen refit attempt; `fresh/refit-chunks/supervisor.tsv` records the bounded successful chunks. `fresh/results/` contains the corrected analysis, independent score rows, and interval witness outcomes. `fresh/all-pair-slots.tsv` and `fresh/refit-chunks/all-refits.tsv` are the direct aggregate inputs. The 100-second conservative debit in the report covers earlier numerical work that ran before the final supervisor was installed.

## Output map

- `reference-source/`: supplied assignment, reference implementation, checksums and archived expected material.
- `archive-replay-raw.tar.gz`: byte-exact full independent Jetson replay output. The unpacked `archive-replay/` directory retains the concise result tables used by the report. Extract all raw files with `tar -xzf archive-replay-raw.tar.gz` from the experiment directory.
- `fresh/traces/`: immutable fresh evolutionary proposal traces.
- `fresh/screen-output-raw.tar.gz`: compressed, complete per-seed feature, screening, pair-slot and first-run supervisor output. Extract with `tar -xzf fresh/screen-output-raw.tar.gz -C fresh` to inspect it.
- `fresh/refit-chunks-raw.tar.gz`: byte-exact per-batch fit histories, frozen pairs, raw C++ tables and supervisor output. `fresh/refit-chunks/all-refits.tsv` is the parsed aggregate view with only the final empty TSV field delimiter omitted. Extract the archive from the experiment directory to inspect exact chunk output.
- `fresh/results/per-seed-thresholds.tsv`: all per-seed arms and numerical threshold outcomes.
- `fresh/results/paired.tsv`: paired win/loss/tie counts and exact paired p-values.
- `fresh/results/outside-assessment.tsv`: frozen held-out scoring and separate outside-box subset.
- `fresh/results/witness-inputs.jsonl`, `witness-results.jsonl`: independent mathematical counterexample inputs and outcomes.
- `fresh/results/arm-summary.tsv`: family/arm/mode summary.
- `fresh/screen-output/supervisor.tsv`, `fresh/refit-chunks/supervisor.tsv`, `fresh/results/assessment-cost.txt`: process accounting.

The interval witness checker is used as a sufficient disproof test only; a failed witness search would not prove identity. Numerical recovery is not symbolic equivalence.

`EVIDENCE.sha256` records checksums for the report, plan, primary raw tables, witness records, archived replay outputs and compressed raw screen directory. From this directory verify them with `sha256sum --check EVIDENCE.sha256`.
