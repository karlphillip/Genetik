# Nonlinear full-pool continuation audit

This directory contains a read-only check of [the published partial screen](https://github.com/karlphillip/Genetik/tree/16691cc39b17a673a8d580285fee03c08d7d4514/benchmarks/engineering/nonlinear_full_pool_replay_20261224), a post-selection witness input builder, and [the Jetson assignment](JETSON_TASK.md). No fresh datasets, searches or witness evaluations were run for this audit.

## Decision

Finish the missing stages under a new allowance. Keep the experiment separate from production. The gain in pooled numerical fits is large enough that no completion of the 15 missing pairs could overturn the pooled count margin if the retained scores stand. The family guardrails still matter.

| Family | Paired records | Full vs top-32 hits | Full vs top-32 hits also passing wider MSE | Worst possible net count after arbitrary completion |
|---|---:|---:|---:|---:|
| Log/radical | 39/40 | 38 vs 8 | 38 vs 8 | +29 |
| Exponential product | 26/40 | 15 vs 4 | 15 vs 4 | −3 |
| Both | 65/80 | 53 vs 12 | 53 vs 12 | +26 |

Thresholds are inclusive at MSE 1e-12 on training and interpolation. The third check adds the recorded conditioned wider error at the same threshold. Training, interpolation and wider scores are read from the compact table. This audit cannot validate the original sampling or the underlying expressions independently.

Across all possible extra win/loss/tie counts, the maximum hypothetical two-sided binomial discordance p-value is 0.0006855642 (41 wins and 15 losses). This even allows a top-32 win for the failed wrapper. That outcome is a deliberately pessimistic sensitivity bound. Leave its real disposition unchanged. With that one pair scored as two failures, the pooled minimum gain is 27. These bounds are neither imputations nor a completed confirmation test.

The exponential-product median wider-error ratio could reach 1.439 under arbitrary nonnegative missing values, above the 1.10 guardrail. The upper bound assigns infinity to every missing full score and zero to every missing top-32 score. This family also has 0 vs 2 invalid interpolation scores and 0 vs 4 invalid wider scores so far. The outcome of these family checks is open.

## Record checks

- The archived primary table gives 31 vs 10 hits and 22 wins, one loss, 17 ties. The 80 archived witness dispositions split into **40 per pool**. The report's description of all 80 as full-pool outputs is inaccurate. This check counted stored dispositions by ID without recalculating the enclosures.
- The 395 fresh child records match the expected stage order, including one failed invocation. The largest completed primary CPU total is 3.621774 seconds. Conservatively charging each arm the entire dual-screen process instead of just its share gives at most 3.870270 seconds for trace, screening and primary refit combined. This excludes separate post hoc analyses.
- Fresh child CPU sums to 160.288636 seconds. The runner's archived debit of 1040 seconds plus this amount exceeds the 1200-second accounting limit by 0.288636 seconds. Actual total CPU is unknown. The runner groups the lost child, probes and other overhead in one reserve. Treating the report's 40 seconds as a further independent reserve would instead produce an archived debit of 1072.309143 seconds. Do not recover any budget from either interpretation.
- The trace driver computes ordinary-search diagnostics after search. The pair reader consumes PROPOSAL rows only. Verify this separation on the actual run. The trace driver's exponential wider endpoint uses 0.8 times 1.8, one binary64 step above the independent refit scorer's 1.44. Use the pinned scorer for uniform reporting, preserve the trace diagnostic and disclose the distinction.
- The older score_witness.py classifies families using a cutoff predating both fresh seed ranges. The included witness_inputs.py looks up each frozen family and checks its recorded target before applying the same wrong-law substitution. It prepares the existing interval checker's inputs. Its layout tests used mock trees. Jetson validation on the actual archive remains necessary.

## Offline reproduction

Use this directory as D and the original benchmark directory containing PLAN.md as P. These commands read the compact tables only.

```sh
python3 -B "$D/test_audit.py" "$P"
python3 -B "$D/audit.py" "$P" | cmp - "$D/partial.json"
```

The audit checks internal associations and arithmetic. Use the pinned Git object for provenance. Complete executable verification, witness checks and the remaining numerical work require separate Jetson execution.
