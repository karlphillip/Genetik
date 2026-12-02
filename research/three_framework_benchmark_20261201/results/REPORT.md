# Three-framework symbolic search benchmark

## Finding

**Offline correction (no new search or fit).** The additive assessment uses one SymPy symbol for both each target and candidate. Its regression checks cover an exact rational target, a different rational function, and an algebraically cancellable expression whose original denominator excludes `x0=1`. The frozen size rule counts a signed numeric literal as one terminal. The corrected per-winner node counts and labels are in `outputs/assessment-corrected-v1.jsonl`; original labels remain available unchanged in `outputs/assessment-bounded-v2.jsonl`.

**Additive native-prediction correction.** The Genetik rational-control adapter stores its saved vector as `public_model_predictions`; the corrected assessor now reads that field and continues to support `public_predictions` from the other adapters. A regression against the frozen rational-control training vector reports 96 rows compared, zero mismatches, and maximum absolute difference 0 under the existing `rtol=2e-7`, `atol=2e-7` tolerance. The regression also distinguishes absent vectors (`unavailable`) from supplied vectors that mismatch. This only repairs the retrospective comparison; it does not change any frozen model, score, or paired outcome. The mixed rational control still has no exported model, so its comparisons remain unavailable.

All 18 searches returned an equation, but none met the frozen numerical recovery threshold. On the rational task, Genetik's standalone deterministic rational fitter recovered to normalized RMSE `6.39e-17`; every evolutionary search was worse. The mixed-task rational-control process completed but exported no equation, so all nine comparisons to that control are incomplete. On the mixed task, Genetik had the lowest held-out error in 3/3 paired seeds against PySR and in 2/3 against PyOperon, but no search recovered the target.

The next Genetik improvement should focus on **candidate discovery for rational structure**: every Genetik search winner on the rational task is dominated by the separate fitter, while its mixed-task winners are better than either competing search in most paired seeds. A useful next experiment is to test whether a rational structure proposal can be combined with evolution without sacrificing the mixed-task improvements. This report does not propose changing production defaults.

## Frozen design and provenance

- Base: `ff1e91d45a9caf1a5826664d029cbf6f367cddb7`, fetched from `origin/main`; this commit contains the normal merge of PR #90. Worktree branch: `research/three-framework-symbolic-benchmark-20261201`.
- Protocol: [`plan/study-protocol.json`](../plan/study-protocol.json), SHA-256 `58e06d7d1fa23d5e4ecadfeae4bd3c1d00347d300cc2e31881d9df1b9b896c8c`. Freeze record: [`plan/freeze-record.json`](../plan/freeze-record.json). It pins the generated source, assessor bytes, data, framework versions, and built Genetik adapter. Seed schedule: `98231, 98232, 98233`, shared across both tasks and all three search arms.
- Each task used 96 training inputs and 384 disjoint held-out inputs on `[-1,1]`. Input hashes: rational training `4321a20090433ebee65c04347838417685eb8b1bd28c79341cf8d5569b42ce46`, rational held-out `67cac2abda73a6a4834434806b9efdc2de2012999c597e5292d0b2fe08739298`; mixed training `9ba8530d505e59ac79d42c54a10ce4528751f37c159e0f1389b7dd6e7cbf7f2c`, mixed held-out `c55b00f2790b5464176efa65c476ed9989fbdb77cd0a236a142c02444f5b7a34`.
- The formulas are confined to the post-freeze data generator and assessor sources. Search and fitting received training CSVs only; held-out rows were not opened until every winner was frozen. The screen used the shared `+,-,*,/,sin` operator set, common 20-second internal search stop and 120-second single-core/6-GiB supervisor envelope. The frozen recovery threshold is held-out RMSE divided by `max(1, RMS(training targets)) <= 1e-6`.
- Framework versions, engine settings, coefficient fitting differences, selection rules, and the per-framework meaning (or absence) of native work counters are frozen in the protocol. PySR native evaluation counts are not exposed by the adapter. Operon reports candidate-fitness, residual, and Jacobian evaluations. Genetik reports candidate and fitting-loss counts. These units are not interchangeable.

## Command qualification and scoring

Before target execution, all three actual bounded search commands and the rational-control command were run on neutral synthetic data. Each exported an equation that an independent scorer read and evaluated against public predictions. A verifier subprocess failure propagated as a nonzero bounded-command exit. Preflight histories, including recoverable adapter issues and successful final rehearsals, are retained under `logs/preflight/`. The package runner validated the frozen protocol, data and executable hashes before launching target commands.

The search schedule completed 18/18 processes with an equation captured in 18/18 cases. Both deterministic controls ran: rational control captured an equation; mixed control did not. Timeouts and missing equations are represented separately in the raw records. Winners were frozen to `outputs/frozen-winners.jsonl`, SHA-256 `48e3b8398709878291a1b3be599f2d541e9872dda55edda068f88357872e01fa`, before held-out assessment. The full raw process receipts and machine-readable outcome rows are retained in `outputs/raw/` and `outputs/run-records.jsonl`.

The originally frozen assessor source is preserved byte-for-byte at SHA-256 `c0ed8e38315b2f9bc75ed91d7fc837df337aaf8949005e46d5e53acadcd183e8`. Its post-freeze run exhausted resources during symbolic simplification and was killed before it wrote an assessment file. This is a retrospective assessment limitation, not a search failure. The additive bounded assessor [`source/assess_frozen_bounded.py`](../source/assess_frozen_bounded.py), SHA-256 `020a9c950f8349923982df2e1c99eee431cc5fcf72e811bc39cb9422960c5d4f`, produced `outputs/assessment-bounded-v2.jsonl`, SHA-256 `3f2ecfae1feae519bca17dcdfff240a199ccf2d3bfef2df9135342c7af94c77f`. It calculates held-out predictions independently and uses conservative source-division checks: unsupported function-containing divisors remain `uncertain`; polynomial divisors are checked on closed `[-1,1]`. Exact identity remains unresolved unless the bounded rational-only proof succeeds. The earlier bounded-v1 assessment is retained as a separate artifact and was superseded only to handle nested division in a denominator without discarding a finite held-out score.

The table above records **historical syntax-based labels only** from the original bounded assessor output. Those counts do not demonstrate rational structure or target recovery. The corrected assessment separates literal operator presence (`Div`, `sin`, etc.) from demonstrated structure: it tests whether the complete candidate is a rational function of the single shared SymPy variable. This rule requires the complete expression to reduce to a rational function and preserves source-level division restrictions when proving exact target identity. None of the 18 evolutionary winners is a complete rational function (each contains `sin`); the rational control is. Operator presence by itself is not a structural classification. Numerical recovery remains a separate score.

| Task | Framework | Family recognized | Uncertain | Exact target proofs |
|---|---|---:|---:|---:|
| Rational | Genetik | 1/3 | 2/3 | 0/3 |
| Rational | PySR | 1/3 | 2/3 | 0/3 |
| Rational | PyOperon | 0/3 | 3/3 | 0/3 |
| Mixed | Genetik | 2/3 | 1/3 | 0/3 |
| Mixed | PySR | 1/3 | 2/3 | 0/3 |
| Mixed | PyOperon | 0/3 | 3/3 | 0/3 |

Corrected labels use a mathematical rule. **Literal operators** are simply operators present in the parsed candidate. **Demonstrated rational structure** means SymPy confirms that the complete candidate is a rational function of the shared variable `x0`; this does not assert target identity. The corrected screen results are:

| Task | Framework | Division present | `sin` present | Complete expression rational function |
|---|---|---:|---:|---:|
| Rational | Genetik | 1/3 | 3/3 | 0/3 |
| Rational | PySR | 1/3 | 3/3 | 0/3 |
| Rational | PyOperon | 0/3 | 3/3 | 0/3 |
| Mixed | Genetik | 2/3 | 3/3 | 0/3 |
| Mixed | PySR | 1/3 | 3/3 | 0/3 |
| Mixed | PyOperon | 0/3 | 3/3 | 0/3 |
| Rational control | Genetik | 1/1 | 0/1 | 1/1 |
| Mixed control | Genetik | unavailable | unavailable | unavailable |

## Corrected offline findings

The corrected assessment source is `source/assess_frozen_corrected.py` (SHA-256 `3f4fb15e8ea7c2c08ba9d8ff7f75a024eb9dbcb6dcd670b4b447518be6c5a937`) and its output is `outputs/assessment-corrected-v1.jsonl` (SHA-256 `8eab88ca75868b8d147ad652c93fd51924e558622e918853b53f985ea1d5a196`). It preserves each original historical classifier label and adds its own fields; it does not overwrite the original assessor sources or outputs. Self-tests establish: (1) the exact rational target is rational and identical with a valid source domain; (2) `(1+x0)/(2+x0)` is rational but not the target; and (3) multiplying the target by `(x0-1)/(x0-1)` is algebraically identical after cancellation but is rejected as exact target recovery because the source denominator has a zero at `x0=1`. The regression also verifies the Genetik rational-control vector schema and the unavailable-versus-mismatch distinction. All symbolic checks use the same SymPy symbol on each target and candidate.

Two PySR winners have source-domain holes on `[-1,1]`: rational seed `98233` has a nested source divisor `x0` and held-out normalized RMSE `0.000452263`; mixed seed `98232` has source divisor `x0 * 0.8577392574235273` and normalized RMSE `0.000741124`. Both are domain-invalid even though finite held-out scores are retained.

The mixed standalone rational-control process exited normally at the supervisor level but returned native status `resource_limit`, reason `prediction evaluation allowance`, with no equation. Saved counters: 9 families attempted, 8 fitting-loss attempts, 590 LM objective evaluations, 253 Jacobian evaluations, 980,224 LM arithmetic operations, 19,776 fitter arithmetic operations, and 17,805 linear-algebra operations. Its comparison against all nine mixed-task search results therefore remains unavailable/incomplete.

The configured native stop was 20 seconds. The recorded full fit-call times were: Genetik 20.002–20.027 s (rational) and 20.002–20.010 s (mixed); PyOperon 20.029–20.033 s (rational) and 20.031–20.043 s (mixed); PySR 77.507–80.516 s (rational) and 78.100–80.690 s (mixed). These are measured fitter-call durations, not the configured stop value; in particular PySR's measured call duration substantially exceeded its configured 20-second timeout. Startup and end-to-end supervisor measurements remain separate in the scorecard.

Exported equations were compared against the saved native prediction vectors using the existing scorer tolerance (`rtol=2e-7`, `atol=2e-7`). The Genetik rational control now correctly compares its `public_model_predictions` vector: 96/96 training rows match exactly (zero mismatches; maximum absolute difference 0). Every available PySR vector matched. Four of six PyOperon vectors matched; two had mismatches: rational seed `98232`, zero-based training row 11 (1/96; maximum absolute difference `2.27165595e-7`), and mixed seed `98231`, rows 3, 4, 5, 8, 10, 18, 25, 28, 35, 38, 42, 44, 47, 53, 68, 73, 75, 82, 94 (19/96; maximum difference `5.65740820e-7`). The rows and tolerance result are recorded in the corrected assessment. Held-out scoring remains an independent evaluation of the frozen exported equation.

Recomputed normalized scores match the prior retrospective scores within `1e-15`; every paired decision is unchanged. The two missing mixed-control comparisons remain unavailable.

## Scorecard and interpretation

See [`SCORECARD.md`](SCORECARD.md) for all 20 outcomes, equations, corrected node counts, errors, domain results, work counters, elapsed CPU/wall time, paired comparisons, and control costs. The historical assessor labels are preserved in the original bounded-v2 output; corrected labels and native-prediction checks are in `outputs/assessment-corrected-v1.jsonl`. Summary:

| Task | Genetik | PySR | PyOperon | Rational fitter control |
|---|---:|---:|---:|---:|
| Rational | 0/3 numerical recoveries; 3/3 equations | 0/3; 3/3 equations | 0/3; 3/3 equations | recovered, norm. RMSE `6.39e-17` |
| Mixed rational + sinusoid | 0/3; 3/3 equations | 0/3; 3/3 equations | 0/3; 3/3 equations | no equation exported |

The frozen equations are numerically distinct from exact structural recovery: no evolutionary search established exact target equivalence. PySR's rational seed 98233 winner is invalid on the full domain because it has a source-level divisor that vanishes at zero; its finite held-out error is still reported. Other domain classifications remain `uncertain` wherever source-level conditions could not be certified. Held-out finiteness alone is not a whole-domain guarantee.

On mixed-task normalized error, Genetik beat PySR in all three pairs (0/3 losses, 0 ties) and beat PyOperon in two pairs (1/3 losses, 0 ties). On the rational task, Genetik beat PySR in all three pairs (0/3 losses, 0 ties) and beat PyOperon in two pairs (1/3 losses, 0 ties). The rational PySR seed 98233 output is numerically scored at norm `0.000452263`, but is whole-domain invalid because a source divisor vanishes at zero. Against the rational control, all nine rational search winners were worse; the mixed control has no score, leaving all nine mixed comparisons incomplete.

PySR's total end-to-end CPU was about `233.6 s` on rational and `236.1 s` on mixed, versus Genetik `53.1 s` and `53.0 s`, and PyOperon `60.5 s` and `60.3 s`. These totals include three runs per task; startup, internal search/fitting time, and outer wall time are in the scorecard. Rational-control costs were approximately `0.02 CPU s / 0.081 wall s` per call. The fixed common search allowance did not equalize wrapper startup costs, which are reported rather than removed.

## Integrity and scope

The closed PR #90 evidence, historical prototype commits, and ledger were not modified. This study only adds benchmark evidence and adapters in its research package; no production algorithm or default was changed. Verify the frozen winner digest from the package `outputs/` directory with `sha256sum -c frozen-winners.sha256`.
