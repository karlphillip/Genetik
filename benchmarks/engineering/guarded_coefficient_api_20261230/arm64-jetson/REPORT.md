# Guarded coefficient refinement API — ARM64 qualification

## Decision

The pinned public API proposal passed this ARM64 portability qualification on
the two fixed archived synthetic panels. The installed public header reproduced
the native prototype's exact decisions and selected expression strings for all
610 returned incumbents from 769 scheduled cases. It preserved all 159 upstream
refusals. Release and full chunked ASan/UBSan observations, counters, policy
outcomes and per-case record hashes agree. TSan contract tests passed.

This is an engineering replay, not fresh statistical evidence, an identity
proof, a hard memory-bound qualification, or a measurement of whole-search
speed.

## Pins and environment

- API proposal: `2bb577fb32ebff4652c3c8640079bbd1d220b03c` (direct child of
  production base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`).
- Qualification/evidence checkout: `d4b69ac384b35c895b0cea8135bf6c3af72f8472`,
  whose sole parent is the API proposal above.
- Native reference: `660d10cf9b0ae5ae13bdf96be51a497364f29597`.
- Host: Linux aarch64 Jetson, GCC 13.3.0, CMake 3.28.3, Python 3.12.3,
  mpmath 1.2.1, SymPy 1.12.
- Release worker flags: C++20, `-O3 -DNDEBUG -ffp-contract=off -fno-fast-math
  -pthread`, warnings as errors. Sanitizer worker: `-O1
  -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie`; leak detection
  disabled. TSan contracts: `-O0 -fsanitize=thread`.

All checked-in task and reference checksums passed. The manifest snapshots
extracted from the pinned source commits validated. The working source tree was
not edited. `JETSON_TASK.md` and `README.md` are present at this branch's task
path; a top-level `PLAN.md` is not present there, so the complete published
`JETSON_TASK.md` and `README.md` procedure was followed.

## Exact panel results

| Panel | Scheduled | Upstream refusals | API results | Guarded proofs | Guard vetoes | Strict hits before → after |
|---|---:|---:|---:|---:|---:|---:|
| Historical audit | 513 | 150 | 363 | 301 | 10 | 363 → 363 |
| Confirmation | 256 | 9 | 247 | 162 | 3 | 244 → 246 |
| **Total** | **769** | **159** | **610** | **463** | **13** | **607 → 609** |

Guarded proof counts, O/U/G proof counts, losses and vetoes were independently
recomputed from the archived scored records. Historical O/U/G proofs were
226/300/301; confirmation O/U/G proofs were 62/163/162. G added 75 and 100
restricted proofs respectively. Across both panels it lost zero incumbent
proofs and zero strict numerical hits and made zero incorrect replacements.
The veto case IDs were unchanged:

- Historical: `130900329`, `134900114`, `134900138`, `134900141`,
  `134900144`, `135900003`, `135900102`, `135900105`, `135900114`,
  `135900136`.
- Confirmation: `138900012`, `138900021`, `138900206`.

For every returned case, the production adapter checked the API reason, full
selected expression text, replacement marker, incumbent training match,
layout and pruning counts, validation rows, guard comparisons and trials,
collision count, independent and tied fitting modes, incumbent rows, finite
probes, row-work total and final replacement decision. Each mode's candidate,
check, row, iteration and hit counts matched. The separately rebuilt native
prototype audit compared exact center bit patterns and ordered hit vectors
against the retained Python reference; the audited difference set was empty.
The public API deliberately does not expose those intermediate center vectors
or hit lists, so this is an upstream offline audit, while the public adapter
comparison covers exposed decisions, expression trees, counters and outcomes. Ordered IDs and input/output
hashes matched. `summary.differences` was empty on both panels. The separately
run scorer produced byte-identical per-case CSVs to the pinned x86-64 scoring
results; exact score summaries and proof attribution matched the frozen
expected data.

## Resource measurements

Worker time includes worker process startup, packet parsing, input/problem
construction, API calls and output. It excludes compilation, fixture
extraction and independent offline scoring. RSS is each panel worker's maximum
reported peak. Release workers were limited to 180 CPU seconds, 300 elapsed
seconds and 512 MiB address space. Sanitizer panels used chunks of at most 16
calls, at most 180 seconds per slice, and a 900 CPU / 1,200 elapsed seconds
whole-panel cap.

| Mode / panel | Process CPU (s) | Elapsed (s) | Peak RSS (KiB) | Calls / chunks | Max slice elapsed (s) | Charged row evaluations |
|---|---:|---:|---:|---:|---:|---:|
| Release / historical | 1.997291 | 2.044966 | 23,696 | 363 / 1 | 2.031 | 12,523,604 |
| Release / confirmation | 0.966288 | 0.989196 | 23,160 | 247 / 1 | 0.980 | 5,146,976 |
| ASan+UBSan / historical | 410.395458 | 411.721349 | 23,820 | 363 / 23 | 31.827 | 12,523,604 |
| ASan+UBSan / confirmation | 259.911864 | 260.654229 | 23,312 | 247 / 16 | 22.952 | 5,146,976 |

The combined Release workers consumed 2.963579 CPU seconds / 3.034162
elapsed seconds; the combined sanitizer workers consumed 670.307322 CPU
seconds / 672.375578 elapsed seconds. Both sanitizer panels completed within
their respective limits. Their uncompressed output hashes equal Release's
output hashes. No LeakSanitizer
claim is made because leak detection was disabled as specified. TSan was used
for the concurrent API contract only, not for panel execution.

## Independent audits and implementation review

- The pinned native `verify.sh` offline scoring, proof and witness audit passed
  for both panels, with no case-row differences.
- The saved attribution audit and the live Release+ASan/UBSan proof attribution
  both matched `attribution.json` exactly. The reference disposition remains
  restricted real-function identity, distinct from strict binary64 prediction
  hits and assessment errors.
- The new focused Release contracts and quickstart passed (2 CTests); the
  portable manifest listed 166 intended tests. The relocated installed prefix,
  external multi-translation-unit consumer and both coefficient quickstarts
  built and ran successfully.
- The TSan concurrent contract passed.
- Fresh independent read-only review of the exact 16-file proposal diff found
  no blocking correctness issue. The reviewer inspected the public API and
  arithmetic helper, expression grammar/limit checks, tests and docs. Review
  confirmed row charges occur before evaluation, layout handling is bounded,
  ownership and borrowed lifetimes are documented, cancellation is polled at
  stage/row boundaries, and layout tie handling is deterministic. Review
  limitations: there is no hard allocation/RSS cap, the one-literal local
  neighbor test is not a proof of identity, the finite probe grid is not a
  global domain-safety proof, and allocation or unexpected operational
  exceptions can propagate.
- Hosted workflow status was checked at run IDs `52735687817` (proposal head)
  and `52736552787` (investigation head); both were still in progress at the
  time of this report. Their eventual conclusions are not asserted here.

## Reproduction and retained data

See [REPRODUCE.md](REPRODUCE.md). The records directory contains the complete
sanitized public API observations and timing metadata for Release and
ASan/UBSan on both panels. `scores/` contains the independently regenerated
per-case score CSVs and summaries; `proof-attribution.json` records the
independent identity/witness join. These contain no training tables,
assessment rows, temporary build paths or binaries.

## Limits of this result

The full panel confirms deterministic ARM64 behavior against these two saved
panels; it does not establish a general cross-platform libm guarantee,
mathematical identifiability, global equivalence, arbitrary-domain safety,
production memory guarantees, or performance during evolutionary search. The
API remains explicitly opt-in and does not change `symbolicRegression()` or
`reconstructCoefficients()` defaults.
