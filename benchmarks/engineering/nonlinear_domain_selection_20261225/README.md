# Where the 12 nonlinear misses occurred

This is a post hoc analysis of the [72-dataset gradient confirmation](https://github.com/karlphillip/Genetik/tree/5dee970c27ec0b82751a8c4c743ec1e52aca0c78/benchmarks/engineering/nonlinear_gradient_confirmation_20261225). The [proposed Jetson comparison](JETSON_TASK.md) is separate and has no results here.

## Finding

For the tighter gradient stop, a start with both target-shaped arguments reached fitting on 60 datasets. On every one, that start won and met the three-split MSE threshold of 1e-24 with all boundary probes valid. None of the other 12 winners qualified. Of those 12, seven lacked a recognizable product in the recorded proposals and five already had usable matching alternatives in the full pool.

| Datasets reaching each stage | Log/radical | Exponential product |
|---|---:|---:|
| Recorded | 36 | 36 |
| Both argument forms retained together in some generation | 36 | 29 |
| Both in one usable screened pair | 36 | 29 |
| A matching pair chosen for a refit | 35 | 25 |
| Matching start produced the selected result | 35 | 25 |
| Three MSEs at most 1e-24 before boundary checks | 35 | 27 |
| Also valid on boundary probes | 35 | 25 |

The [per-dataset table](results/stages.tsv) joins 66,240 offspring records, 11,520 full-pool slots and gradient fit histories. The [summary](results/summary.json) counts datasets with a positive value in each column. The rescored primary comparison reproduces 60 gradient versus one baseline hit, 59 wins, zero losses, 13 ties and exact two-sided p = 3.47e-18. This checks stored native scores against their paired analysis. It does not rerun searches or regenerate scores.

### Where to add proposals

On exponential datasets 31418002, 31418010, 31418012, 31418017, 31418022, 31418025 and 31418029, no recorded offspring contained a recognized nonzero multiple of x0*x1 as a subtree. No retained exponential had that argument. The sine argument was present in 19 or 20 of the 20 generations on each. All other 29 exponential datasets had a product in a recorded proposal, a retained matching exponential and a usable matching pair somewhere. The records cannot establish ancestry or rule out an unrecorded attempt. Test adding variable products for every distinct pair of input columns, with the same wrappers on each and an independent randomized control.

### Where to change admission or selection

The pinned refitter picks the lowest training-loss entry, then skips every alternative with the same unordered pair of outer unary operators. These five misses had a usable matching pair. Positions below use the stored screening losses across all 160 slots after filtering to valid rows, then node count, expression text, generation and rank. The native driver recomputes loss, so the positions are diagnostic. Actual fit choices come from fit-history keys.

| Dataset | First matching position | Position of second fit | Observed obstacle |
|---|---:|---:|---|
| 31417018 | 15 | 8 | Two earlier starts selected |
| 31418013 | 2 | 10 | Same outer calls as first, which divides by zero at x2 = 0 |
| 31418015 | 2 | 9 | Same outer calls as first, whose exponential argument includes an offset |
| 31418021 | 10 | 4 | First start uses division by x1, second start is earlier |
| 31418023 | 7 | 3 | Two earlier starts selected |

31418013 and 31418021 passed the three numerical thresholds but failed boundary checks. 31418010 and 31418029 also failed boundary checks and already missed the numerical threshold. None of these observations guarantees that a replacement would converge. The proposed guard uses training coordinates alone. The tree comparison changes how the second fit is chosen. It can displace useful starts and must be measured independently.

### Interpretation and checks

The argument test expands arithmetic over exact rationals from parsed binary64 literals using the pinned helper. It declines unsupported forms and nonconstant divisors. It requires exp(k*x0*x1) and sin(m*x2) with nonzero multipliers, or log(a*x0+b) and sqrt(c*x1+d) with positive slopes, nonzero offsets and positive arguments at 0.02. These are restricted diagnostics. They ignore several coefficient constraints and never enter selection. An argument match cannot establish an identity.

The frozen log/radical witness box intentionally uses a second coordinate in [-0.8,0.8]. All 108 original log/radical refit witnesses fall outside the wider assessment box. A supplementary interval replay inside [0.02,2.5]^2 and [-1.44,1.44]^3 still finds [counterexamples](results/assessment-box-witnesses.jsonl) for all 216 refit winners, all 72 executed controls and 71 ordinary winners. One ordinary winner remains unresolved. The original conclusions about the refit expressions survive this change.

One secondary control differs from the frozen plan. Exact affine expansion shows that all 36 executed log/radical controls retain the shifts in a*(x0+1.1)+b*(x1+1.2)+c. The plan specified a*x0+b*x1+c. The frozen control scores apply only to the shifted version. Controls did not select winners or determine the primary count. Preserve both records when scoring the intended version separately.

## Reproduce

Use the pinned checkouts in [JETSON_TASK.md](JETSON_TASK.md). Set D to this directory, G and T to the respective repository roots and B to a fresh scratch directory. Python needs tarfile data filtering. No search or fit is invoked.

~~~bash
set -euo pipefail
g="$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225"
t="$T/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225"
python3 -B "$D/reconcile.py" "$g/results/fresh-screen-20261225.tar.gz" "$t" "$B/replay"
diff -ru "$D/results" "$B/replay"
python3 -B "$D/test_audit.py" "$t"
~~~

The audit checks the archive and helper hashes before use. The Python tests check argument recognition, the archived partitions, expression size and source edit uniqueness. The native contract checks signed zeros, invalid nested division, positive-only ranges, tree signatures, dimensions and deterministic proposal counts. The staged drivers are benchmark-only prototypes.
