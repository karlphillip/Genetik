# How much quadratic recovery came from the fitter?

This engineering audit uses the [Jetson screen at 4bcdb49d](https://github.com/karlphillip/Genetik/tree/4bcdb49d83f58ef7b5faccba2d0aefa46f443fa9/benchmarks/engineering/quadratic_public_probe_20261223) and Genetik af87452c95fe24a72ca93553be9a0dd29b75bac8. It adds no production code. [Jetson follow-up](JETSON_TASK.md) proposes a direct fitting qualification.

## The specialist accounts for the observed gains

I matched the 210 scheduled records by workload index, replicate and arm, validated the seed schedule and checked their final expressions against the score inputs and rescored outputs. No child failed or exceeded its CPU limit. I recompiled the retained C++ scorer with GCC 14.2 on x86-64. Its entire output matched the archived Jetson rescore byte for byte, SHA-256 2948860027094f4763560064e0d6572774f68b5bc038955a231603c163dcbb47. This replays the measurements, without rerunning the time-capped searches.

| Arm | Joint 1e-4 | Joint 1e-6 | Joint 1e-12 | Proved real identities on quadratic cases |
|---|---:|---:|---:|---:|
| B, released search + refinement | 11/70 | 6/70 | 5/70 | 0/30 |
| Q, earlier quadratic policy | 34/70 | 30/70 | 30/70 | 17/30 |
| F, corrected fitter | 34/70 | 30/70 | 30/70 | 17/30 |

Joint means all three MSEs, including wider-range samples. The wider range overlaps training. The exact checker interprets binary64 literals as rational numbers. An unresolved expression contributes no proof and need not be wrong.

Q and F returned the same expression on 69 of 70 datasets. All threshold gains over B came from the six quadratic families. The factor replay contains three records per dataset. Taking just the F record for each dataset, the standalone fitter returned exactly the expression selected after evolution on all 30 quadratic datasets, and declined all 40 others. Its successful calls used a median **31.02 ms CPU** and a maximum 193.157 ms. This times fit alone, excluding row generation, the public score and the final choice. It does not measure a speedup for general search. Factor-on and factor-off had identical proposal status and expression on every archived record. The previously observed benefit on five other cases remains separate.

This supports testing an explicit quadratic regression function for users who know the model family. Evolution can remain available for other families. A training fit cannot safely infer that a quadratic generated arbitrary observations.

## Measurement corrections

The archived raw training field in all 30 selected F rows equals the **incumbent** score. Blindly consuming that field gives F counts of 14, 6 and 5. The selected proposal score equals the independently recomputed training score on all 30. The remaining 180 training fields and all 420 held-out fields agree. The published report used the rescored values, so its counts stand. The committed driver already handles the fit label in its training field. The archive alone does not establish which executable introduced the discrepancy.

The driver overwrites F proposal work with total fitter work and copies proposal CPU into refit CPU. Adding those raw fields double counts the recorded refit work and the full fitter time. Count F once, giving 10,820,364 work units and 3.270064 CPU seconds across its 70 post-passes. Q records separate stages with 9,326,786 units and 3.230462 seconds combined. These are diagnostic counters and timers. Use the independent child CPU totals for the full searches. The checked driver variant validates selected training loss by direct replay, splits F work, and uses -1 for the unavailable F sub-timer. Its contract and 14-family fixed-generation check passed. It leaves the historical evidence untouched.

## Why reducing tiny residuals can hurt exact recovery

Among the 125 coefficients of the 30 selected F quadratics, 100 matched the reference exactly. Ten differed by one binary64 step. The largest distance was 78 steps. All 13 unproved quadratic fits had the right monomials.

I tested a local training-only correction with the archived F expressions and regenerated training rows. Each coefficient gets two passes at most, trying both directions, accepting strictly lower training MSE. The second version also checks distances 2, 4 and 8. The control substitutes the known target coefficients into the candidate's existing evaluation order after all selection. Its privileged data are for diagnosis only.

| Variant | Exact identities | Exact wins / losses vs F | Lower training MSE | Lower / higher wider MSE |
|---|---:|---:|---:|---:|
| Archived F | 17/30 | — | — | — |
| One step | 13/30 | 3 / 7 | 16 | 4 / 12 |
| Powers of two through eight | 13/30 | 3 / 7 | 17 | 5 / 12 |
| Known target coefficients | 30/30 | 13 / 0 | 6 | 11 / 2 |

Even the known target coefficients **raised** training MSE in seven cases. Only one of the 30 controls gave zero training MSE. The generator can compute (c × x) × y where the fitted tree computes c × (x × y), with different summation order too. These identities hold over the reals while binary64 rounding may differ. Do not rank equation correctness by a tiny MSE difference. The local adjustment is rejected. This is a retrospective diagnostic on one small screen, with no new independent confirmation or claim that all coefficient refinement behaves this way.

## Reproduce

Run from the root of this branch in Bash. All generated files go in a fresh scratch directory. The pinned evidence is read locally from Git.

```bash
set -euo pipefail
git fetch origin investigation/quadratic-public-probe-20261223
d=benchmarks/engineering/quadratic_coefficient_audit_20261223
p=benchmarks/engineering/quadratic_public_probe_20261223
tmp=$(mktemp -d)
git archive 4bcdb49d83f58ef7b5faccba2d0aefa46f443fa9 "$p" | tar -xf - -C "$tmp"
ref="$tmp/$p"
cxx=(g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik -I"$ref")
"${cxx[@]}" "$ref/rescore.cpp" -o "$tmp/rescore"
"$tmp/rescore" "$ref/results/analysis/score-input.tsv" "$tmp/rescore.tsv"
cmp "$tmp/rescore.tsv" "$ref/results/analysis/rescored.tsv"
python3 -B "$d/audit.py" "$ref" "$tmp"
"${cxx[@]}" "$d/probe.cpp" -o "$tmp/probe"
"$tmp/probe" < "$tmp/input.tsv" > "$tmp/probe.tsv"
python3 -B "$d/audit.py" "$ref" "$tmp" "$tmp/probe.tsv" > "$tmp/summary.txt"
diff -u "$d/summary.txt" "$tmp/summary.txt"
cmp "$d/reconciliation.tsv" "$tmp/reconciliation.tsv"
cmp "$d/probe.tsv" "$tmp/probe.tsv"
python3 -B "$d/prepare_driver.py" "$ref/public_compare.cpp" "$tmp/checked.cpp"
"${cxx[@]}" "$tmp/checked.cpp" -o "$tmp/checked"
"$tmp/checked" --contract
"$tmp/checked" --fixedcheck
```

[Reconciliation](reconciliation.tsv) records an exact flag only for the six quadratic families. [Coefficient results](probe.tsv) list the selected formulas, scores and tuning calls. [Aggregate counts](summary.txt) include the retained CPU totals. Treat cross-platform differences as diagnostics to investigate.
