# Two-stage final constant-refinement experiment

This standalone synthetic benchmark compares the existing public
`symbolicRegression()` and `fitConstants()` APIs. It does not feed target
expressions or test values into search. The complete result, workload settings,
acceptance analysis and commands are in [RESULTS.md](RESULTS.md).

Build with strict floating-point semantics:

```sh
g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -I. -Igenetik benchmarks/engineering/two-stage-refinement/experiment.cpp -o build/two_stage
```

Run paired original and confirmation seeds, alternating config order:

```sh
for w in 0 1 2 3; do
  for i in $(seq 1 20); do
    seed=$((61000+i))
    if ((i%2)); then order=ABC; else order=CBA; fi
    for ((j=0;j<3;j++)); do
      mode=${order:j:1}
      ./build/two_stage "$w" "$seed" "$mode"
    done
  done
done
```

Each invocation emits `RUN`, `WORK`, `STAGE`, `FIT` and `ARCH` TSV records.
Save stdout to preserve all per-run values. `results/runs-final.tsv` and
`results/per-seed-final.csv` preserve the original reviewed 240-run record set.
The post-review replay with explicit 400-call per-structure fitting limits is
in `results/runs-corrected-budget-400.tsv` and
`results/per-seed-corrected-budget-400.csv`. The verbose generation traces are
retained locally and are not needed for headline timings.
