# Reproduction

From the repository root, build the benchmark-only adapter with a strict-FP
optimized C++20 compiler. The adapter has no new dependency and is not linked
into a production target.

```bash
mkdir -p build/benchmarks/phase3a-solver-complementarity-20261231
time g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
  -I genetik \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/adapter.cpp \
  -o build/benchmarks/phase3a-solver-complementarity-20261231/adapter
python3 benchmarks/engineering/phase3a_solver_complementarity_20261231/qualify.py \
  build/benchmarks/phase3a-solver-complementarity-20261231/adapter \
  benchmarks/engineering/phase3a_solver_complementarity_20261231/results/qualification.jsonl
```

`qualify.py` writes only deterministic contract fixture results. The output
contains the exact input SHA-256, adapter/configuration ID, eligibility and
attempt status, native outcome, common training MSE, expression string and
round-trip check, nodes/depth, native counters, child process CPU, and elapsed
time. It checks all expected positive/refusal cases, repeated deterministic
parity, one invalid-domain rescore, and that ordinary search defaults remain
unchanged. The full qualification ran in under two elapsed seconds with less
than one aggregate child process-CPU second. Compilation is separately
accounted and took about one minute on this ARM64 host per complete compile.

The command is an engineering contract qualification only. Do not turn the
fixed outputs into a solver leaderboard. The scientific pilot in
`PROTOCOL.md` was not run.
