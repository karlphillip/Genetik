# Build and replay

From the engineering worktree root:

```sh
OUTPUT=/home/karlphillip/workspaces/primeResearcher/Genetik-data/research-runs/synthetic-rational-pipeline-qualification-20261130/package-output
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread \
  -DGENETIK_RATIONAL_TRACE=1 \
  -I "$OUTPUT/source2/genetik" \
  research/synthetic_rational_pipeline_qualification_20261130/run_genetik_search.cpp \
  -o "$OUTPUT/genetik-rational-search-v4"
PYTHONDONTWRITEBYTECODE=1 python3 research/synthetic_rational_pipeline_qualification_20261130/qualify.py
PYTHONDONTWRITEBYTECODE=1 python3 research/synthetic_rational_pipeline_qualification_20261130/package_qualification.py
```

`source2/genetik` is a disposable copy of `genetik/` with the saved trace patch applied. No source headers in the repository are changed. The package script freezes a one-invocation `research_execution.py` protocol, executes the qualification under the program supervisor, then runs `verify-program`. Synthetic rows are generated inside the qualification and search receives the training CSV only; the package stage scorer receives held-out assessment files.
