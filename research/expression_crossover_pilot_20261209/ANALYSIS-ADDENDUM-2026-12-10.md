# Dated analysis addendum — 2026-12-10

This addendum freezes analysis for the expression-crossover pilot before
admission. It does not change the reviewed search source, fixture generator or
CSV files, frozen search protocol, or its four decision criteria.

## Held-out paired task-cluster interval

For each of the 36 scheduled task/seed pairs, define the paired held-out change
as `NRMSE(opt-in) - NRMSE(baseline)`; negative values favor opt-in. First
average the six paired differences within each task. The reported point
estimate is the equal-weight average of those six task means.

For each of 10,000 bootstrap replicates, draw six task indices with replacement
from the frozen `t01`–`t06` task order and retain all six seed pairs belonging
to each selected task. Compute the equal-weight mean of the six sampled task
means. Use `numpy.random.Generator(numpy.random.PCG64(202612110))`; report the
2.5th and 97.5th percentiles using `method="linear"`. The available runtime
reports NumPy version `1.26.4`; the analysis runner will pin and record its
actual imported version. This interval is supplementary and does not
replace or modify the four frozen decision criteria.

The interval is unavailable if any scheduled pair lacks two finite held-out
scores. In that case report the count and identities of complete pairs and
each missing outcome explicitly; do not retry, substitute, or impute.

## One-sided proposal improvements

Report both fractions with integer numerator and denominator:

1. Strict training-score improvements divided by all opt-in one-sided legal
   proposals.
2. The same improvements divided by opt-in one-sided events whose retained
   child was actually scored.

A zero denominator makes that fraction unavailable. Fraction 2 is the measure
for frozen decision criterion 2 (60%). Also report the number of retained
children inserted and scored, and break credited improvements out by whether
mutation changed the child as a descriptive diagnostic.

## Primary search metric and resource accounting

The primary search metric remains paired training MSE change at matched
candidate-evaluation count, with actual generation and proposal counts. Held-
out NRMSE is secondary and is calculated only after each training winner is
frozen.

Each search has a 45 CPU-second and 45-second startup-inclusive wall deadline.
The normal bounded-program gate separately reserves 3 CPU-seconds and 3
wall-seconds per invocation for supervisor cleanup. For 72 search slots, the
search caps total 3,240 CPU-seconds and 3,240 wall-seconds; the separate gate
envelope totals 216 CPU-seconds and 216 wall-seconds. Thus the 3,456 CPU-second
and 3,456 wall-second reservation totals include that overhead. Report measured
target and supervisor charges separately from these reservations.
