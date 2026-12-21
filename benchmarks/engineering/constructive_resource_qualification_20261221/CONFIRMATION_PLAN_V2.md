# Corrected fresh confirmation plan — resource-efficient constructor

The first 170-dataset pass is retained in `results/fresh_confirmation_10cpu.tsv` as a budget-supervisor pilot. It used the intended public-API settings but actual child process CPU sometimes exceeded 10 seconds by up to 0.26 seconds because the callback stopped at generation boundaries and final work completed. Those observations will not be used for acceptance or to tune the search. This corrected pass uses fresh independent seeds and is the acceptance set.

## Fixed comparison and settings

The three arms remain exactly A (ordinary search + final refinement), B (released six-node constructor + same refinement), and C (resource prototype + same refinement). Grammar, expression limits, population, fitting/refinement configuration, constructor settings, data distributions and sizes, 10.0-second maximum process CPU target, and all acceptance thresholds are unchanged from `CONFIRMATION_PLAN.md`.

The only harness correction is to request evolutionary stop at `budget - 0.8` process CPU seconds rather than `budget - 0.35`, leaving a larger bounded allowance for generation-boundary and final-refinement completion. The margin is fixed for all three arms and workloads. The supervisor still records actual child process CPU and elapsed time. Any child reaching 10.0 CPU seconds or more is reported explicitly as budget overshoot, not silently discarded or rerun.

## Fresh independent seed ranges and workload counts

Run the same fixed matrix again: mixed 40; log/radical 30; polynomial, transcendental, fitted compound and nested composition 20 each; nonlinear product and five-variable Feynman-shaped fallback checks 10 each. This is 170 dataset groups and 510 arm invocations. (The V2 draft originally said 20 log/radical groups and 160 total; the committed driver and retained records correctly use 30 and 170.) Training dataset seeds begin at `142000001 + workload_index*10000 + dataset_index`; independent search seeds begin at `1720000001 + workload_index*10000 + dataset_index*37`; initializer streams begin at `2920000001 + workload_index*10000 + dataset_index*101`. The three seeds are separate and do not overlap the pilot ranges. Test inputs use a separate deterministic seed offset of `100000` from each training dataset seed and remain unavailable to search or selection.

Dataset order alternates forward/reverse across paired arms as before. No further settings may change. The acceptance criteria remain: C gains at least eight net numerical mixed recoveries versus A across 40 pairs with two-sided exact McNemar p<0.05; no family loses more than one net recovery; families with ≥5 A recoveries have no more than 10% median held-out MSE regression; successful two-variable initialization under existing 64MiB/100M limits with median successful init CPU ≤2s; exact disabled-path compatibility; and no unexplained regression on overlapping supported configurations.
