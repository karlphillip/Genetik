# Build and replay

From a clean checkout of the engineering branch, with a new empty output directory (the caller chooses its path):

```sh
OUTPUT=$(mktemp -d /tmp/genetik-synthetic-rational-replay-XXXXXX)
mkdir -p "$OUTPUT/source2"
cp -a genetik "$OUTPUT/source2/genetik"
patch -p1 -d "$OUTPUT/source2" < research/synthetic_rational_pipeline_qualification_20261130/trace-instrumentation.patch
g++ -std=c++20 -O1 -fno-fast-math -ffp-contract=off -pthread \
  -DGENETIK_RATIONAL_TRACE=1 \
  -I "$OUTPUT/source2/genetik" \
  research/synthetic_rational_pipeline_qualification_20261130/run_genetik_search.cpp \
  -o "$OUTPUT/genetik-rational-search-v4"
PYTHONDONTWRITEBYTECODE=1 GENETIK_QUALIFICATION_OUTPUT="$OUTPUT" python3 research/synthetic_rational_pipeline_qualification_20261130/qualify.py --output "$OUTPUT"
PYTHONDONTWRITEBYTECODE=1 GENETIK_QUALIFICATION_OUTPUT="$OUTPUT" python3 research/synthetic_rational_pipeline_qualification_20261130/package_qualification.py --output "$OUTPUT"
```

`source2/genetik` is prepared from tracked `genetik/` files on every replay, then the saved trace patch is applied. No source headers in the repository are changed. The qualification creates the synthetic training CSVs before their first read. The `--output` argument (or `GENETIK_QUALIFICATION_OUTPUT`) selects the output directory. The package script freezes a one-invocation `research_execution.py` protocol, executes the qualification under the program supervisor, then runs `verify-program`. Synthetic rows are generated inside the qualification and search receives the training CSV only; the package stage scorer receives held-out assessment files.

The stage qualification defines its four expected `(task, method)` pairs in code, independently of the tested manifest. It requires exactly one ordinary-search and rational-control result for each synthetic task, rejects preflight stubs and other unexpected or duplicate rows, and checks ordinary search's 48 configured candidate evaluations plus live trace evidence. Rational-control rows retain the public model's predictions; the assessor evaluates each exported quotient on the same training inputs and compares the predictions. The qualification also injects a stub substitution into each method in turn and requires both negative cases to fail.
