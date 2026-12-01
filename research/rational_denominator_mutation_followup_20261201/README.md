# Corrected rational denominator mutation follow-up

This package prospectively compares the base `origin/main` search to the corrected opt-in mutation. The correction constructs `u/(1+c*v)` and splices it at the selected node with `replaceExpressionSubtree`, retaining the rest of the parent. The complete result is checked against grammar and expression limits. If `maxAbsConstant < 1`, the required wrapper constant is an ordinary rejected proposal.

The original campaign in `rational_denominator_mutation_20261201/` is preserved without modification. Its measured 0 better / 4 tied / 4 worse paired result applies to the earlier implementation, which replaced the entire offspring with the wrapped selected subtree. It is not evidence about the corrected operator.

The frozen protocol and split hashes are in `plan/study-protocol.json`; all campaign invocations use the bounded process ledger. Seeds are new paired seeds. Both search arms use ordinary initialization, the same grammar including sine, and training rows only. The rational fitter is a separately costed control. Winners are frozen before held-out assessment.

Before campaign execution, the actual bounded rehearsal completed both search executables and the separate fitter. The verifier's stage-level contract check successfully evaluated `powi(x0,2)` and rejected `hypot(x0,x0)`. The rehearsal's target formula is distinct from campaign targets.

The offline scorecard separates finite held-out normalized error from whole-domain divisor certification and records all proposal validation counts and bounded ledger charges. Proposal ancestry is reported only where the executable exposes it.
