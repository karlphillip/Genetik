# Scorecard: simplest valid candidate from the same search

Base SHA: `73fad6ee1d56e66ca7af0c5bc5a4502f280caf6a`. All results are evidence-only; no production defaults changed.

## Per-seed outcomes

The table includes both selections from every trajectory, including timeout/missing records. Node size is `Expression::nodeCount`: each operator and terminal costs one node; signed numeric literals count as one terminal. Held-out NRMSE is held-out RMSE / max(1, training-target RMS). Recovery is NRMSE ≤ 1e-6. `valid_proven` checks every original source-level divisor on closed [-1,1].

| Task/seed | Process | Search stop | Candidate evals | Process-tree CPU s | Elapsed s | Selector | Nodes | Training NRMSE | Held-out NRMSE | Recovery | Original divisors | Equation |
|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---|
| A/202612601 | timed_out | unknown | unknown | 104.64168 | 117.154439 | lowest training loss | — | — | — | no | not_assessed | — |
| A/202612601 | timed_out | unknown | unknown | 104.64168 | 117.154439 | simplest valid qualifier | — | — | — | no | not_assessed | — |
| B/202612611 | completed | cancelled | 100974 | 84.21804 | 100.901032 | lowest training loss | 24 | 5.75574418e-08 | 5.31582418e-08 | yes | valid_proven | `((((x0 * ((x0 * (-0.12846837719252727)) - (-0.57226917739824323))) - 2.5031100736059577) - sin((x0 - ((x0 * 0.0057182696572909922) - (-6.7396134951121711))))) * ((x0 * 0.0063937360264635298) - 0.20171014086824393))` |
| B/202612611 | completed | cancelled | 100974 | 84.21804 | 100.901032 | simplest valid qualifier | 8 | 0.00387445556 | 0.00358466286 | no | valid_proven | `(((-3.8229074218567884) - sin((x0 - 1.319093017653163))) * (-0.14564356950194565))` |
| A/202612602 | completed | cancelled | 85538 | 88.991556 | 100.919998 | lowest training loss | 31 | 2.58737095e-08 | 2.45204873e-08 | yes | valid_proven | `(((0.0049349833469558005 * powi(x0,2)) - (-0.45925925423436964)) - (powi(((((0.012346132308584192 * x0) - (-0.098652040377172304)) * x0) - 0.43929140617842299),2) * (x0 + ((((0.0017631102158280018 * x0) - (-0.0089496759086248323)) * powi(x0,2)) * powi(x0,2)))))` |
| A/202612602 | completed | cancelled | 85538 | 88.991556 | 100.919998 | simplest valid qualifier | 5 | 0.00634032289 | 0.00593476196 | no | valid_proven | `(1.2264453657871437 / (x0 - (-2.639611384702123)))` |
| B/202612612 | timed_out | unknown | unknown | 103.885302 | 117.145441 | lowest training loss | — | — | — | no | not_assessed | — |
| B/202612612 | timed_out | unknown | unknown | 103.885302 | 117.145441 | simplest valid qualifier | — | — | — | no | not_assessed | — |
| A/202612603 | timed_out | unknown | unknown | 102.381097 | 117.143986 | lowest training loss | — | — | — | no | not_assessed | — |
| A/202612603 | timed_out | unknown | unknown | 102.381097 | 117.143986 | simplest valid qualifier | — | — | — | no | not_assessed | — |
| B/202612613 | timed_out | unknown | unknown | 103.230149 | 117.168306 | lowest training loss | — | — | — | no | not_assessed | — |
| B/202612613 | timed_out | unknown | unknown | 103.230149 | 117.168306 | simplest valid qualifier | — | — | — | no | not_assessed | — |
| A/202612604 | timed_out | unknown | unknown | 103.797949 | 117.181696 | lowest training loss | — | — | — | no | not_assessed | — |
| A/202612604 | timed_out | unknown | unknown | 103.797949 | 117.181696 | simplest valid qualifier | — | — | — | no | not_assessed | — |
| B/202612614 | timed_out | unknown | unknown | 102.446945 | 117.1549 | lowest training loss | — | — | — | no | not_assessed | — |
| B/202612614 | timed_out | unknown | unknown | 102.446945 | 117.1549 | simplest valid qualifier | — | — | — | no | not_assessed | — |

## Paired decisions

A pair is complete only when both selectors produced an equation. Absolute NRMSE differences ≤ 1e-12 are ties.

| Task | Seed | Lowest-loss NRMSE | Simplest NRMSE | Δ simplest − lowest | Result |
|---|---:|---:|---:|---:|---|
| A | 202612601 | — | — | — | incomplete |
| A | 202612602 | 2.45204873e-08 | 0.00593476196 | 0.00593473744 | simplest_higher_error |
| A | 202612603 | — | — | — | incomplete |
| A | 202612604 | — | — | — | incomplete |
| B | 202612611 | 5.31582418e-08 | 0.00358466286 | 0.0035846097 | simplest_higher_error |
| B | 202612612 | — | — | — | incomplete |
| B | 202612613 | — | — | — | incomplete |
| B | 202612614 | — | — | — | incomplete |

## Summary

| Task | Planned seeds | Search equations captured | Lowest-loss recoveries | Simplest-selector recoveries | Complete pairs (simpler lower / tie / higher) | Incomplete |
|---|---:|---:|---:|---:|---:|---:|
| A | 4 | 1/4 | 1/4 | 0/4 | 0 / 0 / 1 | 3 |
| B | 4 | 1/4 | 1/4 | 0/4 | 0 / 0 / 1 | 3 |

## Qualification and interpretation

Synthetic-only bounded qualification used a distinct 31-row `0.41 + 0.33*sin(0.73*x)` training fixture and 32 disjoint held-out rows. The actual Release adapter ran 18,537 candidate evaluations in 5.00 seconds, returned 25 shared selector candidates, and the independent synthetic scorer confirmed both outputs. The lowest-loss equation had 8 nodes and NRMSE 1.17e-16; the simplest qualifying equation had 5 nodes and NRMSE 0.003156. Both were valid on the domain. No additional fitting or prediction work was charged for selecting between the already-scored candidates.

The frozen candidate set is the union of public best-seen and final committed Pareto-frontier records. It is not a full historical evaluation log. A recognizable formula found in this set can establish that search generated it and selection passed it over. No matching form appeared in the returned sets for the two captured target searches. Their absence cannot establish that the search never evaluated such a form earlier; that distinction remains unresolved.

For the two captured target pairs, the simplest selector reduced expression size from 31 to 5 nodes (A/202612602) and 24 to 8 (B/202612611). Both simplest equations were source-domain-valid but had worse held-out NRMSE than their lowest-loss companions: 0.00593476 vs 2.45e-8 for A, and 0.00358466 vs 5.32e-8 for B. Both lowest-loss models met numerical recovery; neither simplest model did. The six other pairs are incomplete because the process timed out before exporting an equation. Thus this screen shows smaller valid candidates at modest finite error in two captured trajectories, but does not show comparable accuracy at the 1e-6 recovery threshold.

Exact generating-form identity was false for all four captured selections. For task A the denominator-scale-normalized maximum coefficient differences were 0.11 and 0.4014 for the lowest-loss and simplest outputs. Task B coefficient agreement was not decidable for those equations because their sine terms did not match the target frequency structure. No approximate coefficient match met the frozen 0.01 criterion.

## Process and work accounting

Eight target launches consumed all eight authorized slots. Two processes completed at the planned 100-second cooperative stop; six reached the 117-second worker cutoff (outer receipts about 120 seconds) without an equation. No timeout was replaced or rerun. Receipt-reconciled bounded-runner charges were 932.662 CPU seconds and 931.541 wall seconds across nine reserved invocations (one preflight and eight searches); the per-invocation values are preserved in `ledger-reconciliation.json`. Four planned post-search package invocations remained unused because the original stage wrapper could not read empty stdout from timeout receipts. The captured selectors were frozen in the additive offline file before held-out assessment, then scored independently. Missing candidates remain no recovery. For timed-out processes the adapter-native stop and candidate count are unknown; process-tree CPU and elapsed are in the raw receipts.

## Structural and domain evidence

The assessor checks equations before cancellation. All four captured outputs were `valid_proven` on [-1,1]. The exact symbolic checker allows algebraic rearrangement and rational rescaling while retaining source-divisor checks. It found no exact identity with either generating form. Candidate-record coverage is explicitly partial; no claim that a form was never evaluated is supported.

## Recommendation

Keep the ordinary lowest-loss selector as the default. Offer a complexity threshold selector only as an explicit user choice with the accuracy tolerance shown: in the two complete pairs it reduced node count substantially but traded away numerical recovery. The six missing trajectories and incomplete historical trace prevent a stronger claim.
