# Engineering corrections during the frozen run

The fixed schedule and selection policy were not retuned. All raw traces, screens, fits, original runner selection output and first scorer output are retained.

| Stage | Issue | Correction and impact |
|---|---|---|
| Runner metadata | The runner compared integer `family` to string `"0"`; all 24 log/radical selection rows were labeled exponential-product. | The schedule remained correct and the family field was not an input to fitting or `decision.select`. `correct_family_metadata.py` creates `selected-corrected.tsv` from the exact frozen schedule; the original `selected.tsv` remains unchanged. The scorer validates each corrected target shape and all 24 controls/targets scored under log/radical. A regression test covers the integer mapping. |
| First score invocation | The scorer tried to read a P/R-style selected-training field for D, whose field is `d_training_mse`. | It failed before launching native scoring, domain checking, or the witness. No result or search was consumed. Added `selected_training_mse()` and a regression. |
| Archived boundary-output verifier | The actual `domain_batch` output schema is `seed, valid, checked` and has no `candidate_id`; the first verifier expected an ID column. | The corrected verifier checks exact row count and seed, then binds output position to the exact candidate-manifest order. The archived replay's scores and 13 boundary points matched exactly; this was qualification only. |
| First completed score pass | Native scores, domain checks and witnesses completed, but JSON serialization wrote candidate metadata rather than the joined score records. | The complete files `native-scores.tsv`, `domain-check.tsv`, `witnesses.jsonl` and `scoring-totals.json` remain under `scoring-corrected/`. The scorer now writes the score records with score, domain and witness fields. A deterministic scoring replay is retained under `scoring-final/`; no trace, screen or fit was repeated. |
| First analysis pass | A diagnostic paired-test loop compared R–D instead of the second frozen comparison P–R. | The final analysis uses the preregistered P–D and P–R tests for Holm adjustment. R–D remains supplementary and explicitly unadjusted. Earlier derived tables are not used in `REPORT.md`; the original raw measurements are unchanged. |

The same-toolchain parity qualification and fresh schedule did not have these issues. The corrections above affect metadata joins and analysis/scoring serialization only, not evolutionary RNG, candidate slots, fitting, or training-only decisions.
