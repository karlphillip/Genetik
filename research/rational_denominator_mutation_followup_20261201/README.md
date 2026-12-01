# Corrected rational denominator mutation follow-up

This package prospectively compares the base `origin/main` search to the corrected opt-in mutation. The correction constructs `u/(1+c*v)` and splices it at the selected node with `replaceExpressionSubtree`, retaining the rest of the parent. The complete result is checked against grammar and expression limits. If `maxAbsConstant < 1`, the required wrapper constant is an ordinary rejected proposal.

The original campaign in `rational_denominator_mutation_20261201/` is preserved without modification. Its measured 0 better / 4 tied / 4 worse paired result applies to the earlier implementation, which replaced the entire offspring with the wrapped selected subtree. It is not evidence about the corrected operator.

The frozen protocol and split hashes are in `plan/study-protocol.json`; all campaign invocations use the bounded process ledger. Seeds are new paired seeds. Both search arms use ordinary initialization, the same grammar including sine, and training rows only. The rational fitter is a separately costed control. Winners are frozen before held-out assessment.

Before campaign execution, the actual bounded rehearsal completed both search executables and the separate fitter. The verifier's stage-level contract check successfully evaluated `powi(x0,2)` and rejected `hypot(x0,x0)`. The rehearsal's target formula is distinct from campaign targets.

## Retrospective stage correction

The campaign's search and control outputs were all frozen. Four pinned post-run stages failed: verification did not produce frozen snapshots because package setup had created an empty `outputs/frozen-winners/` directory, which the freezer requires to be absent; scoring consequently lacked frozen inputs; aggregation lacked assessment output; and recovery lacked the upstream assessment and scorecard. All four receipts and stderr streams are preserved. The pinned bounded driver called each child but failed to propagate its nonzero exit status because its top-level `main()` return value was not passed to `sys.exit`. Therefore those receipts' top-level `completed` statuses alone do not establish that the stages succeeded.

The empty-directory issue was resolved offline from the saved raw outputs. All 18 winner snapshots were frozen before the additive retrospective assessor read held-out rows. The retrospective verifier independently recomputed training MSE for all 18 snapshots. This retrospective scoring passed from saved outputs; it does not convert the four historical pinned stage failures into successes. The corrected CLI adapter was qualified with an intentional verifier-child failure and returned exit status 17; this was a synthetic adapter test and did not rerun searches or fits. The original pinned driver, verifier, receipts, and initial assessment artifacts remain unchanged.

## Offline divisor note: task A, seed 77203

The saved proposal winner is preserved at
`outputs/frozen-winners/task_A-77203-proposal_lm.json`; its historical assessor
label and held-out score remain unchanged. The nested divisor in its equation
is `D(x) = -0.044072770749377134*sin(-6.509961660533512-x) +
0.0096787551016760138`. Direct evaluation gives `D(-1) = -0.021103691276338293`
and `D(1) = 0.051169145417373885`. Continuity therefore gives an interior zero;
offline bisection places it at `x=-0.4481895099158719` (bracketed by
`[-0.4482,-0.4480]`). The signed endpoint values and saved winner hash are
recorded in `results/task_A-77203-divisor-offline.json`. At that point the
source-level nested division is undefined, so the original expression is not defined on the whole domain. An
algebraically simplified continuation may have a finite limit, but does not
change the saved expression's division restriction.

## Corrected screen result

No search arm recovered either task. The proposal arm had 2 better, 1 tied, and 5 worse paired held-out errors across the eight complete pairs. It generated 40 denominator proposals; 21 passed complete-tree validation and 19 were rejected. Winner ancestry is not available, so the better scores cannot be attributed to a proposal's selection. The separate rational fitter recovered task A and missed task B. See `results/scorecard-retrospective.md` and `results/assessment-retrospective.json`.

The prior implementation's measured 0 better / 4 tied / 4 worse result remains attached only to its whole-offspring replacement behavior. This corrected implementation has a different screen result and neither campaign showed evolutionary recovery.

The offline scorecard separates finite held-out normalized error from whole-domain divisor certification and records all proposal validation counts and bounded ledger charges. Proposal ancestry is reported only where the executable exposes it.
