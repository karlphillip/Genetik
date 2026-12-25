# Nonlinear deterministic-first cascade: Jetson results

The frozen implementation and assignment are preserved in [`implementation/`](implementation/), with its original checksums. The completed Jetson archive replay and fresh 162-dataset, 648-call panel are in [`results/jetson-20261225/`](results/jetson-20261225/).

Read [`JETSON_REPORT.md`](JETSON_REPORT.md) for the review, acceptance decision, family results, identity and coefficient analysis, cost attribution, dimensionality bounds, and recommendation. [`JETSON_REPRODUCE.md`](JETSON_REPRODUCE.md) contains exact verification/build/run commands. The fresh runner output is retained without edits in `results/jetson-20261225/fresh/`.

The result supports further work on a bounded opt-in deterministic solver for the covered families. It does not show generalization to the two transfer equations whose structure is absent from the current dictionary. No production source changed.
