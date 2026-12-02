# Build, qualification, and replay

The study starts from fetched `origin/main` at `ff1e91d45a9caf1a5826664d029cbf6f367cddb7`. All commands below are rooted at a clean worktree of that revision; the evidence branch adds only `research/three_framework_benchmark_20261201/`.

## Build and inputs

```sh
python3 research/three_framework_benchmark_20261201/source/generate_data.py
mkdir -p out

g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  research/three_framework_benchmark_20261201/source/run_genetik.cpp \
  -o out/three-framework-genetik
```

The generator was run with Python 3.12.3 and NumPy 1.26.4. It must complete before reading its CSV files. The frozen split CSVs and their hashes are committed under `inputs/`; generated copies are byte-identical.

Use the pinned D7 environments recorded in `env/environment-lock.json`. The PySR Python requirements are `docs/d7/environments/pysr-python-requirements.txt`; its Julia `Project.toml` and complete `Manifest.toml` are copied under `env/julia-project/`. The retained D7 runtime is Julia 1.10.3. The PyOperon requirements are `docs/d7/environments/pyoperon-python-requirements.txt`; its pinned source/core revisions and built extension hash are in the same lock record. The original D7 acquisition and aarch64 build adaptation remain documented in `docs/d7/BENCHMARK_PROTOCOL.md` and `docs/d7/pyoperon-gcc-adaptation.patch`.

For an already prepared D7 checkout, set the three runtime paths in `plan/freeze-record.json` to the corresponding absolute paths for its pinned PySR/Operon interpreters, Julia executable/project, and Julia depot. These path bindings do not alter protocol bytes, adapter code, or data. The committed freeze record contains the exact paths used for this run.

## Synthetic qualification

The final synthetic rehearsal uses only `inputs/synthetic.csv` (`y=0.25+0.6*x0`, 48 rows; its hash and complete command receipts are in `logs/preflight/`). Each actual command was pinned to CPU 0 with a 120-second wall limit and 6 GiB process-tree memory limit; the target adapters use a 20-second internal search stop. The independent export verifier reproduced all three model outputs. PyOperon’s exported string agrees with its native public tree evaluator within `rtol=2e-7, atol=2e-7`; the difference is from its float32 prediction path. A separate bounded command invokes the verifier in deliberate failure mode and returns exit code 1. Earlier adapter failures and timeout attempts are preserved in the same directory.

## Frozen target replay

The protocol and adapters were committed before any target search, then `plan/freeze-record.json` pinned the exact assessor bytes, input hashes, executable, and external D7 environment artifacts. Target commands are launched serially by the existing D7 `docs/d7/supervise_run.py`, through `source/run_screen.py`:

```sh
python3 research/three_framework_benchmark_20261201/source/run_screen.py
```

The runner checks protocol/source/input hashes and the protocol commit ancestry before launching. It passes each fitter only the corresponding training CSV. It never opens a held-out CSV. The returned expressions and all 18 process records plus two separate control records are written to `outputs/frozen-winners.jsonl`, whose SHA is written before the offline assessor reads held-out inputs:

```sh
python3 research/three_framework_benchmark_20261201/source/assess_frozen.py
python3 research/three_framework_benchmark_20261201/source/aggregate.py
```

`assessment.jsonl` and `results/SCORECARD.md` are derived outputs. No fitter is rerun by the assessor or aggregator.

For the additive corrected-assessment scorecard, use the saved assessment and verify its rendered node counts without rerunning any fitter or assessor:

```sh
python3 research/three_framework_benchmark_20261201/source/aggregate_bounded.py
python3 research/three_framework_benchmark_20261201/source/verify_scorecard_nodes.py
```
