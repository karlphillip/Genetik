# Reproduction and bounded execution

Run from the study worktree at the recorded base SHA, with the D7 pinned environments described in `env/environment-lock.json` already provisioned.

## Build and split generation

```sh
python3 research/three_framework_benchmark_20261203/source/generate_data.py
python3 research/three_framework_benchmark_20261203/source/make_synthetic.py
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/three_framework_benchmark_20261203/source/run_genetik.cpp \
  -o out/three-framework-genetik-20261203
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/three_framework_benchmark_20261203/source/run_rational_control.cpp \
  -o out/three-framework-rational-control-20261203
python3 research/three_framework_benchmark_20261203/source/prepare_package.py
```

The target equations occur only in `source/generate_data.py` and `source/assess.py`; the protocol and all search configs contain task IDs, hashes, train paths, seeds, and settings only.

## Freeze and qualify before target launch

```sh
python3 scripts/research_execution.py freeze-program \
  --protocol research/three_framework_benchmark_20261203/plan/bounded-program.json \
  --destination research/three_framework_benchmark_20261203/frozen-program
python3 research/three_framework_benchmark_20261203/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261203/frozen-program --phase preflight
```

The preflight invokes all three actual framework commands on the unrelated 64-row synthetic fixture. The fourth preflight stage independently evaluates each exported equation on the training rows and compares the results with the framework's public prediction vector. The campaign driver refuses target launches unless this qualification passes.

## Target searches and post-selection assessment

```sh
python3 research/three_framework_benchmark_20261203/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261203/frozen-program --phase target
python3 research/three_framework_benchmark_20261203/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261203/frozen-program --phase final
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/three_framework_benchmark_20261203/frozen-program
```

Target winner freezing, held-out scoring, aggregation, and package checks each run as separately budgeted slots of the same program ID. No fitting occurs in the assessor. The process ledger charges each worker plus its reserved supervisor allowance; the final `study-ledger` snapshot also records the external `verify-program` check and its measured CPU/wall time.
