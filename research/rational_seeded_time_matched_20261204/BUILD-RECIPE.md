# Build and offline verification

The study used the public headers from base SHA `f33e9dcf30d9963dab723be90b58348124df8f65` and GCC 13.3.0 with `-std=c++20 -O3 -DNDEBUG -pthread`. From the repository root:

```sh
mkdir -p out/rational-seeded-time-matched-20261204
g++ -std=c++20 -O3 -DNDEBUG -pthread -I genetik \
  research/rational_seeded_time_matched_20261204/source/search_adapter.cpp \
  -o out/rational-seeded-time-matched-20261204/search_adapter
sha256sum out/rational-seeded-time-matched-20261204/search_adapter
```

Expected executable SHA-256: `5a96f307e3bc36f67c0a77510ba40514af291bbb51a04ed75c97b7606c4160e5`. The archived binary is `binaries/search_adapter.gz`.

The default offline evidence check is read-only:

```sh
python3 research/rational_seeded_time_matched_20261204/source/verify_evidence.py
```

To verify live bounded receipts against the local process ledger:

```sh
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/rational_seeded_time_matched_20261204/frozen
```

The first command verifies committed hashes, independently rescores frozen equations, and cross-checks paired decisions. The second requires the machine's process-ledger state.
