# Adapter and evidence reproduction

The search adapter was compiled from the frozen source against the base SHA in
the study protocol:

```sh
mkdir -p out/rational-initializer-selected-model-20261203
g++ -std=c++20 -O0 -pthread -I genetik \
  research/rational_initializer_selected_model_prospective_20261203/source/search_adapter.cpp \
  -o out/rational-initializer-selected-model-20261203/genetik-study
```

The protocol pins the resulting binary hash, adapter source, CSVs, settings, and
run order. Budget qualification is synthetic-only and uses the byte-pinned
launcher and 3,800-unit lock in `closure/future_workflow/`. The target runs
were each dispatched once with `scripts/research_execution.py run-program`
against the frozen package. They should not be replayed as part of evidence
verification.

After winners were frozen, the bounded scorer assessed offered expressions and
final winners. `source/derive_assessment.py` independently derives the scorecard
from those frozen outputs; `source/verify_evidence.py` checks hashes, scores,
source-divisor classifications, and recomputes paired decisions without
writing files.
