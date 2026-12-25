# When does a nonlinear dictionary need evolutionary fallback?

**Development replay, 25 December 2026.** The standalone deterministic pipeline S achieved 91 strict numerical hits on 108 previously studied synthetic datasets, including 18/18 cosine products and 14/18 nested compositions. Reusing the published evolutionary-wrapper result on training abstentions raised this to 94/108. The latter is a simulation. The new [Jetson comparison](JETSON_TASK.md) is prepared and unrun.

The prior investigation's negative decision stands. This work reuses its [public archive](https://github.com/karlphillip/Genetik/tree/3295a0f806417f914e044a8e30c0c11522f98c10/benchmarks/engineering/nonlinear_dictionary_20261225) for design and diagnosis. No new confirmation data, production settings, changes to Genetik headers or framework comparisons are included.

## What was measured

A strict hit requires MSE at most 1e-24 on training, interpolation and the outside-box set individually, plus finite axis and joint-corner probes. Loose uses 1e-12 with the same checks. Every row below has 18 datasets.

| Family | X | H | Z | I | S measured | C simulated |
|---|---:|---:|---:|---:|---:|---:|
| Log and radical | 16 | 18 | 0 | 0 | 16 | 18 |
| Exponential product | 18 | 18 | 12 | 17 | 18 | 18 |
| Sine product | 6 | 7 | 1 | 7 | 9 | 9 |
| Cosine product | 0 | 0 | 18 | 1 | 18 | 18 |
| Exponential sum | 0 | 7 | 6 | 15 | 16 | 17 |
| Nested composition | 0 | 0 | 8 | 14 | 14 | 14 |
| **Strict total** | **40** | **50** | **45** | **54** | **91** | **94** |
| Loose total | 47 | 56 | 48 | 61 | 98 | 101 |

* X and H are the published Jetson fixed dictionary and public search with postprocessing. H extracts terms from the committed populations, fits the primary pair and can reserve two starts for a separate product dictionary.
* Z and I are new fixed-basis fits on x86-64. Z fits two terms without an intercept. I allows a fitted intercept. Both use the same feature grammar, four starts and 128 loss attempts per start, so the pair rankings and optimization paths may differ.
* S runs X, then Z and I as necessary, in one process with no genetic search. It preserves the lowest training MSE among training-probe-valid proposals, keeping the earlier one on ties. It stops at training MSE at most 1e-28. Of 108 runs, 36 stopped at X, 32 after Z and 40 ran through I. S improved 44 strict outcomes over H and lost three. It gained 51 over X without a strict loss.
* C continues S with H when the best training MSE still exceeds 1e-28 or no candidate survives. The retrospective simulation needed H on 21 datasets and gained three net strict hits over S. It matched or improved every strict H result. C is implemented in the executable and was exercised only on disposable fixtures. Its 94/108 score combines x86 S results with archived Jetson H choices. There is no measured end-to-end C time for this panel.

**All 864 checked selections were disproved as exact real-function identities.** These include all 540 archived selections, the two additional 108-case component fits and 108 S outputs. The replay matched the archived numerical scores, sampled domain checks and interval witnesses. Every simulated C selection is one of those checked expressions. A passing numerical threshold says nothing conclusive about exact laws or binary64 equivalence.

## Why this may work

The small dictionary could never propose a sum inside an exponential directly. The new screen considers single variables and all pairwise sums, differences and products. For each argument it allows no inner function or one sine, cosine or exponential. It then applies an outer sine, cosine or exponential with a trial scale. The positive scale grid is 0.25, 0.5, 0.75 and 1. Negative scales are added for the exponential. The other two functions admit sign symmetry through the outer coefficient.

There are at most 768 columns and 294,528 unordered pairs per expanded stage. A two-column least-squares projection with finite, bounded coefficients ranks the starts. Columns are centered for I. A relative determinant screen skips nearly collinear pairs. The best grid point per pair of operator shapes competes for four Levenberg–Marquardt fits. Final selection uses the materialized expression, training loss and probes. The projection is a screening heuristic. The benchmark has no production-grade workspace contract or general conditioning guarantee.

The strongest contrast was cosine products. On ID 61740054 the intercept model compensated a large cosine amplitude with a negative constant, producing wide MSE 3.34e-7. The zero-intercept result had wide MSE 1.34e-25. Across the family the two policies differed by 17 strict hits. For nested compositions the intercept model instead achieved six more hits. Since the intercept changes both screening and the fit, these results do not isolate the optimizer as the cause.

## Cost and limitations

A direct X-then-H replay using only Jetson records retained all 50 H hits at training threshold 1e-28. Summing the X calls and 72 triggered H calls gives 189.06 CPU seconds versus 251.24 for always H, about 25% less before integration overhead. At 1e-24 it required 62 fallback calls and missed one H hit. The threshold was explored post hoc. Other variants are in the audit.

On this x86-64 host with GCC 14.2 and strict FP, the 108 S processes measured 15.948 CPU seconds in total, maximum 0.469 seconds. The separate Z and I component processes used 8.194 and 9.364 CPU seconds. These include startup but exclude fixture generation, assessment, compilation and reporting. CPU from different machines must not be added or used to infer a speedup.

All 108 training inputs matched the Jetson hashes. The X stage matched 107 literal expressions exactly. ID 61740043 had training MSE 1.4392888141632652e-16 locally and 1.4392888141864984e-16 on Jetson. The route and both hit classifications were unchanged. Its source is undetermined. All active Z and I selections matched the standalone component records. The executable received the training table only for fitting. The dictionary, grid and routing were designed after viewing this family mix and errors, and the five 3D laws have strong overlap with its basis. S can use up to 12 starts, more than X alone. There is no matched-work causal claim or fresh significance test.

## Files

* [Per-dataset hit and routing table](results/routes.tsv) with the recorded H fallback simulation
* [Audit and threshold sensitivity](results/audit.json)
* [Standalone selections and scores](results/standalone/scores.tsv) and [component selections](results/scores.tsv)
* [Reproduction commands](REPRODUCE.md) and [prospective Jetson screen](JETSON_TASK.md)
