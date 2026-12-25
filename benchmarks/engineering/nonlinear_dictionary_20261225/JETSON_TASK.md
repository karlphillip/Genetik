# Jetson screen for isolated reserve fitting

## Question

Does keeping population-derived terms out of the reserve ranking improve a complete Genetik search on new product families? How much does evolution add compared with a stand-alone fixed dictionary? Keep this a bounded synthetic engineering study. Use neither private assessment data nor any historical campaign ledger. No production changes, installations, PRs or merges.

## Frozen comparison

Run the supplied 108-ID schedule once, after explicit authorization. All 540 calls use a six-second process CPU ceiling each. Four arms perform a serial public search with final refinement and a training-only wrapper. X is an independent fitting process. Use strict GCC flags in build.sh. The same 20 committed generations, public return, RNG state, primary fits, protected winner and trigger must match across D/P/H/J within a dataset. The runner compares those records. H and J include their separate ranking CPU in the post-primary interval. Use full measured process CPU for all comparisons.

| Arm | Inputs to reserve ranking |
|---|---|
| D | No reserve, keep the primary result |
| P | Population plus systematic product wrappers, as in the pinned investigation |
| H | Separate variable-only frame with systematic product wrappers |
| J | Same separate frame with one uniformly random add, subtract or multiply per pair, held fixed over wrappers |
| X | No evolutionary search. Variable-only primary and systematic reserve ranking |

H and J preserve the original training trigger and spend at most two reserve starts. J matches proposal opportunities and fit limits. Record realized work, collisions and unfilled slots where visible. Randomly drawing multiplication is allowed. No reallocation of saved time or extra fits. The primary comparisons are H versus P and H versus J. X measures how far a fixed model class can go.

There are 18 independent draws per law with 128 training, 256 interpolation and 256 outside-box observations. Inputs rotate between uniform, mean-of-two and clipped normal modes. Every 3D law has two datasets per mode and pair location. Draw positive coefficients independently over [0.3,0.9]. Retain the previous training and wider boxes and strict axis and corner checks. These are clean synthetic data, with no noise robustness claim.

| Family | Response | Use |
|---|---|---|
| sin_product | a sin(b xi xj) + c exp(d xk) | primary |
| cos_product | a cos(b xi xj) + c sin(d xk) | primary |
| exp_product | a exp(b xi xj) + c sin(d xk) | replication |
| log_radical | a log(x0 + 1.1) + b sqrt(x1 + 1.2) + c | guardrail |
| exp_sum | a exp(b (xi + xj)) + c sin(d xk) | non-product guardrail |
| nested | a sin(b cos(xi + xj)) + c exp(d xk) | outside-dictionary guardrail |

## Decision before viewing results

Count hits only when all three MSEs independently meet 1e-24 and every probe is valid. Also report 1e-12. Preserve failed, invalid and missing outputs as misses. Any missing call, execution failure, cap breach, source or input mismatch, or protected-path mismatch prevents a pass. No outcome-dependent retries or replacements.

The pooled 36 new product IDs are the sole primary sample. Require H to gain at least six net strict hits over each of P and J, with both two-sided exact discordant-pair tests significant at 0.05 after Holm adjustment. Require no net strict loss against P on either new family individually. For each of the four other families require no net loss versus P at either threshold and no additional invalid selected winner. Require aggregate H process CPU at most 1.15 times P over all IDs. Show distribution of costs, starts, work and median wider MSE per family. Report every interval outcome. A counterexample rejects real-function identity, and unresolved is never a proof. Publish all results even if the screen fails.

Report H versus X and X versus P descriptively, including every discordant seed. If X has similar yield at much lower cost, prioritize a standalone solver investigation. No equivalence or noninferiority claim from tied counts. A passing numerical screen only supports wider validation.

## Execution

Use isolated worktrees from the pinned commits. Follow REPRODUCE.md first and check the archive and disposable pipeline. If cross-platform differences change conclusions, document and stop before using the fresh panel. Preserve historical records. If the historical outputs match, from the same Bash environment run the following under the user's prospective resource authorization.

```bash
python3 -B "$d/fresh.py" run --bin "$OUT/bin" --out "$OUT/panel" --cpu 2100 --wall 3000
python3 -B "$d/fresh.py" score --bin "$OUT/bin" --out "$OUT/panel" --scores "$OUT/scores.tsv"
python3 -B "$d/summarize.py" "$OUT/scores.tsv" > "$OUT/summary.json"
```

The runner checks remaining CPU and wall time before each dataset. Theoretical worst-case use exceeds the assigned runner budget. Stop cleanly and report partial results if time runs low. Score only after all choices have been frozen. The runner allocation covers its own process and children. Meter build, checks, replay, scoring and reporting separately within the authorized total. Do not install services. Use a separate investigation results branch and include source pins, environment, commands, complete sanitized records, limitations and checksums. Keep this reference unchanged.
