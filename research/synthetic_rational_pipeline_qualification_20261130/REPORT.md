# Synthetic rational pipeline qualification

Engineering branch base: freshly fetched `origin/main` at `50024c2c298204a751395233fb50cd406bc7a8b9` (contains PR #84 merge). Worktree: `out/worktrees/synthetic-rational-pipeline-fix-20261130`. Branch: `fix/synthetic-rational-pipeline-fix-20261130`.

Scope is synthetic qualification only. No target search or production default was changed. The temporary trace instrumentation is applied only to a disposable copy of the headers for the qualification binary.

## Results

- **Before:** all eight #85 target processes exited while tracing an invalid fit because the trace formatted `Fitness::score()` without checking validity. The original #85 preflight also used `preflight_stub` for both entries, so it covered stage wiring only.
- **After, invalid-fit behavior:** the trace emits `invalid` when fitness is not valid. A fixed-work run (seed 121, population 12, 48 candidate evaluations) encountered five invalid fit records, continued through generation 3, and returned `(x0 - (-0.30683020683019679))` with training MSE `0.039011982441515852`.
- **Trace transparency:** tracing on and off returned identical equation, score, candidate evaluations (48), training-loss attempts (335), fitting-loss attempts (335), LM objective evaluations (322), Jacobian evaluations (137), arithmetic count (25982), and `evaluation_budget` stop.
- **Bounded capture:** with a 512-byte live capture cap, the process completed and returned its winner; 16,048 trace bytes were observed, 512 retained, and `trace_complete=false` with an explicit truncation marker.
- **Rational exporter:** the control now exports `Model::expression` once, since that is already the complete quotient used by `Model::predict`. It retains the auxiliary denominator as a diagnostic field only. On synthetic A and B controls, exported-equation predictions matched public-model predictions; recomputed training MSE matched the model MSE (both zero in these fixtures). Reconstructing the former `(expression)/(denominatorExpression)` output failed the MSE check.
- **Real package stages:** ordinary search and rational control for each synthetic task were run through the real `bounded_stage.py` runner, verifier, scorer, and aggregator command-line stages. All four candidates verified, all four scored, and the aggregate was complete.
- **Outer bounded package:** the disposable package was frozen and run through `scripts/research_execution.py`; `verify-program` returned `valid`. Protocol SHA256: `181857a6340b1b7b9c3c8af7bbf1c518b7e3d9ef6e05f9484937b13817ff01f5`. One invocation charged 8.685972 CPU seconds and 3.754792369 wall seconds, including supervisor allowance. The final process status was completed, with no timeout, memory limit, or output limit. Its runtime manifest pins the qualification executable, runner, scorer, and sources.

The reproducible output directory is `Genetik-data/research-runs/synthetic-rational-pipeline-qualification-20261130/package-output/`. Rebuild with the command in `BUILD-RECIPE.md`; run `PYTHONDONTWRITEBYTECODE=1 python3 research/synthetic_rational_pipeline_qualification_20261130/qualify.py` for focused checks, followed by `PYTHONDONTWRITEBYTECODE=1 python3 research/synthetic_rational_pipeline_qualification_20261130/package_qualification.py` to freeze, execute, and verify the bounded package. Both runs use only the generated synthetic fixtures.

## Closed #85 evidence package

The #85 report and PR description now state that both original preflight entries used `preflight_stub`; frozen receipts and scientific outputs were not rerun or rewritten. Its original frozen protocol names independent-assessor source SHA256 `879045e611ad532cda29f8ba56177c96f79c129680a0680370d859551066b6da`. That source file is absent from the retained worktree and all available Git objects; only the later assessor source and historical assessor outputs remain. The exact freeze-time assessor bytes therefore could not be supplied to reverify that older package. No substitute was passed off as those bytes. The synthetic qualification package above was separately frozen with its current stage/scorer bytes pinned and verified successfully.

## Recommendation

The first observed failure was tracing: unchecked score formatting converted an invalid-fit diagnostic into process termination. Keep this trace fix in the engineering qualification tooling and leave production search defaults unchanged. Rerun the rational target study only after the original frozen package provenance gap is addressed or a new study is separately authorized.
