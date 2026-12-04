# Three-framework symbolic discovery benchmark

## Result

This prospective comparison ran from Genetik main `8a502dad3ce5c2796ab1ff84624e1173adefe296`, the merge of PR #99. The study froze its data, protocol, run matrix, budgets, and assessor before the first target launch. It used five tasks, four shared paired seeds (`84126001`–`84126004`), and 60 search slots across Genetik, PySR, and PyOperon. Two Genetik rational-fitter controls were run separately and never entered a search population.

The corrected offline assessment finds Genetik and PySR both recovered the sinusoidal task 4/4; PySR also recovered the polynomial task 2/4 and the interaction task 4/4. The four genuinely late PySR exports remain missing. All general-search arms still scored 0/4 on the pole-free rational task. The separate Genetik rational control recovered that task to `8.18e-17` normalized RMSE, so the next Genetik improvement should target how rational denominator structures are generated and retained.

| Task | Genetik | PySR | PyOperon |
|---|---:|---:|---:|
| Polynomial | 2/4 | 2/4 | 0/4 |
| Pole-free rational | 0/4 | 0/4 | 0/4 |
| Sinusoidal | 4/4 | 4/4 | 0/4 |
| Rational + sinusoidal | 2/4 | 0/4 | 1/4 |
| Multivariate interaction | 3/4 | 4/4 | 2/4 |

Every planned seed remains in each denominator. Missing equations count as no recovery. The corrected scorecard is [SCORECARD.md](results/final-v13/SCORECARD.md). It retains equations for 16 PySR runs and an explicit `MISSING` row for the four runs whose saved HOF failed the frozen deadline check. The original v12 package and checksums remain unchanged as historical output; v13 is additive. Signed numeric literals count as one terminal; the v13 offline verifier matches all 60 search rows to their assessment rows by task, framework, and seed and checks each displayed node count.

## Frozen protocol

The protocol SHA-256 is `9d4f72b0ec6bb603b64951f567ecfc01076df93352a28dd9f3cda43deabbb1c7`; the immutable bounded campaign program SHA-256 is `79d5d5074479f543e9122fad1f5f0c7dcac0c9495e13eaa39e350b766efadf4c`. The five noiseless tasks used 128 training and 512 disjoint held-out rows on `[-1,1]` (both axes for the interaction):

- Polynomial: `1/4 + 0.9*x0 - 0.45*x0^2 + 0.12*x0^4`.
- Rational: `(0.55 - 0.22*x0 + 0.18*x0^2) / (1 + 0.12*x0 + 0.08*x0^2)`.
- Sinusoidal: `-0.2 + 0.9*sin(2.1*x0 + 0.35)`.
- Mixed: `(0.42 + 0.25*x0) / (1 + 0.18*x0 + 0.07*x0^2) + 0.3*sin(1.4*x0 - 0.2)`.
- Interaction: `0.15 + 0.8*x0*x1 - 0.25*x0 + 0.35*x1^2`.

All three used one general-purpose configuration and the shared `+`, `-`, `*`, `/`, `sin` operator set. Four seeds were shared across tasks and arms; the exact balanced order, framework versions, configurations, input hashes, and resource pins are in `plan/study-protocol.json` and `plan/freeze-record.json`. Each search had one CPU core, a two-minute outer limit from launch including startup, and a graceful-stop request at 100 seconds from launch. Each rational control had a one-minute limit. Selection used training rows only. A durable complete selected equation saved by 120 seconds was scored even if its process later timed out. The primary metric is held-out RMSE divided by `max(1, training-target RMS)`; recovery is at `1e-6`, and paired ties use absolute error difference at most `1e-12`.

## Capture qualification

Before freeze, the actual bounded commands were exercised on synthetic data. Input count and order come from the pinned CSV schema. The synthetic two-input `x0+x1` model survived a process timeout and scored at zero error against known rows; a model using undeclared `x2` was rejected. The one-input on-time, late, partial, and missing-export cases were retained. On the full-duration synthetic PySR rehearsal, the selected HOF row was durably saved at 83.959 seconds, its predictions matched independent evaluation, and it remained available after the search process timed out. Genetik and PyOperon real adapters also passed their synthetic prediction checks. Details and historical qualification receipts are in [PRETARGET-QUALIFICATION.md](PRETARGET-QUALIFICATION.md).

## Search outcomes and interpretation

All 20 Genetik and all 20 PyOperon processes exited normally after the 100-second graceful-stop request. All 20 PySR processes reached the two-minute outer timeout. Reconciliation against the original capture records establishes 16 eligible PySR equations and four deadline failures. Ten of the 16 eligible records had earlier failed at numerical evaluation with a NumPy `sin` type error after the saved deadline check passed. The other six were already numerically evaluated. Every eligible HOF is bound by run ID, original capture timing, durable-file SHA-256, and the frozen training-only row-selection rule. No Git checkout timestamp is used to establish eligibility. Process status and equation availability remain separate outcomes.

Across all 20 searches per framework, the corrected independent assessor found 17 Genetik models valid on the declared domain, two invalid, and one uncertain; PySR had 15 valid, one invalid, and four missing equations; PyOperon had 15 valid, two invalid, and three uncertain. “Valid without source divisors” counts as valid. Uncertain classifications, especially for multivariate source divisors, remain marked uncertain. Held-out recovery is a finite-sample numerical result and does not establish whole-domain validity.

Structural recovery is reported only when exact symbolic equality is proved while retaining the original expression's division restrictions. No search winner was proved exactly equal to its target under that rule. A numerical recovery therefore does not imply structural recovery; uncertain symbolic/domain classifications are left uncertain in the per-run scorecard.

Across all tasks, Genetik vs PySR had 11 Genetik wins, 3 ties, 2 PySR wins, and 4 incomplete pairs; Genetik vs PyOperon had 17 Genetik wins and 3 PyOperon wins; PySR vs PyOperon had 10 PySR wins, 6 PyOperon wins, and 4 incomplete pairs. Task-level pair decisions are recomputed from the corrected frozen scores in v13.

The mean measured startup was about 0.00061 s for Genetik and 1.99 s for PyOperon. PySR's adapter record does not provide a separate startup measurement; startup is marked “not measured,” while its elapsed time includes it. Mean elapsed time was 96.85 s (Genetik), 120.03 s (PySR), and 100.17 s (PyOperon). Aggregate process-tree CPU was 1,578.86 s, 1,943.65 s, and 1,636.77 s, respectively. All per-run values are in the scorecard.

## Specialist rational controls

Both controls completed and were scored separately from the framework standings. Their public `equation` field and `public_model_predictions` vector were normalized in the additive offline assessment; the saved native vectors match independent predictions for all 128 training rows with zero mismatches and maximum absolute difference zero.

| Task | Process | Held-out normalized RMSE | Recovery | Whole domain | Native fitter CPU | Total elapsed | Training MSE |
|---|---|---:|---|---|---:|---:|---:|
| Rational | completed | `8.177156000511079e-17` | yes | valid | 0.030273 s | 0.209588 s | `7.631497404634422e-33` |
| Rational + sinusoidal | completed | `6.651926627204407e-4` | no | valid rational denominator | 0.066789 s | 0.232208 s | `4.779689098697544e-7` |

The mixed-task control fits only its rational family and does not represent the sinusoidal term. All four available Genetik and PyOperon mixed-task winners and all three available PySR mixed-task winners have lower held-out error than this control; the fourth PySR equation is unavailable because its original HOF failed the deadline check.

## Accounting and verification

The frozen main package has 73 receipts: seven synthetic preflight stages, 60 search launches, two rational controls, and four finalization stages. The two early campaign reservations that the resume log marks `already_reserved_no_retry` are represented by their original receipts; they were not launched again. Failed/timeout process outcomes remain in the 60-slot denominator.

The immutable campaign package verifies `valid`. Historical offline package v12 remains byte-for-byte unchanged. Additive offline assessment v13 scores all 62 rows with no assessment errors, recomputes all recovery and paired decisions, verifies both controls' prediction vectors, checks all rendered node counts, and records the nine PyOperon native-vector discrepancies. v13 corrects ten PySR numerical evaluations and does not change any campaign run, receipt, or frozen training-selected HOF row. Correction to the previous accounting text: assessor SHA-256 `d64d5a227c40189bbc0e56c16993e4cf675267bbbda8e0be1b4da20db0e4740a` and bounded-program SHA-256 `f74fc0cdad0fa2add0fe16a04a8a678a14381b49b69567931b8d0efab3fc9d5d` identify historical v12 artifacts, not v13. The v13 additive assessor is `source/assess_postrun_v13.py` at SHA-256 `c0be35bf1d2b8faf193d9f817739a30a7119903d8abdb6a7e1533ee4731657ce`; v13 is an offline evidence correction and has no separate bounded-program hash. The historical v12 output checksums are in [DERIVED-SHA256SUMS](results/final-v12/DERIVED-SHA256SUMS).

Older offline finalization attempts and their receipts remain preserved. They exposed, in order, incorrect output-field aliases for the controls, missing `powi(x0,2)` support in the independent parser, and a multivariate SymPy coefficient-query error. v11 corrects those offline assessment issues without rerunning a search or fit. v12 adds the common node-count rule and rendered-table verification. The v10 final verifier receipt records the failed multivariate check; v11 is the first successful numerical assessment and v12 is the final checked scorecard.

Later read-only re-verification of the older v2–v6 post-run packages and the two synthetic-qualification packages was refused because their pinned runtime hashes referenced source paths that had since been restored or superseded. Their original receipts and stage outputs remain preserved. The final claims use the valid frozen campaign records and final v12 assessment; v7–v11 outputs remain only as additive history, not as the reported scorecard.

All bounded program ledgers, including synthetic rehearsal, search and controls, supervision, finalization retries, and independent scoring/verification, sum to **7,321.498784 charged CPU seconds** and **7,558.428546 charged wall seconds** across 123 reserved invocations. The offline v13 correction adds no target executions or fitting calls. This remains below the frozen 10,800-second cumulative CPU and wall ceilings. The per-program reconciliation is [CUMULATIVE-CHARGES.json](CUMULATIVE-CHARGES.json).

## Additive PySR and PyOperon evidence correction

The original v12 output is preserved with its original checksums. The v13 assessment selects from the 16 original PySR HOF captures whose saved capture records establish a durable selected row at or before 120 seconds; four records explicitly failed the deadline check. Of the 16 eligible rows, ten were previously rejected by numerical evaluation with a NumPy `sin` type error after the deadline check had passed. A regression now evaluates a saved failing sinusoid with numeric input to `sin`, while retaining the SymPy expression for symbolic identity and source-domain checks. Corrected scores yield 10/20 PySR recoveries among planned runs (10/16 conditional on an available equation), including 4/4 sinusoidal; per-family counts and every row are in v13.

The v13 reconciliation binds each eligible HOF to its run receipt, original saved capture elapsed time, HOF SHA-256, and selected row under the frozen rule (minimum training Loss, then Complexity, then Equation). It never consults current or Git checkout timestamps. Four records remain ineligible because their original capture records say the HOF was saved after the deadline.

The corrected scorecard also lists nine PyOperon cases where saved native training predictions differ from independent evaluation of the exported equation beyond the frozen `atol=2e-7, rtol=2e-7` tolerance. The exported equation is the representation used for training recomputation, held-out scoring, and recovery. The native vector is only a consistency check. Two mismatching rows are interaction recoveries (seeds 84126002 and 84126003); the discrepancy does not replace or alter their frozen held-out results.

The v13 assessor source SHA-256 is recorded in [ADDITIVE-SHA256SUMS](results/final-v13/ADDITIVE-SHA256SUMS), alongside its assessment, scorecard, reconciliation, and verifier inputs.


Run the default read-only offline verifier from any checkout path with `python3 research/three_framework_benchmark_20261204/source/verify_postrun_v13.py`. It rebases archived absolute paths from the untouched frozen scorer configuration to the checked-out study directory, verifies the committed v12 and v13 checksum manifests first, and prints its result to stdout without changing the checkout. To write a copy of that result, pass `--write-report PATH` with a caller-selected destination.
