# Jetson implementation review of fitNonlinearPair

The candidate is in this directory. The reference is the published results commit b0d3d31188cd3b2474c21e732e9c2d4c3295fbca on investigation/nonlinear-solver-contract-results-20261225. The report and runnable build and comparison instructions are in [README.md](README.md).

## Scope

Evaluate this candidate and prepare a separate production proposal on a new branch from current origin/main. Keep the two pinned checkouts intact. Preserve untracked files and existing evidence. Use unprivileged CLI tools. No new scientific panel, competitive data, background services, API defaults, evolutionary fallback, changes to symbolicRegression or new dependencies. Do not open a PR or merge.

## Establish equivalence

1. Verify both manifests and the exact commits. Build the unchanged candidate first. Run the example, Release and multi-translation-unit contracts. Run the 306 paired archived comparisons and score replay as documented. Reconcile all 288 saved scores and witness records. No new datasets are required.
2. Require zero within-host output differences for the 306 calls, no changed decisions or literal expressions versus the published records, no new invalid results, no new work overruns and no missing calls. Record cross-host differences, particularly 82160034, 82160035 and 82160102. Compare status, stage, attempts and coefficients separately. Do not use any held-out row for selection. Stop before production staging on unresolved discrepancies.
3. Compare peak memory and process CPU for the two implementations with alternating order on a fixed subset of those same inputs. Count returned expressions, declines, attempts, CPU and peak RSS. The original map may outlive much of a fit. The shortlist limits stored trials only. Check peak live allocations separately if possible. Avoid promising a global byte ceiling.
4. Review the mathematical and numerical contract. Inspect early exit, near-collinearity, small-scale and large-offset responses, signed-zero and invalid domains, grammar filtering and stop accounting. Run the ill-conditioned fixture. Check that the 16-entry streaming order preserves the prior map order even after duplicate-key replacement, ties, eviction and re-entry. Add deterministic interruption tests inside LM and screening, including partial work and operational failure propagation. Reproduce the earlier constant-response behavior and explicitly document the change.
5. Check Release, ASan/UBSan and TSan separately. Preserve failures and never weaken an assertion to match the host. Distinguish runtime restrictions from test failures.

## Integration candidate

If and only if the archived differential and review pass, stage the smallest opt-in, header-only implementation and its tests, registration, example and documentation in the ordinary Genetik tree. Follow the established quadratic API naming and header conventions. Keep implementation details private and avoid pulling in the entire evolutionary framework if the ordering key can be reused without changing it. Preserve all supported decisions and fitted literals. Treat the caller grammar explicitly as an output operator filter or propose a clearly named equivalent. Explain restrictions including the 128-row requirement, depth eight, MSE-only input, relative-residual policy, limited domain probes, cost ceilings and non-guarantees. Do not silently relax input restrictions or add a new model family.

Verify standalone consumption, installed and relocated multi-TU consumers, focused fitting and search regressions, portable test registration, hygiene and diff checks. Replay against the final implementation after material changes. Request an independent read-only review of the exact final diff, including the numerical and resource claims. Report any unverified step. A material correctness issue, resource regression or incomplete review prevents an integration recommendation.

Publish the sanitized report, reproducible commands, per-ID evidence and limitations on an investigation branch. Keep bulky measurements out of the proposed production diff. If qualified, publish the separate unmerged implementation branch and report both full SHAs. If blocked, preserve partial work with a concrete reproduction and recommendation. No PR or merge.
