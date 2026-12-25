# Does nonlinear reserve fitting need the evolved pool?

**Archived diagnostic on x86-64, 25 December 2026.** A fixed set of terms with no genetic search reached the strict numerical threshold on 92 of 96 exponential-product datasets. The published population-based wrapper reached 73. A second replay kept the archived primary winners and isolated the ranking of reserve starts. It reached 92 of 96 too, with one different win in each direction against the fixed set.

This is a post-hoc comparison using the [public reserve archive](https://github.com/karlphillip/Genetik/tree/a52e8a8df26c7b87ee16af51ed75a37228c5ca79/benchmarks/engineering/nonlinear_public_reserves_20261225). The [prospective Jetson screen](JETSON_TASK.md) has **no results yet**. All files here are benchmark-only.

## Outcomes

A strict hit requires MSE at most 1e-24 on training, interpolation and the outside-box set individually, plus valid axis and joint corner probes. Loose uses 1e-12 with the same checks. Counts use scheduled datasets.

| Policy | Exp product strict / loose, n=96 | Log and radical strict / loose, n=24 |
|---|---:|---:|
| B, released search and final refinement | 0 / 0 | 0 / 0 |
| D, primary snapshot fitting | 56 / 58 | 23 / 23 |
| R, mixed pool and random argument operations | 59 / 62 | 23 / 23 |
| P, mixed pool and product arguments | 73 / 76 | 23 / 23 |
| X, fixed terms alone | 92 / 96 | 23 / 23 |
| H, archived D followed by separately ranked reserve when triggered | 92 / 96 | 24 / 24 |

All 480 archived outputs rescored with identical parsed MSE values and probe flags. The retained interval witnesses also replayed exactly. All 120 X and 120 H winners passed the finite boundary probes. The same interval checker produced counterexamples against the generating real functions for **all 240**, including every strict hit. It cannot certify equality. Inputs use exact real interpretations of the binary64 literals. No claim follows about observational equivalence across all binary64 inputs.

## What changed

The previous P wrapper supplements the population-derived terms with sine, cosine and exponential calls on every distinct pair of variables multiplied together. The proposals themselves are deterministic. Training responses guide the ranking and fitting. Population terms and fixed proposals compete for eight shortlist positions per frame, and the fitter can try only two diverse reserve starts overall.

* X feeds one synthetic frame containing each variable exactly once, in index order, into that same P screen. It has no population, seed input, incumbent, or evolution. The existing generator supplies the univariate terms, including shifts and scales. X first fits from the unaugmented list, then applies the same training-loss trigger and reserve procedure. X used its reserve on all 96 product datasets. On log/radical, all X winners came from its primary stage.
* H preserves D's primary output and uses a separate X-style ranking for the reserve only. The shadow executable receives the archived D expression and the byte-matched training data. It rescores D, applies the training probes and triggers above 1e-12. It runs **only** the two reserve starts from the fixed pool and keeps the incumbent on ties. H never takes the better of the two completed X and P runs. The compiled public driver also implements H for direct testing.
* All terms and fits retain the archive's limits, two-start diversity rule, 128-attempt per-start allowance, bounded coefficients, scale insertion and 1e-14 gradient tolerance. Benchmark-local code uses the same Genetik headers as the archive. No family, target string, known pair or held-out rows enter selection.

## Paired evidence

* X versus P on products gave 20 wins, 1 loss and 75 ties. X covered all 17 previous P-only gains over D. The log/radical counts tied with one win and one loss.
* H versus P on products gave 19 wins, 0 losses and 77 ties. Both used 76 reserve starts on the same 38 triggered datasets. P converted 17 of those 38 to strict hits and H converted 36. H preserved all 56 earlier strict D hits. On log/radical, the same single trigger yielded one additional H hit.
* The number of starts matches, but the fitting work differs. H used 4,921 product reserve attempts against P's 4,393. H used 49 against P's 146 for log/radical. P versus R's 14 product wins occurred where the reconstructed random operation for the relevant pair was addition (6) or subtraction (8).
* Product IDs 52618008 and 52618020 distinguish X and H. X alone cleared the strict endpoint on the former, H alone on the latter. An archive-wide training-only trigger of 1e-12 can leave a strict 1e-24 miss untouched.

These results make competition for shortlist positions a plausible explanation. The replay changes term availability, frame count and ordering together. It does not isolate a unique cause or show that evolution generally hurts. The two targets are particularly favorable to this dictionary. Wider tests should include laws that its templates omit. The 39 triggered H replays were designed after viewing X and P results. No confirmatory p-values are appropriate here.

## Cost and scope

The initial 120 X processes used 5.430453 aggregate CPU seconds, with a median of 46.77 ms per fit process on this x86-64 host (GCC 14.2, strict -O3). This includes process startup and excludes fixture generation, later scoring, compilation and packaging. The H records time only the conditional continuation from an existing primary expression. **Do not compare these times to the Jetson as speedups.** No archived evolutionary job was rerun. The independent score replay uses the same fixture implementation as the archive. A first launch of the shadow script preceded its executable being available and wrote no cases. A disposable summary test also exposed an empty diagnostic group, fixed before the final test.

All 120 archived training hashes matched. The locally staged 27 header files matched their GitHub blobs at main commit 28e9be6b5f930e6ea876e6fa4800df934cc769fb. An initial static prototype used the pinned wrapper directly. After adding H, J and the prospective fixtures, the final build repeated X and H with identical non-timing records, scores, paired table and witness outputs. The prospective schedule has only been checked on disposable fixtures.

[Paired outcomes](results/paired.tsv) · [X scores](results/scores.tsv) · [Summary](results/summary.json) · [Reproduction](REPRODUCE.md)
