# Can unary insertion repair missing nonlinear structure?

This is a read-only follow-up on [the nine Jetson trace pairs](https://github.com/karlphillip/Genetik/blob/fec7d48342e081314035a360cc64a17eaf7210b6/benchmarks/engineering/nonlinear_structure_audit_20261224/REPORT.md). The code is based on Genetik main at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. No new searches, datasets or fits. The counterfactual edits below were reconstructed as trees only.

## Strict syntax was too sensitive to operand order

All nine archived pairs agree on non-timing RUN columns, stage records and full RNG state. Each trace records 920 offspring from 20 committed generations. Of these 8,280 offspring, zero contain the exact ordered target-call shape ignoring literal values. Allowing child swaps at addition and multiplication finds **three proposal events**.

| Family and seed | Generation / proposal ID | Matching call in proposal |
|---|---|---|
| exp_product3 2026128101 | 5 / 229 | sin(x2 * -2) |
| log_radical 2026127101 | 15 / 647 | sqrt(0 + x1) |
| log_radical 2026127101 | 16 / 721 | sqrt(0.625 + x1) within a larger tree |

The third field in a PROPOSAL record counts up from zero across the run. The two radical events may repeat inherited material. There is a same-shape sine with a **zero** coefficient in the generation-five committed population. No individual identity link to the original proposal is implied. Addition/multiplication reassociation and allowing x minus a literal in place of x plus a literal reveal no further proposal hits. No final output contained a matching call under the reassociation rule. The first trig trace lacks MEMBER rows.

These are structural diagnostics only. They do not establish numerical usefulness, semantic dependence, binary64 equivalence or complete coverage of mathematically equivalent alternatives. No expression is reordered for scoring. The nine pairs are a short, correlated development sample.

## One edit versus combining pieces

At every eligible site in each pre-fit whole offspring, consider inserting one of the five grammar calls (sin, cos, log, exp, sqrt). Direct edits wrap a variable-containing arithmetic subtree with a binary root. The extended set also tries a shift or scale, f(u+c) or f(u*c), allowing u to be a bare variable. In either case u can contain only variables, constants and binary arithmetic. Keep at most 31 nodes and depth 8, matching the diagnostic driver. A new constant denotes a slot. No values are selected. Count only previously absent call shapes, ignoring literal values and allowing addition and multiplication to commute and reassociate.

| Family | Offspring | Direct edit possible | Direct or extended possible | All calls in one edited tree | All calls in same batch, direct | All calls in same batch, either |
|---|---:|---:|---:|---:|---:|---:|
| Exp/product | 1,840 | 104 | 445 | 0 | 4/40 | 18/40 |
| Log/radical | 1,840 | 227 | 1,189 | 0 | 22/40 | 40/40 |
| Nested | 1,840 | 4 | 4 | 0 | 0/40 | 0/40 |
| Trig | 1,840 | 3 | 28 | 28 | 3/40 | 16/40 |
| Feynman-shaped | 920 | 0 | 0 | 0 | 0/20 | 0/20 |
| **Total** | **8,280** | **338** | **1,666** | **28** | **29/180** | **74/180** |

"Possible" counts offspring with at least one size-legal edit adding at least one missing call. Batch counts use the union of original calls and possible inserted calls across 46 offspring in the same generation. Alternative edits to the same site can contribute separate pieces. There is no requirement that they coexist, have valid domains or be jointly usable. These are optimistic ceilings on this fixed archive. The reference formula is consulted offline only to count hits. A blind constructor sees none of those labels.

A second pass rebuilt **159,140** size-legal edits from the root, including repeated positions. It reproduced the direct and extended per-run counts. Only the single-call trig family could obtain every reference call with one edit. **Zero** edits matched the complete reference tree under the stated literal-erased, commutative/associative comparison. These figures do not predict how future generations would respond to a new operator.

Log/radical and exp/product warrant a small training-only assembly screen before another evolutionary experiment. The nested sine argument and the Feynman square-root argument were unreachable by this particular edit set. These need a different argument generator. See [the Jetson task](JETSON_TASK.md).

## Replay

From the repository root with this branch checked out, fetch the immutable inputs if missing.

```sh
set -eu
git fetch origin investigation/nonlinear-structure-audit-results-20261224
d=benchmarks/engineering/nonlinear_argument_coverage_20261224
python3 -B "$d/audit.py" | diff -u "$d/audit.txt" -
python3 -B "$d/check_edits.py" | diff -u "$d/edits.txt" -
```

Both scripts use git show on the pinned input commit, or accept --input-dir pointing to its nonlinear_structure_audit_20261224 directory. They verify the SHA256SUMS digest and all 18 raw pair files. The audit includes syntax, commutation, split-component, subtraction direction, node and depth controls. The edit cross-check uses separate enumeration and size calculations with the same parser and shape comparison.

In audit.txt, ordered, swap, ac and signed count proposal matches per reference call under increasingly permissive rules. arg and wrap count argument occurrences by proposal before excluding existing matches. new_direct and new_either exclude already-present calls. valid_members_ac counts scored valid member rows, including repeats. distinct_shapes deduplicates ordered literal-erased whole trees within a run. expected and expected_either sum the hypothetical hit probabilities for one uniform site/operator edit per eligible offspring under each edit set, without domain checks. They are descriptive and carry no inference about the actual mutation operator.

The earlier 505 disproved / 5 unresolved figure belongs to the separate 510-expression PR #140 corpus. The earlier discovery archive has 96 A/B/C search outputs and 32 D constructor-only rows. Neither denominator describes these nine pairs.
