# Reproduction

From the repository root, build the benchmark-only adapter with a strict-FP
optimized C++20 compiler. It has no new dependency and is not linked into a
production target.

```bash
mkdir -p build/benchmarks/phase3a-solver-complementarity-20261231
time g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/adapter.cpp \
  -o build/benchmarks/phase3a-solver-complementarity-20261231/adapter
time g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/target_contracts.cpp \
  -o build/benchmarks/phase3a-solver-complementarity-20261231/target-contracts
build/benchmarks/phase3a-solver-complementarity-20261231/target_contracts
PYTHONPYCACHEPREFIX=build/benchmarks/phase3a-solver-complementarity-20261231/pycache \
  python3 benchmarks/engineering/phase3a_solver_complementarity_20261231/qualify.py \
  build/benchmarks/phase3a-solver-complementarity-20261231/adapter \
  build/benchmarks/phase3a-solver-complementarity-20261231/corrected-qualification.jsonl
```

`target_contracts` validates six concrete expression trees against the actual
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
seed-range/trailing-junk, mode, configuration and stale-identity controls;
unsupported dimensions/rows; native budget and refusal cases; invalid-domain
candidate; missing/malformed child output; CPU/wall/address-space controls;
training-only input staging; deterministic repeats; and unchanged production
defaults. It also runs three fitting-enabled timing controls under six seconds
of child process CPU each. Results go to an ignored, newly named build output;
the original `results/qualification.jsonl` remains unchanged.

These are engineering contracts, not solver recovery rates. A returned
candidate is not itself a mathematical recovery, and a training-only score
does not establish identity or held-out accuracy. The scientific pilot in
`PROTOCOL.md` was not run.
