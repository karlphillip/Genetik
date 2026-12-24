# Nonlinear assembly: pair ranking and threshold correction

Read-only review of the [Jetson assembly screen](https://github.com/karlphillip/Genetik/tree/8cddc1b61d098633b77567df84776d54b3e51b23/benchmarks/engineering/nonlinear_argument_coverage_20261224) plus a retrospective **training-only** pair analysis on main `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. The original evidence is unchanged. No new datasets, evolutionary searches, production changes or competitive comparisons.

## Correction to the original results

Using the maximum of the two MSEs in the selected FINAL fields of assembly-raw.tsv gives the following joint training and interpolation counts, each out of four.

| Original arm | 1e-4 | 1e-6 | 1e-8 | 1e-12 |
|---|---:|---:|---:|---:|
| Archived B | 0 | 0 | 0 | 0 |
| Guided | 2 | 1 | 0 | 0 |
| Random partner | 2 | 1 | 0 | 0 |

The original README's summary and threshold counts conflict with its per-seed table and raw records. The guided exponential-product winner on seed 2026128101 had training MSE 1.1703985131412365e-7 and interpolation MSE 6.974266104647145e-8. Both exceed 1e-8. Its extrapolation advantage still holds. Neither family met the original feasibility gate. All 12 archived selections have disjoint saved witness intervals. The replay verifies the stored bounds and IDs without recreating those enclosures.

## What blocked the pairs?

The Jetson implementation retained the top 32 single terms, then fixed the best single term as the first member of **every** pair in both arms. Only the partner varied. This leaves 31 possible pairs out of 496 within the shortlist. A strong single term can approximate several components at once and exclude both ingredients of a better pair.

The following counts refer to batches where a pair with both reference call shapes reached the eight trial positions. Each family has 40 batches drawn from just two trajectories. The first two rows use archived trials. The other rows are retrospective training projections on the archived single-fit-legal pool.

| Policy | Log/radical | Exponential product |
|---|---:|---:|
| Archived guided | 0 | 7 |
| Archived random partner | 0 | 6 |
| Keep the first term, lift the cutoff | 13 | 7 |
| Allow both terms to vary, keep the cutoff | 1 | 8 |
| Allow both terms to vary, lift the cutoff | **40** | **8** |

Both log/radical shapes were available in all 40 pools. Only one top-32 list retained both. In that batch the required anchor had neither shape. In the exponential family both shapes were available in just 15 pools. Generation therefore still constrains this family.

## Training-only check of the last row

The replay inspected 9,790 term records in 80 batches (48–236 per batch). Each pair of centered unit-norm training columns has correlation r. With response projections a and b, the incremental squared norm explained by the second column is (b - r a)^2 / (1 - r^2). Of 656,935 unordered pairs, 646,384 passed a 1 - r^2 > 1e-10 numerical screen. This only ranks candidates. Ties at 14 decimal places in projected MSE use the original single-term ranks. The eight positions per batch are fixed before any reference shape is inspected.

All 640 candidates passed Genetik's bounded pivoted Householder solve, coefficient bound 2, 31-node / depth-eight constraints and public MSE scorer. Their scores also agree with independent NumPy least squares within the tolerances in audit.py. No nonlinear refinement was added. This costs more screening work than the original 31 partners. Pair-trial counts match, CPU budgets and refinement work differ.

| Family | Seed | Archived guided training MSE | Best joint ranking training MSE |
|---|---:|---:|---:|
| Log/radical | 2026127101 | 3.3171e-5 | 2.2600e-8 |
| Log/radical | 2026127102 | 1.3033e-4 | 2.0402e-7 |
| Exp/product | 2026128101 | 1.1704e-7 | 1.1704e-7 |
| Exp/product | 2026128102 | 7.4577e-6 | 7.4577e-6 |

The best trial lowered training MSE by more than 1e-12 in 40/40 log/radical and 22/40 exponential batches relative to the archived guided batch result. Across the 20 batches per seed, the two best exponential scores were effectively unchanged. All four best training errors stayed above 1e-8. No interpolation or extrapolation scores were computed for these new candidates.

Using the archive's tie rule (training MSE, fewer nodes, then text), the winning pair contains both shapes in 31/40 log/radical and 7/40 exponential batches. Text-only tie breaking after MSE gives 29/40 for log/radical. Three log/radical batches have exact score ties across different shape dispositions. Structural matches ignore literal values and allow reassociation and commutation of addition and multiplication. These are syntax diagnostics. They can miss equivalent parameterizations, and neither a match nor low error proves a generating equation.

## Replay

From the repository root, fetch the immutable archive objects, then use Python 3, NumPy and C++20 with libstdc++.

```sh
set -eu
git fetch origin investigation/nonlinear-feature-assembly-20261224
d=benchmarks/engineering/assembly_pair_audit_20261224
out=$(mktemp -d)
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$d/columns.cpp" -o "$out/columns"
OPENBLAS_NUM_THREADS=1 python3 -B "$d/audit.py" --columns "$out/columns" \
  --trials "$out/trials.tsv" > "$out/audit.txt"
diff -u "$d/audit.txt" "$out/audit.txt"
diff -u "$d/trials.tsv" "$out/trials.tsv"
```

The Python tool reads four checksum-verified files from the pinned commit via git show. Alternatively pass --results pointing to the archived results directory. The C++ helper reconstructs the original 128 training rows for each seed. The audit checks training scores of all 12 archived selections, all 1,190 valid archived pair trials and all single terms in the ranking table with numerical tolerances. It does not rerun evolution. Outputs here used the local results directory, GCC 14.2 x86-64, Python 3.12.16 and NumPy 2.3.5. Other math libraries may affect low bits and ties. Investigate differences before drawing conclusions.

This development audit uses previously inspected data. The [proposed Jetson task](JETSON_TASK.md) separates pairing from nonlinear refinement and measures the cost before any production decision.
