# Reproduction metadata

Frozen source base: `50024c2c298204a751395233fb50cd406bc7a8b9`.

The target binary was compiled from `run_genetik_search.cpp` with a temporary target-blind trace patch, whose exact source diff is `trace-instrumentation.patch`:

```sh
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread \
  -DGENETIK_RATIONAL_TRACE=1 -I genetik \
  research/rational_discovery_diagnosis_20261130/run_genetik_search.cpp \
  -o out/rational-discovery-diagnosis-20261130/genetik-rational-search
```

The target binary SHA256 was `bc13d3b9a8951b28732734010a7a90e01ee170c408416b00bacc18d62520d9c3`. Each admitted campaign search used the bounded `research_execution.py run-program` runner with the protocol-bound runner stage, 117-second outer cap, one CPU, and 8-second supervisor CPU allowance. The frozen protocol specified the 114-second internal stop. The captured stderr is in each candidate output's `trace_compressed_b64` field; the bounded stage compressed and marked complete all eight traces.

The preflight directory and four preflight receipts are retained here. Both preflight entries used `preflight_stub`: they exercised the actual package runner, verifier, scorer, and aggregator stage wiring on disposable synthetic inputs, but skipped the instrumented C++ search executable and rational-control exporter. This was pipeline-stage rehearsal only, not executable qualification. Target outputs were frozen before retrospective held-out assessment. No target run or fitter control was repeated during the postmortem.
