# PySR deadline screen: stopped at qualification

## Outcome

The campaign stopped before any target search. The required real-adapter synthetic qualification timed out before it durably captured a complete Hall of Fame. This is a qualification failure, not a PySR target result. No target run was launched and no target HOF was assessed.

The frozen comparison remains two laws, three seeds each, with the archived #114 Genetik exports as comparator. The frozen runtime was PySR 2.7.2 / Julia 1.10.3 / SymbolicRegression.jl 2.7.2 under CPython 3.12.3, deterministic serial execution on one CPU. The four operators were +, −, ×, ÷ and unary sin. Target search settings, data hashes, training-only HOF selection (native loss, complexity, then lexical equation), and slot order are recorded in `PRETARGET_FREEZE.json` and the r05 frozen package. The actual six-row assessment input was preflighted successfully: exact order and comparator bindings passed, and held-out values were not read. The capture-contract tests passed (4 tests): complete pre-cutoff artifacts qualify; partial and late files do not; an earlier valid capture survives a later interrupted write. Those tests did not substitute for a successful live PySR adapter qualification.

## Qualification failure

The bounded invocation `synthetic-pysr-capture-qual-r05` used the real PySR adapter on the synthetic training fixture. Its 17-second worker wall limit plus 3-second gate allowance charged 25 CPU-seconds and 20.104334 wall-seconds. It timed out (worker return code -15), with 14.748253 seconds charged CPU, 13.994462 seconds target CPU, and 0.753791 seconds supervisor CPU. It wrote a 3,041-byte Julia checkpoint and `capture-protocol.json`; it did not write a run record or complete HOF capture. The read-only qualification checker was exercised and failed because `capture/captures.jsonl` did not exist; its recorded result is `outputs/qualification/raw/synthetic-pysr-capture-qual-r05/qualification-check.json`. Thus no complete deadline-qualified artifact can be accepted. The failed receipt is preserved at `outputs/package-r05/runs/synthetic-pysr-capture-qual-r05/receipt.json`; the corresponding raw directory is preserved under `outputs/qualification/raw/`.

## Six scheduled rows

Every slot remains in the denominator. “Missing evidence” means no target execution occurred; it does not mean a candidate was disproved or symbolically unresolved. The Genetik values are from the six verified archived #114 exports.

| Task | Seed | PySR outcome | PySR exact | PySR selected NRMSE | Genetik held-out NRMSE |
|---|---:|---|---|---:|---:|
| feynman_I_13_12 | 202612061 | Not run (qualification failed) | Missing evidence | — | 0.405518341738 |
| feynman_I_13_12 | 202612062 | Not run (qualification failed) | Missing evidence | — | 0.506082721619 |
| feynman_I_13_12 | 202612063 | Not run (qualification failed) | Missing evidence | — | 0.357621652952 |
| feynman_I_12_11 | 202612061 | Not run (qualification failed) | Missing evidence | — | 0.244513161609 |
| feynman_I_12_11 | 202612062 | Not run (qualification failed) | Missing evidence | — | 0.279915183533 |
| feynman_I_12_11 | 202612063 | Not run (qualification failed) | Missing evidence | — | 0.156257495481 |

Exact discovery counts are **0 proved, 0 disproved, 0 unresolved, and 6 missing evidence**. Selected-equation performance has **0/6 finite PySR scores** and **0/6 numerical recoveries**; the recovery denominator remains six, with all six outcomes missing. Both task-level paired means are unavailable because no PySR selected score exists for any seed.

The proposed engineering decision is not evaluable. Neither the requirement for at least 2/3 exact successes on each law nor the per-law lower selected-mean-NRMSE comparison was measured. Do not infer either failure or success from the absence of runs.

## Budget reconciliation

| Measure | Charged so far / components | Remaining r05 reservations if targets had been permitted | Combined maximum | Ceiling |
|---|---:|---:|---:|---:|
| External synthetic pipeline preflight CPU / elapsed | 18.356000 / 22.412000 | — | — | — |
| Bounded synthetic PySR qualification CPU / elapsed | 187.326812 / 221.689102 | — | — | — |
| Charged subtotal CPU / elapsed | 205.682812 / 244.101102 | — | — | — |
| Target search reservations CPU / elapsed | — | 672 / 720 | — | — |
| Assessment reservations CPU / elapsed | — | 109 / 48 | — | — |
| CPU seconds | 205.682812 | 781.000000 | 986.682812 | 995 |
| Elapsed seconds | 244.101102 | 768.000000 | 1012.101102 | 1,020 |

Charged-to-date includes nine external synthetic pipeline preflight attempts and all five bounded synthetic PySR qualification invocations across preserved disposable packages. The r05 receipt consumed one invocation; nine remain in its ledger, corresponding to six searches and three assessment stages. No target slots were reserved or launched. The r05 package’s remaining search reservations were 112 CPU seconds and 120 elapsed seconds per slot (104 worker CPU + 8 supervisor CPU; 117 worker elapsed + 3 gate elapsed). Assessment reservations total 109 CPU and 48 elapsed seconds. The cumulative hypothetical maximum for metered external preflights and bounded invocations is 986.682812 CPU-seconds / 1012.101102 elapsed seconds. Local protocol-generation, filesystem, hash-check, and unit-test overhead was not individually timed, so its aggregate cost is unavailable and cannot be certified against the remaining 8.317188 CPU / 7.898898 elapsed margin. The qualification precondition failed; unused budget does not authorize bypassing that gate.

## Evidence

`RESULTS.json` is the machine-readable six-row result. `EVIDENCE.SHA256` pins the protocol, inputs, comparator evidence, all synthetic qualification receipts, the failed output, and this report. No Genetik search, target PySR run, or live ledger write occurred.
