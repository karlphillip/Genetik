# Scorecard

The full per-run table, including offered and winning equations, normalized
scores, recovery flags, rational-denominator assessments, initializer/search
work, and CPU, is in [scorecard.csv](scorecard.csv). Paired final errors and
selected-minus-control changes are in [paired-outcomes.csv](paired-outcomes.csv).

Summary: selected-model initialization was better in 4/4 pairs on task A and
4/4 on task B. Both arms recovered 0/4 on each task at the frozen 1e-6
threshold. All 16 runs had captured equations and receipts; all fitter-selected
models had a reduced denominator depending on x and original divisors proved
valid on [-1,1]. See [REPORT.md](REPORT.md) for formulas, all paired scores,
equations, and aggregate work/CPU.
