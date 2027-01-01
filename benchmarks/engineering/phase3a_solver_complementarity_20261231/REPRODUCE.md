# Reproduction

From the repository root, build the benchmark-only adapter with a strict-FP
optimized C++20 compiler. It has no new dependency and is not linked into a
production target.

```bash
set -eu
mkdir -p build/benchmarks
build_dir=$(mktemp -d build/benchmarks/phase3a-review-XXXXXXXX)
time g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/adapter.cpp \
  -o "$build_dir/adapter"
time g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/target_contracts.cpp \
  -o "$build_dir/target-contracts"
"$build_dir/target-contracts"
PYTHONPYCACHEPREFIX="$build_dir/pycache" \
  python3 benchmarks/engineering/phase3a_solver_complementarity_20261231/qualify.py \
  "$build_dir/adapter" \
  "$build_dir/qualification.jsonl"
```

`target-contracts` validates six concrete expression trees against the actual
`Expression` constructors, the common grammar, and node/depth/literal limits.
Its family labels are declared support hypotheses, not a claim that a
specialist will admit a candidate.

`qualify.py` runs fixed engineering fixtures through the repository's bounded
process runner. Each child is pinned to one inherited CPU and receives only
the exact staged training bytes on stdin. The parent records process-tree CPU,
supervisor CPU lower bound, elapsed time and sampled process-group RSS. Its
independent binding check compares the actual staged bytes, expected schedule
identity, receipt, output identity, command, effective configuration and
limits. The local receipt is a qualification artifact, not a ledger-authenticated
scientific receipt; prospective campaign execution must use the existing
research manifest, ledger-bound runner receipt and verifier path described in
`PROTOCOL.md`.

The qualification covers the review's training-digest, mutated-input,
every parsed-export-field mutation (including expression, MSE, native status,
and native work), seed-range/trailing-junk, mode, configuration and stale-identity controls;
unsupported dimensions/rows; native budget and refusal cases; invalid-domain
candidate; missing/malformed child output; CPU/wall/address-space controls;
training-only input staging; deterministic repeats; and unchanged production
defaults. A wrapper that emits valid adapter JSON and then exits 9 is tested
against defaults inspection, the rescore probe and deterministic-repeat calls;
the result must be rejected. Timeout, CPU/memory-limit, nonzero-exit and
incomplete-stdin receipt dispositions are independently rejected as well. The
process-tree CPU, supervisor CPU lower-bound and elapsed fields are each required
to be present, finite and nonnegative; timeout, CPU-limit and memory-limit flags
must be present and explicitly false. Negative tests reseal receipts with
missing, negative and non-finite timing values or missing disposition flags and
require rejection. The
evolution `cancelled` mode is explicitly unsupported because the ordinary
search serial scope clears a pre-requested stop; pair and composition controls
request a stop through their documented per-call execution context before
fitting starts. The qualification also runs three fitting-enabled timing
controls under six seconds of child process CPU each. Each run writes
`qualification.jsonl` in a fresh build directory. The runner prints its path.
The files under `results/` retain the historical Jetson runs. The current
suite adds five in-memory controls to the archived 99-record run. Three
check type changes in parsed output and two reject boolean and floating-point
exit codes. Expect 104 records from the same 98 bounded invocations.

These are engineering contracts, not solver recovery rates. A returned
candidate is not itself a mathematical recovery, and a training-only score
does not establish identity or held-out accuracy. The scientific pilot in
`PROTOCOL.md` was not run.
