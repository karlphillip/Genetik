# Corrected rational denominator mutation follow-up

This package prospectively compares the base `origin/main` search to the corrected opt-in mutation. The correction constructs `u/(1+c*v)` and splices it at the selected node with `replaceExpressionSubtree`, retaining the rest of the parent. The complete result is checked against grammar and expression limits. If `maxAbsConstant < 1`, the required wrapper constant is an ordinary rejected proposal.

The original campaign in `rational_denominator_mutation_20261201/` is preserved without modification. Its measured 0 better / 4 tied / 4 worse paired result applies to the earlier implementation, which replaced the entire offspring with the wrapped selected subtree. It is not evidence about the corrected operator.

The frozen protocol and split hashes are in `plan/study-protocol.json`; all campaign invocations use the bounded process ledger. Seeds are new paired seeds. Both search arms use ordinary initialization, the same grammar including sine, and training rows only. The rational fitter is a separately costed control. Winners are frozen before held-out assessment.

Before campaign execution, the actual bounded rehearsal completed both search executables and the separate fitter. The verifier's stage-level contract check successfully evaluated `powi(x0,2)` and rejected `hypot(x0,x0)`. The rehearsal's target formula is distinct from campaign targets.

## Retrospective stage correction

The campaign's search and control outputs were all frozen. The first pinned post-run verifier invocation did not produce the frozen snapshots because the package setup had created an empty `outputs/frozen-winners/` directory, while the freezer requires that directory to be absent. The subsequent pinned scoring and aggregation stages likewise had no frozen inputs. Their receipts are preserved, including stderr. The pinned bounded driver called each child but failed to propagate its nonzero exit status because its top-level `main()` return value was not passed to `sys.exit`. Therefore those receipts' top-level `completed` statuses alone do not establish that the stages succeeded.

The empty-directory issue was resolved offline from the saved raw outputs. All 18 winner snapshots were frozen before the additive retrospective assessor read held-out rows. The retrospective verifier independently recomputed training MSE for all 18 snapshots. The corrected CLI adapter was qualified with an intentional verifier-child failure and returned exit status 17; this was a synthetic adapter test and did not rerun searches or fits. The original pinned driver, verifier, receipts, and initial assessment artifacts remain unchanged.

## Corrected screen result

No search arm recovered either task. The proposal arm had 2 better, 1 tied, and 5 worse paired held-out errors across the eight complete pairs. It generated 40 denominator proposals; 21 passed complete-tree validation and 19 were rejected. Winner ancestry is not available, so the better scores cannot be attributed to a proposal's selection. The separate rational fitter recovered task A and missed task B. See `results/scorecard-retrospective.md` and `results/assessment-retrospective.json`.

The prior implementation's measured 0 better / 4 tied / 4 worse result remains attached only to its whole-offspring replacement behavior. This corrected implementation has a different screen result and neither campaign showed evolutionary recovery.

The offline scorecard separates finite held-out normalized error from whole-domain divisor certification and records all proposal validation counts and bounded ledger charges. Proposal ancestry is reported only where the executable exposes it.
