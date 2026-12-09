# Append-only successor admission gate

This revision implements the separately reviewed continuation of the frozen
missed-law proposal. The gate is offline until its command is run against the
live ledger; this PR did not admit it, launch target work, or write a live
ledger.

## Admission bindings

`scripts/research_execution.py admit-successor-campaign` accepts only the
reviewed `SUCCESSOR_PROPOSAL.json` SHA-256 recorded in
`plan/APPEND_ONLY_SUCCESSOR_ADMISSION.json`. It reads the pinned predecessor
protocol (`818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517`)
and obtains the exact predecessor event-chain head while holding the existing
process-ledger lock. It requires the head to equal the reviewed pin
`b48463e4850eae338ab4633ffcf667785a3bdab7c882d51d37529bed520b4fd4` before
admission. The new protocol digest and append-only
`successor_campaign_admitted` event bind that head, predecessor protocol,
proposal digest, and all seven receipt identities.

The seven receipt records are pinned in the policy file. Each is checked by
run ID, stage ID, status, receipt bytes, and exact CPU and wall charge. The
gate also reads each completed ledger event and its referenced live receipt.
It requires one failed preflight and the six recorded runner terminations,
seven paired reservations/completions, no unresolved reservation, and totals
of 723.270748 CPU-seconds and 723.4578214000212 wall-seconds. The preflight
ledger event predates the `stage_id` field; its stage binding is therefore
verified from the hash-pinned receipt itself.

The authenticated predecessor protocol remains byte-identical at SHA-256
`818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517`. Its
single `execution-gate` artifact records the historical validator source at
commit `b3c20edc015905be21db9e406cfca37add57b6e8`, whose
`scripts/research_execution.py` blob hashes to
`368998029516f13939cd92d648699b4465c477ad03b4da2fa8e22c1114592c50`. The
current historical worktree has newer bytes at that frozen absolute path. For
this exact authenticated predecessor only, validation reads the compressed
source archive under `inputs/`. The archive was extracted from the pinned Git
blob and has SHA-256
`fbe9c08299250b34d87f7ee7221544670a987700bc5e1ce1e9b714bd6402593e`; after
decompression its bytes verify against the historical source SHA above. This
makes provenance validation independent of shallow checkout history. The
frozen package digest and all other artifact checks remain unchanged; an
unrelated artifact mismatch or corrupt/missing source archive still refuses.
Successor generation rewrites that one artifact to the current reviewed gate
path and hash, and the normal successor validator continues to require those
current bytes.

The amendment changes the lifetime invocation cap once, from 13 to 16. The
successor contains exactly these nine invocations in frozen order: the six
I.13.12 / I.12.11 seed slots, campaign verifier, campaign scorer, and
aggregator. Worker plus supervisor reservations total 971 CPU-seconds; outer
termination deadlines total 1,029 wall-seconds. Existing 1,800-second
lifetime CPU and wall caps remain unchanged. At the recorded prior charges,
the projected totals are 1,694.270748 CPU-seconds and 1,752.4578214000212
wall-seconds. No other invocation is authorized.

The admitted successor is a separate immutable program package. Its six
search manifests are regenerated and pinned under `inputs/`; each points its
trace and snapshot paths into that search's own `runs/<run-id>/capture/`
directory. The adapter's `snapshot-commits.jsonl` and `latest.json` are
co-located with the snapshots, and candidate exports are under
`runs/<run-id>/outputs/`. These successor-owned paths are listed in the
admission record. Repeated task/seed IDs resolve inside this new package; no
prior package output is an input. An existing output path is never replaced.

Admission writes the package first, then appends one hash-chained event under
the ledger lock, then updates the replaceable budget cache. Before replacing a
stale cache, a retry verifies the frozen package digest and validates a
reconstructed cache against the committed admission event and complete event
chain. A refused retry leaves both cache and event bytes unchanged. A retry
can recover the cache if interrupted after the event, but refuses a damaged
package or a ledger that advanced after a pre-event interruption. Concurrent
retries serialize under the same lock and cannot append another admission. The
authenticated admission carries the reviewed saved qualification into normal
run authorization and `verify-program`. Normal `run-program` order and
one-use reservation checks remain in force.

## Disposable verification

`tests/test_successor_campaign_admission.py` uses copied receipts and
disposable ledgers. Thirteen tests cover the normal CLI admission path, exact
predecessor-head refusal, package/cache validation before retry repair,
interrupted and concurrent retries, incorrect receipt evidence, budget
exhaustion, and duplicate-run refusal before another reservation can launch.
Negative cases include a wrong proposal digest and the archived successful
verifier receipt supplied where a runner receipt is expected. An end-to-end
disposable CLI campaign runs all nine slots in frozen order through the real
bounded-program validator and pipeline descriptor with inert stage commands;
it verifies 16 lifetime reservations and unchanged predecessor capture
hashes. The added predecessor-artifact regressions exercise the real bounded
program validator against the reported worktree mismatch, accept only the
exact archived Git bytes, reject corrupted archived bytes, and retain refusal
for a mismatched second required artifact. Protocol validation confirms the
derived plan reserves 971 CPU-seconds and 1,029 wall-seconds for exactly nine
runs.

The saved, byte-identical predecessor program and its admission record are
under `inputs/`; they let clean checkouts reproduce the fixture without the
original machine paths. Their absolute runtime pins remain untouched in the
frozen protocol bytes. This PR only tests disposable ledgers and inert
synthetic stages. Live admission and all six target slots remain pending
independent review.
