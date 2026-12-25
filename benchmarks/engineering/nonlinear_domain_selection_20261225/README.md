# Nonlinear domain and candidate-selection replay

This branch records the frozen offline five-arm replay of 72 already-existing log/radical and exponential-product datasets. It does not contain new datasets or evolutionary searches. The reference diagnostic is retained in [REFERENCE_README.md](REFERENCE_README.md); the preregistered comparison is in [PLAN.md](PLAN.md), and the complete assignment is retained in [JETSON_TASK.md](JETSON_TASK.md).

## Result

The product-wrapper arm P added five net primary numerical recoveries over the archived full-pool baseline A (65/72 versus 60/72). It also made all 72 returned winners pass the finite boundary probes, versus 68/72 for A. P did **not** pass the frozen continuation gate: four A-qualified 1e-12 outcomes were lost, while the gate required preserving all 60. P's paired primary comparison with A was 9 wins, 4 losses, 59 ties; its exact two-sided sign test p-value was 0.2668457. The result is exploratory and uses reused datasets. No production change or fresh confirmation is justified by this result alone.

Read [REPORT.md](REPORT.md) for per-family outcomes, the seven product cases, five missed refits, four invalid outputs, costs, controls and recommended next experiment. Per-run raw outputs and scoring are under `results/`; see [REPRODUCE.md](REPRODUCE.md) for commands and hashes.
