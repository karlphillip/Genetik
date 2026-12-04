# Reproducing the synthetic qualification

This procedure uses the synthetic qualification inputs in this directory and the D7 pinned PySR/PyOperon environments. It does not read or create any benchmark target data. The frozen v3 package has already consumed its write-once ledger slots; after merge, use the saved receipts and `verify-program` rather than relaunching them.

From a clean checkout at base `d5b637a839cdc27a0ca423839a07da0abfb0f66a`, build and freeze before running any qualification process:

```sh
mkdir -p out
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/three_framework_qualification_20261204_v3/source/run_genetik.cpp \
  -o out/three-framework-qualification-v3-genetik
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/three_framework_qualification_20261204_v3/source/run_rational_control.cpp \
  -o out/three-framework-qualification-v3-rational
python3 research/three_framework_qualification_20261204_v3/source/generate_inputs.py
python3 research/three_framework_qualification_20261204_v3/source/prepare_package.py
python3 scripts/research_execution.py freeze-program \
  --protocol research/three_framework_qualification_20261204_v3/plan/bounded-program.json \
  --destination research/three_framework_qualification_20261204_v3/frozen-program
```

Then invoke each run exactly once and in the frozen `phase_plan` order. The first six are synthetic framework/control/semantics/capture checks; the remaining four freeze, score, aggregate, and verify:

```sh
for run in qual-genetik qual-pysr qual-pyoperon qual-rational-control \
           qual-semantic-cases qual-capture-boundaries qual-freeze \
           qual-score qual-aggregate qual-verify; do
  python3 scripts/research_execution.py run-program \
    --protocol-dir research/three_framework_qualification_20261204_v3/frozen-program \
    --run-id "$run" || exit $?
done
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/three_framework_qualification_20261204_v3/frozen-program
```

All three search runs use one CPU core, request graceful stop at 100 seconds from launch, and are bounded by a 120-second outer wall limit. Their protocol reserves the existing eight-second supervisor CPU allowance. PyOperon receives `floor(remaining launch-clock seconds)` as integer `max_time`. The synthetic-only PySR configuration has a two-iteration native stop to return its selected hall-of-fame row and prediction vector inside the envelope. Its `predict` call uses the exact selected row index.

The rational fitter is a separately labelled control. Its public model prediction vector is stored under `public_model_predictions`; search adapters use `public_training_predictions`. The independent scorer accepts both formats and verifies model identity and predictions.

Do not rerun consumed slots or edit the frozen v1/v2/v3 packages. The original qualification receipts, raw PySR files, outputs, and per-attempt ledgers are retained alongside this guide.
