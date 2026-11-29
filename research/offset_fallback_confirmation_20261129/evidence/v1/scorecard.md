# Autonomous sinusoid discovery: offset comparison

Base SHA: `d7a97b83d9a3f1fdbc6cf84029108c97ceb0b82c`

Package protocol SHA-256: `6eb1b46e4c588c779e40e09ba15bf4db3eb0e86aeef81d7a35e2e72255684106`

PR #83 merge verified in `origin/main` at the base SHA.

## Protocol and outcome

Two noiseless tasks used 13 training inputs and 14 disjoint held-out inputs on [-π, π]. The same x inputs were used for A and B. The four paired, previously unused seeds were 94001, 94002, 94003, 94004. Arm order alternated within each task across seed pairs. The selected winners were hash-frozen before held-out scoring.

Both arms used the same grammar, population, LM settings, and resource allowance; only `rankAwareFallback` differed. Each search used one search worker, a 114 s internal cancellation point, 117 s child CPU/wall caps, and an 8 s CPU / 3 s wall supervisor allowance (charged equally). The frozen error metric is **held-out RMSE divided by max(1, training-target RMS)** (not held-out target RMS). The clean recovery rule was this metric ≤ 1e-6.

All 16 search processes completed with a captured model. All 16 winners passed the numerical threshold. Ordinary LM and fallback each recovered 4/4 on A and 4/4 on B. For each task, the recovery-based paired result was **0 gains, 4 ties, 0 losses, 0 incomplete pairs**. Package scorer and independent assessor held-out normalized RMSE values matched exactly (maximum absolute difference 0).

Per-task process CPU totals and early-stop counts (`exact_training_fit`; cancelled searches retained their incumbent at the frozen internal stop):

| Task | Arm | Search CPU total (s) | Early stops / 4 |
|:---|:---|---:|---:|
| A | ordinary LM | 149.563857 | 4 |
| A | LM + rank aware fallback | 388.873391 | 1 |
| B | ordinary LM | 455.058092 | 0 |
| B | LM + rank aware fallback | 286.616867 | 2 |

## Paired results

### A

| Seed | Arm | Returned equation | Held-out normalized RMSE | Pass | Family classification (historical output) | Status / stop | CPU / wall s | Candidates | Singular stops | Fallback attempts | Improved fits |
|---:|---|---|---:|:---:|---|---|---:|---:|---:|---:|---:|
| 94001 | ordinary LM | `((1.7 * sin(((1.25 * x0) - 0.40000000000000002))) - sin(sin(sin((x0 - x0)))))` | 0 | yes | uncertain (historical label) | completed / exact_training_fit | 7.012 / 7.027 | 14336 | unmeasured | 0 | 0 |
| 94001 | LM + rank aware fallback | `(sin((0.39999999999999997 + (x0 * (-1.25)))) * (-1.7))` | 8.2022e-17 | yes | recognized | completed / cancelled | 113.731 / 114.001 | 163956 | 64981 | 39334 | 36621 |
| 94002 | LM + rank aware fallback | `(sin(((-0.40000000000000002) + (1.25 * x0))) * 1.7)` | 0 | yes | recognized | completed / exact_training_fit | 47.659 / 47.767 | 76416 | 30446 | 16781 | 15478 |
| 94002 | ordinary LM | `(sin((sin((-0.41151684606748806)) + (1.25 * x0))) * 1.7)` | 0 | yes | uncertain (historical label) | completed / exact_training_fit | 74.609 / 74.764 | 110592 | unmeasured | 0 | 0 |
| 94003 | ordinary LM | `(sin(((x0 * (-1.25)) + 0.40000000000000002)) * (-1.7))` | 0 | yes | recognized (historical label) | completed / exact_training_fit | 11.205 / 11.228 | 24064 | unmeasured | 0 | 0 |
| 94003 | LM + rank aware fallback | `((x0 / (-0.99999999999999967)) + ((sin((1.2499999999999998 * x0)) * 0.81630973051860478) - ((sin(((1.934474940489993 + x0) / 0.80000000000000016)) - x0) - (x0 - x0))))` | 2.08518e-16 | yes | uncertain | completed / cancelled | 113.729 / 114.002 | 197192 | 82057 | 38102 | 34085 |
| 94004 | LM + rank aware fallback | `(sin((0.15481103298007162 - (x0 * (-1.25)))) + sin(((x0 - 0.76384882638405716) * 1.25)))` | 2.37285e-16 | yes | recognized | completed / cancelled | 113.755 / 114.002 | 158317 | 63260 | 36345 | 33557 |
| 94004 | ordinary LM | `(sin((0.40000000000000002 - (1.25 * x0))) * (-1.7))` | 0 | yes | recognized (historical label) | completed / exact_training_fit | 56.738 / 56.853 | 88832 | unmeasured | 0 | 0 |

Recovery pairs: 0 gains, 4 ties, 0 losses, 0 incomplete. Original classifier labels are retained as historical output and do not establish comparative structural recovery.

### B

| Seed | Arm | Returned equation | Held-out normalized RMSE | Pass | Family classification (historical output) | Status / stop | CPU / wall s | Candidates | Singular stops | Fallback attempts | Improved fits |
|---:|---|---|---:|:---:|---|---|---:|---:|---:|---:|---:|
| 94001 | LM + rank aware fallback | `(0.80000000000000004 + (sin(((-0.40000000000000002) - ((-1.25) * x0))) * 1.7))` | 0 | yes | recognized | completed / exact_training_fit | 18.988 / 19.032 | 34176 | 14654 | 8101 | 7313 |
| 94001 | ordinary LM | `(((sin(((-0.78992951802990263) + ((x0 * x0) + x0))) * (2.3592869815183124 * 1.0020810554250325e-16)) * x0) + ((1.7 * sin(((x0 / (-0.80000000000000004)) + (-2.7415926535897932)))) + 0.80000000000000004))` | 3.58116e-16 | yes | uncertain (historical label) | completed / cancelled | 113.751 / 114.002 | 355415 | unmeasured | 0 | 0 |
| 94002 | ordinary LM | `((-1.7) * (sin((-0.48995732625372834)) + sin(((x0 * (-1.25)) - sin((-2.7300758075223053))))))` | 1.49315e-16 | yes | uncertain (historical label) | completed / cancelled | 113.775 / 114.001 | 166162 | unmeasured | 0 | 0 |
| 94002 | LM + rank aware fallback | `((-1.7) * ((-0.4705882352941177) - sin(((-0.40000000000000002) + (x0 * 1.25)))))` | 9.39987e-17 | yes | recognized | completed / cancelled | 113.738 / 114.002 | 194069 | 84223 | 45765 | 41520 |
| 94003 | LM + rank aware fallback | `(0.80000000000000004 - (sin((0.39999999999999997 - ((x0 + x0) * 0.625))) * 1.7))` | 1.01361e-16 | yes | recognized | completed / cancelled | 113.749 / 114.001 | 198420 | 91849 | 37104 | 33816 |
| 94003 | ordinary LM | `((1.1840473697497446e-16 * ((-2.0628309969999661) * sin(((x0 * (0.76097463156666179 + x0)) * (1.67614152829704 + x0))))) + (0.80000000000000004 + (1.7 * sin((1.25 * ((-0.32000000000000001) + x0))))))` | 3.60653e-16 | yes | uncertain (historical label) | completed / cancelled | 113.745 / 114.001 | 408697 | unmeasured | 0 | 0 |
| 94004 | ordinary LM | `((sin(((-2.1867816206097217) + (x0 * (-1.2499999999999998)))) + 0.80000000000000004) + sin(((-3.2964036865698647) + (x0 * (-1.2500000000000002)))))` | 2.46831e-16 | yes | recognized (historical label) | completed / cancelled | 113.787 / 114.003 | 127737 | unmeasured | 0 | 0 |
| 94004 | LM + rank aware fallback | `(exp((-0.22314355131420976)) - (1.7 * ((((1.3873203786924983e-17 * x0) * (-1.0561877953046614)) * sin((x0 * 1.4139664086277117))) + sin((((-1.25) * x0) - (-0.40000000000000002))))))` | 0 | yes | uncertain | completed / exact_training_fit | 40.143 / 40.238 | 84864 | 42876 | 19825 | 17605 |

Recovery pairs: 0 gains, 4 ties, 0 losses, 0 incomplete. Original classifier labels are retained as historical output and do not establish comparative structural recovery.

## Interpretation

The original syntactic recognizer accepts `sin(x0)+sin(2*x0)` and `exp(sin(x0))`, so its labels do not establish membership in the target single-sinusoid family. It also marks the A/94001 ordinary winner uncertain even though its extra term `sin(sin(sin((x0 - x0))))` vanishes exactly for every x. These classifier labels remain in the rows as historical output. No retrospective structural classifications are asserted; the original counts therefore do not establish better structural recovery. Numerical recovery is established independently by the frozen held-out error rule.

The primary endpoint tied: ordinary LM and fallback each recovered 4/4 on both tasks. The cost pattern differed by task: fallback used more search CPU on A and less on B; early stops were 4 versus 1 on A (ordinary/fallback) and 0 versus 2 on B. Fallback improved-fit counts are retained as measured, but these counts and historical classifier labels do not establish better structural recovery. **Ordinary LM remains the default.**

## Process and evidence

Every target invocation returned process status `completed`, return code 0, and no outer timeout; all 16 produced a model. `exact_training_fit` or cancellation-with-incumbent is preserved per row in the search-stop column. The package reserved 24 invocations total (four synthetic qualification stages, 16 target searches, verifier, scorer, aggregator, and recovery verifier) and charged 1435.320252 CPU s / 1359.900549 wall s, below the frozen 2200 / 2100 s ceilings. Across the 16 target searches, measured child CPU/wall totals were 1281.983174 / 1285.993791 s, measured supervisor CPU/wall were 64.051091 / 2.111825 s, and the charged totals including reserved supervisor envelopes were 1409.983174 / 1333.993791 s. The closed D7 package, ledger, and evidence were not modified.

Detailed machine-readable rows are in `scorecard-rows.json` and `scorecard-rows.csv`; the frozen package receipts, raw streams, and outputs are retained under `evidence/v1` in the PR.
