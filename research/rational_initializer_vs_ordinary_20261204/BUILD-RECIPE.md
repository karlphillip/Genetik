# Build and verify

The study used the public headers at base SHA `267ffb1f4ea5859f6779df3d8ebdb46cdc679475`, compiled with g++ 13.3.0 and `-std=c++20 -O0 -pthread`. From the repository root:

```sh
mkdir -p out/rational-initializer-vs-ordinary-20261204
python3 - <<'PY'
import gzip
from pathlib import Path
src = Path('research/rational_initializer_vs_ordinary_20261204/binaries/genetik-search.gz')
out = Path('out/rational-initializer-vs-ordinary-20261204/genetik-search')
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(gzip.decompress(src.read_bytes()))
out.chmod(0o755)
PY
sha256sum out/rational-initializer-vs-ordinary-20261204/genetik-search
```

The expected executable SHA-256 is `9d9946bf4112a8b1570ad02903a82f5278081295db9f47f5fe1c25b164cc0a8e`. To rebuild rather than extract the archived executable:

```sh
g++ -std=c++20 -O0 -pthread -I genetik \
  research/rational_initializer_vs_ordinary_20261204/source/search_adapter.cpp \
  -o out/rational-initializer-vs-ordinary-20261204/genetik-search
```

The target package pins that executable and the original bounded runner paths. Do not replay its frozen run IDs. Run the path-independent offline assessment with:

```sh
python3 research/rational_initializer_vs_ordinary_20261204/source/verify_evidence.py
```

On the original machine with its process ledger present, verify bounded receipts with:

```sh
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/rational_initializer_vs_ordinary_20261204/frozen
```

The read-only copy of that ledger is in `results/ledger-snapshot/`; its files and all receipts are covered by `EVIDENCE-SHA256SUMS`.
