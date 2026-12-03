# Reproduction

From the repository root at this task's base:

```sh
mkdir -p out/coefficient-refinement-20261203
g++ -std=c++20 -O0 -fno-fast-math -ffp-contract=off -pthread -I genetik \
  research/coefficient_refinement_20261203/diagnostic.cpp \
  -o out/coefficient-refinement-20261203/diagnostic
out/coefficient-refinement-20261203/diagnostic \
  > research/coefficient_refinement_20261203/results.jsonl
python3 research/coefficient_refinement_20261203/assess.py
python3 research/coefficient_refinement_20261203/test_assess.py
```

The protocol is documented before execution in `FROZEN_PROTOCOL.md`. The raw
JSONL is retained; the Python assessor reads it without modifying outputs.
It independently computes all six rational-tree scores from the returned
literal values and frozen equations.
