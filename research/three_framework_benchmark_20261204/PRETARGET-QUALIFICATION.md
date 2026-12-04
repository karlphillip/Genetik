# Pre-target capture and scorer qualification

Study base: `8a502dad3ce5c2796ab1ff84624e1173adefe296`.

The target protocol and bounded program were frozen only after the two-input qualification suite passed. No target fitter/search was run before freeze. Target CSVs were generated and hashed for the frozen split; only the training CSV is bound to search runs.

## Schema-bound scoring

The assessor derives input arity and order from CSV headers (`x0`, `x1`, …, `y`), checks that training and held-out schemas match, evaluates only declared columns, and rejects undeclared variables. A saved synthetic PySR HOF row `x0 + x1` with a synthetic `timed_out` receipt was captured at 0.1 seconds, retained as an available equation, and independently scored at zero training and held-out RMSE on the 64-row and 24-row synthetic splits. A scorer regression rejected `x0+x2` against the declared two-column schema.

The one-input deadline boundary cases passed: a durable complete equation saved at 119.9 seconds survived process status `timed_out`; an equation at 120.01 seconds, a partial export, and a missing export were excluded. Process status remains a separate field.

## Real framework synthetic rehearsal

The actual bounded Genetik, PySR, and PyOperon commands ran on `qualification-training.csv` (`y=x0+x1`, 64 rows). Genetik completed and matched all public training predictions. PyOperon completed and its independent vector comparison had zero mismatches at `atol=5e-7, rtol=5e-7`, allowing for its pinned float32 evaluation path (maximum absolute difference `2.212275709290168e-7`). PySR reached the 120-second outer timeout and emitted no adapter JSON; its complete HOF CSV was saved at 83.959 seconds, selected row `x1 + x0` was captured from that exact file, and all 64 independently recomputed training predictions matched. Thus process timeout and equation availability are distinct. The independent score for the saved HOF row is zero on this fixture.

The first scorer replay used the previous `2e-7` native-vector tolerance and reported one PyOperon mismatch; the boundary command was also initially absent from that assessor revision. Those receipts remain preserved. The corrected saved-output scorer and boundary stage both passed in the next bounded qualification package. No search was repeated for this correction.

## Charges

| Qualification program | Invocations | Charged CPU s | Charged wall s | Result |
|---|---:|---:|---:|---|
| `three-framework-symbolic-benchmark-20261204-synthetic-qualification-v1` | 7 | 257.005314 | 246.901793 | Real adapter preflight passed at model-capture level; initial scorer regression and missing boundary helper were recorded as failures. |
| `three-framework-symbolic-benchmark-20261204-synthetic-qualification-v2` | 4 | 35.722981 | 17.393105 | Saved-output scoring, two-input capture/scoring, undeclared-variable rejection, and one-input boundary cases passed. |
| **Prior qualification total** | **11** | **292.728295** | **264.294898** | Included in the cumulative 10,800-second study ceiling. |

## Frozen campaign budget

The frozen campaign package reserves 8,774 seconds worst case across 73 bounded invocations: 60 searches at 120 seconds plus 8 seconds supervisor allowance, two 60-second controls plus 8 seconds, seven synthetic gate stages, and four freeze/score/aggregate/verify stages. The main ledger ceiling is 10,507.271705 CPU seconds and 10,535.705102 wall seconds after prior rehearsal charges, leaving at least 1,733.271705 seconds of cumulative reserve under the 10,800-second ceiling. Each run has one-core affinity and 12 GiB address-space cap. Search requests graceful stop at 100 seconds from adapter launch; the 120-second outer deadline includes startup.

The frozen protocol SHA-256 is `9d4f72b0ec6bb603b64951f567ecfc01076df93352a28dd9f3cda43deabbb1c7`. The bounded program SHA-256 is `79d5d5074479f543e9122fad1f5f0c7dcac0c9495e13eaa39e350b766efadf4c`. The program pins the assessor source bytes, adapters, executables, datasets, and environment lock. Initial verification returned `valid` with no reservations. The main-program synthetic gates subsequently passed; the PySR gate retained its captured model while preserving process status `timed_out`.
