# Direct quadratic fitting — independent review

Reviewed [d182f00a](https://github.com/karlphillip/Genetik/tree/d182f00a4058baf7d12f4d83d202ae3929a4dc67/benchmarks/engineering/quadratic_coefficient_audit_20261223) against main af87452c95fe24a72ca93553be9a0dd29b75bac8. This review reads retained records only. It adds no data, model, search or production changes. The [proposed engineering assignment](JETSON_TASK.md) is separate.

## Correct the scope disclosure

The pilot and final tables each represent 240 scheduled cases with three methods. Adding them gives 480 case entries. Both tables use the same seeds on cases 160 through 239. Their intersection contains all 80 challenges and none of the positives.

| Group | Pilot | Final | Shared | Distinct across both |
|---|---:|---:|---:|---:|
| Positive | 160 | 160 | 0 | 320 |
| Challenge | 80 | 80 | 80 | 80 |
| Total | 240 | 240 | 80 | 400 |

This count holds for seeds alone and for the tuple of seed, family, dimension, training count and target expression. For all 240 paired challenge method records the expressions, work and stored error fields match. Ten status strings became more specific for constant responses and unsupported objectives. The two retained interim confirmation files repeat the final case identities and expressions. Do not count them as independent scientific samples. Timing records differ across versions. The final process receipt describes a single run, not cumulative execution of the investigation.

The [revised plan](https://github.com/karlphillip/Genetik/blob/b44976beda4fcde54c87047cbe35fd7d1bcecbfe/benchmarks/engineering/quadratic_coefficient_audit_20261223/PLAN.md) says the challenge seed base is 0xD4E12A77. The published makeChallenge uses 0xC0FFEE129 plus case ID times 0x94d049bb133111eb modulo 2^64. Both result tables follow the latter formula. The generator was absent from the two plan-only commits. No row-level training hashes establish byte equality of the original observation matrices.

Under the stated cap of 400 fresh datasets, there is no evidence for the reported 80 additional unique datasets. The retained files show exactly 400 distinct recorded identities. The repeated executions, plan mismatch and lack of independent challenge confirmation must still be disclosed. Do not certify complete budget compliance or change historical records. The 160 positive confirmation cases remain separate from the pilot.

## Recount

[The data audit](audit.py) checks schedule overlap, case/method bindings, sidecar seeds, expressions, work and score fields. It independently expands the positive expressions using rational arithmetic on the printed binary64 constants. All six archived manifest checks passed. The retained verifier passed. Rebuilding the per-case analysis and summary from the existing TSV produced byte-identical files.

| Positive subset | Correct terms and joint normalized error ≤ 1e-12 | Exact real identities |
|---|---:|---:|
| Degree two | 148/148 | 121/148 |
| Degree one, including affine | 12/12 | 11/12 |
| Total | 160/160 | 132/160 |

All three methods returned identical positive expressions. For numerical acceptance the audit combines the legacy maximum, which includes training and interpolation plus an overlapping wider range, with the separate disjoint score. The audit checks stored numbers and bindings. It cannot recompute the original numeric errors without the rows. Real-polynomial equality does not imply identical binary64 evaluation.

F and F-factor declined all 80 reused challenges. Q returned a model on 45. Of the 45, 10 were near-collinear cases, 10 noisy, 10 weak cubic, 10 trigonometric, 3 near constant and 2 constant. Therefore the report's challenge disposition breakdown summing to more than 45 cannot represent disjoint categories. Q here is a direct proposal and refit with no post-search acceptance threshold. Abstention on ill-conditioned but genuine quadratic data is a coverage cost. Challenge counts do not estimate false acceptance on new families.

F's recorded fit plus public scoring counters give a median 38.010 ms and maximum 192.248 ms. The outer measurement including held-out scoring and overhead gives 38.252 ms and 192.520 ms. Neither measures a comparative speedup over general symbolic regression. The plan used a 250 ms median criterion. The 31.3 CPU seconds refer to the final qualification process alone.

## Limits of the validation

- All positive training features are sampled from the same interval [-0.7, 0.7]. Coefficient class is fixed by case ID modulo four and dimension by ID modulo eight. Those variables are confounded. The generator builds target trees with the same monomial grouping used by the fitter. The requested broader scale and independent evaluation-order controls were not established by this table.
- The generator constructs a normal distribution with zero standard deviation on noise-free cases. A constructor-only reproduction with GCC 14 and libstdc++ assertions enabled fails before any samples are drawn. A future corrected generator must account for RNG consumption. Silently skipping draws changes later inputs. Keep the archived generator and data frozen.
- The final disjoint assessment interval is strictly above the training interval. It provides one-sided extrapolation evidence. The revised generator's independent challenge seed schedule was never exercised in the submitted confirmation.
- The wrapper maps unsupported objectives and constant responses via detail strings. The fitter can report zero work on non-finite monomial formation after charging units. Broad exception handlers around QR can mask operational failures. See the implementation assignment for fixes.

## Replay from the root of this branch

```bash
set -euo pipefail
git fetch origin investigation/quadratic-coefficient-audit-20261223
d=benchmarks/engineering/quadratic_api_review_20261224
p=benchmarks/engineering/quadratic_coefficient_audit_20261223
tmp=$(mktemp -d)
git archive d182f00a4058baf7d12f4d83d202ae3929a4dc67 "$p" | tar -xf - -C "$tmp"
ref="$tmp/$p"
(cd "$ref" && sha256sum --check results/SHA256SUMS)
python3 -B "$ref/verify_evidence.py" "$ref"
python3 -B "$ref/analyze_qualification.py" "$ref/results/confirmation-qualification.tsv" "$tmp/per.tsv" "$tmp/summary.txt"
cmp "$tmp/per.tsv" "$ref/results/confirmation-per-case.tsv"
cmp "$tmp/summary.txt" "$ref/results/confirmation-summary.txt"
python3 -B "$d/audit.py" "$ref" > "$tmp/audit.txt"
cmp "$tmp/audit.txt" "$d/audit.txt"
```

[Audit output](audit.txt) records both methods and the factor-on ablation. There is no need to run the qualification generator to review these findings.
