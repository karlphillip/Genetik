# Reproduction on a fresh ARM64 host

Run from the root of this pinned investigation checkout. Use a new durable
`GENETIK_DATA_ROOT` and unique output names. Do **not** create either run
directory before `train`: the runner creates it exclusively. Never reuse a
partial directory or rerun a consumed ID. The records in `results/arm64/`
are the completed source-of-truth replay from this task.

```bash
set -euo pipefail
d=$PWD/benchmarks/engineering/nonlinear_identity_confirmation_20261228
bin=$PWD/build/benchmarks/nonlinear-identity-confirmation-arm64
parent=${GENETIK_DATA_ROOT:?}/nonlinear-identity-confirmation-20261228
primary=$parent/arm64-primary-$(uname -m)-fresh
control=$parent/near-grid-98000000-$(uname -m)-fresh
mkdir -p "$parent" "$bin/control"
test ! -e "$primary"
test ! -e "$control"
(cd "$d" && sha256sum --strict -c SHA256SUMS && sha256sum --strict -c EVIDENCE.sha256)
timeout 150 bash "$d/build.sh" "$bin"
export GENETIK_FIXTURES=$bin/fixtures
cd "$d"
timeout 60 python3 -B -m unittest -v test_audit test_runner
timeout 600 python3 -B confirm.py train "$GENETIK_FIXTURES" "$primary"
sha256sum "$primary"/{freeze.json,training.jsonl}
timeout 600 python3 -B confirm.py score "$GENETIK_FIXTURES" "$primary"
timeout 600 python3 -B confirm.py verify "$GENETIK_FIXTURES" "$primary"
python3 -B control/control.py prepare "$bin/control/fixtures.cpp"
timeout 150 g++ -std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Wpedantic -I"$(git rev-parse --show-toplevel)/genetik" \
  "$bin/control/fixtures.cpp" -o "$bin/control/fixtures"
timeout 600 python3 -B control/control.py train "$bin/control/fixtures" "$control"
timeout 600 python3 -B control/control.py score "$bin/control/fixtures" "$control"
timeout 600 python3 -B control/control.py verify "$bin/control/fixtures" "$control"
python3 -B arm64_audit.py --primary "$primary" --control "$control" \
  --primary-fixtures "$bin/fixtures" --control-fixtures "$bin/control/fixtures"
```

To audit the archived 306-case coefficient/identity study, use branch
`investigation/nonlinear-identity-audit-20261228` at
`8e2d4380cef37f03a0f779c33ce574883cdd6a10`, plus the exact predecessor
commits named in that branch's README. Its reproduction commands are there.
The replay saved in `results/archive_306_replay/` matched the retained
`cases.jsonl`, `alternatives.jsonl`, and `summary.json` byte for byte.

For the newly recorded ARM run, `python3 -B arm64_audit.py` from this
directory independently checks the saved requests/receipts, scheduled IDs,
regenerated training-row hashes, fit response parsing, proposal order,
training-only candidate selection, restricted canonical identities, interval
witnesses, and x86 comparison. It does not fit or use assessment values to
choose an expression.
