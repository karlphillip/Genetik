# Random constructor portfolio benchmark

This benchmark is ordinary unprivileged synthetic engineering work. It calls Genetik's public `symbolicRegression()` API; the recovered constructor is supplied through `InitialExpressionProvider` by the benchmark harness. Production defaults remain unchanged. The public provider extraction is in `genetik/ConstructiveInitializer.hpp`.

Build the strict optimized executable from the worktree root:

```sh
g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -I. -Igenetik \
  benchmarks/engineering/random-constructor-portfolio/source/restart_experiment.cpp \
  -o build/engineering/portfolio-exp
```

The frozen 17x primary confirmation command was:

```sh
python3 benchmarks/engineering/random-constructor-portfolio/portfolio.py \
  --exe build/engineering/portfolio-exp \
  --out benchmarks/engineering/random-constructor-portfolio/results/confirm-17x-primary.tsv \
  --workloads 4,5,8 --first-data-seed 93001 --datasets 20 \
  --first-search-seed 95001 --seeds-per-dataset 2 --budget 17 \
  --configs A,B,C,D,CTRL --slots 2
```

Workload IDs are defined in the recovered `reference-joint-feature-selection/joint_feature_selection.cpp`. IDs 4, 5 and 8 are mixed interaction, nested composition, and log/radical. For each dataset, train and test rows use separate deterministic streams. Portfolio components use independently derived seeds and run serially. D and CTRL split CPU, training-loss, generation and final-refinement budgets 75/25; the final-refinement reserve sums to 1,200 attempts. The selector ranks returned expressions by training MSE, then node count, then expression text. Test metrics are reporting only.

Summarize paired results with:

```sh
python3 benchmarks/engineering/random-constructor-portfolio/analyze.py \
  benchmarks/engineering/random-constructor-portfolio/results/confirm-17x-primary.tsv
```

The production provider was checked against the preserved benchmark implementation on workloads 4, 5 and 8 with four seeds each. All 12 batches matched exactly in status, work units, output count and ordered expression strings. Reproduce that check with:

```sh
g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -I. -Igenetik \
  benchmarks/engineering/random-constructor-portfolio/compare_provider.cpp \
  -o build/engineering/compare-provider
build/engineering/compare-provider
```

The development and confirmation archives, including per-pair CPU, work and expressions, are under `results/`. `cumulative_peak_rss_kb` is the Linux child-process high-water mark to date; it is an upper bound per row and the final maximum is the benchmark matrix peak.
