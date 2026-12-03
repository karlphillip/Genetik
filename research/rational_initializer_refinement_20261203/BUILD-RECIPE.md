# Build and evidence verification

From the repository root at base `e5dd724e89623babe42398eeebf2db56c48e93a2`:

```sh
g++ -std=c++20 -O0 -pthread -I genetik \
  research/rational_initializer_refinement_20261203/source/search_adapter_v2.cpp \
  -o /tmp/genetik-rational-initializer-refinement-v2
sha256sum /tmp/genetik-rational-initializer-refinement-v2
python3 research/rational_initializer_refinement_20261203/verify_evidence.py
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/rational_initializer_refinement_20261203/frozen-v2
```

The four frozen runs must not be replayed as evidence verification. The v2 protocol records the original binary digest and each receipt. The stored executable copy in `binaries/` should hash identically to that record. `source/assess.py` is the frozen independent numeric assessor. `source/enrich_assessment.py` derives the retrospective exact-decimal degree and original-divisor checks from the frozen equations; it does not fit or search.
