# Proposed Codex experiment on the Jetson

## Question

Can analytically fitting the outer additive intercept during Levenberg–Marquardt recover more equations without increasing the attempt cap or losing previously good models? This is a retrospective engineering experiment on published synthetic inputs. Keep it separate from the guarded coefficient refinement PR.

## Set up the comparison

1. Follow the repository branch lifecycle. Record the current production SHA. Work on a new isolated investigation branch from fetched main. Pin all comparison builds to the same Genetik headers from `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. Keep prior refs, worktrees, evidence and production files intact.
2. Run the [offline attribution replay](README.md#reproduction) from the pinned handoff checkout. Resolve every source directly from Git using [inputs.json](inputs.json). The `N` source contains `screen.cpp`, `evidence/runs.jsonl.gz`, regression cases and the reference start policy. The `audit` source contains `dataset.py`, `data/inputs.json`, `data/keys.json`, split files and independent scoring code. Use detached checkouts or Git archives under scratch. No manual file transfer is necessary.
3. Use only the 241 historical `ninth` records in the audit, matched by ID and training SHA to N. Report the 192 ordinary IDs in 135900000–135909999 separately from the 32 enriched stress cases, 13 regressions and four legacy cases. Do not generate data or include the later 256 records. The other routes and Z results are context only.
4. Save the exact study plan, schedule, source hashes and thresholds before fitting. Build strict optimized C++20 with `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`. Keep the experiment in the benchmark tree. Run disposable controls and sanitizers before the scheduled comparison. Use the same binary and host for both policies.

## Two arms

- **N** reproduces the saved first eight starts in order with the original joint LM fit and `reconstructCoefficients()`. Preserve bounds, gradient tolerance, objective, admission, tie breaking and the conditional ninth rule. The archived N incumbents on this slice have 166 returns, 75 refusals, 166 strict numerical hits and 129 restricted proofs before guarded refinement. Verify same-host decisions and reconcile any discrepancy by ID before interpreting gains.
- **P** takes the same eight ordinary starts and changes only the treatment of their outer additive intercept. For each nonlinear parameter trial, evaluate the remaining tree `g` and set `b = clamp(mean(y - g), -2, 2)` on the 128 training rows. Use residual `g + b - y`. For an interior solution subtract the training column means from the Jacobian of `g`. For a clipped solution use the uncentered columns. At exact equality with a bound use the clipped convention. Keep all other coefficients as ordinary LM parameters. Restore the legal expression with its intercept, re-evaluate it through Genetik and apply the same reconstruction and admission logic.
- Apply N's original conditional retry rule separately to each arm's own training results. After eight refusals the first capped pair in slots 3–7 is eligible. The optional ninth start omits the intercept and uses the original fitter in both arms. Record the eight-start result separately so a difference in ninth-fit eligibility is visible. No extra starts or baseline rescue after seeing scores.

Use the saved trial input column only after validating it against the original start construction. Separate the loader, training worker and scorer. The training worker receives only training rows, starts and fixed solver settings. Never give it the target expression, support matches, family, archived winner, stop reason, labels from other splits or this audit's attribution rows. Freeze both training decisions before independent scoring. Keep the proposed public guard outside the primary experiment.

## Tests and limits

- Check analytic intercept and Jacobian against closed-form and finite-difference controls at interior points and beyond both bounds. Test the bound convention separately. Exercise true zero and nonzero offsets, degenerate columns, expression limits, nonfinite trials, deterministic order, cancellation and exhausted allowances. Verify that a rejected last LM step cannot leak its intercept into the returned model.
- Preserve the 128-attempt per-start ceiling and 1,152 per arm per case. Count objective trials including invalid and rejected trials. Record all row passes, derivative work, reconstruction and validation separately. Charge all arm-specific work, including computation of the means, when comparing process CPU. Record peak RSS and elapsed time. Alternate arm order deterministically. Keep missing or failed cases visible and do not silently retry them.
- Suggested one-pass comparison ceiling is 600 process-tree CPU seconds and 900 elapsed seconds for the scheduled fit workers, with 512 MiB per Release worker. Record build, instrumentation, scoring and audit costs separately. If a ceiling is reached, preserve the partial result. Do not loosen a criterion after measuring it.

## Decision and delivery

Use the archived scoring splits, restricted identity checker and interval witnesses. Strict numerical success requires all four split scores finite and training, interpolation and outside MSE each at most 1e-24. Report exact identities, unresolved cases, counterexamples and refusals separately. Include paired gains and losses by ID, genuine versus zero offsets, 8th versus 9th start effects and CPU ratio.

Suggested feasibility bar for further study on the 192 ordinary cases is at least four additional strict hits on genuine-offset targets, a positive net gain in restricted proofs and total P/N process CPU at most 1.15. Across all 241 require no lost N proof or strict hit, no newly invalid output and no budget breach. Preserve the 133900028 and 136900285 controls and the three legacy recoveries. These are exploratory criteria. Even a pass calls for separate fresh validation.

Publish a sanitized investigation branch with the frozen plan, harness, tests, per-case records, independent scores, checksums, report and runnable reproduction commands. Return the exact branch and SHA and any limitations. Open no PR, merge nothing and leave all production defaults and prior records unchanged.
