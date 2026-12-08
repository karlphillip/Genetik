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
process-ledger lock. The new protocol digest and append-only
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

The amendment changes the lifetime invocation cap once, from 13 to 16. The
successor contains exactly these nine invocations in frozen order: the six
I.13.12 / I.12.11 seed slots, campaign verifier, campaign scorer, and
aggregator. Worker plus supervisor reservations total 971 CPU-seconds; outer
termination deadlines total 1,029 wall-seconds. Existing 1,800-second
lifetime CPU and wall caps remain unchanged. At the recorded prior charges,
the projected totals are 1,694.270748 CPU-seconds and 1,752.4578214000212
wall-seconds. No other invocation is authorized.

The admitted successor is a separate immutable program package. Its
`runs/<run-id>/` tree is the only source of new run outputs and candidate
exports. Repeated task/seed IDs resolve inside this new package; no prior
package output is an input. An existing output path is never replaced.

Admission writes the package first, then appends one hash-chained event under
the ledger lock, then updates the replaceable budget cache. A retry can recover
the cache if interrupted after the event, but refuses a damaged package or a
ledger that advanced after a pre-event interruption. Concurrent retries
serialize under the same lock and cannot append another admission. Normal
`run-program` order and one-use reservation checks remain in force.

## Disposable verification

`tests/test_successor_campaign_admission.py` uses a copied seven-receipt
ledger. It runs the normal CLI admission path and checks the event chain,
interrupted cache recovery, concurrent retries, incorrect receipt evidence,
budget exhaustion, and duplicate-run refusal before another reservation can
launch. Negative cases include a wrong proposal digest and the archived
successful verifier receipt supplied where a runner receipt is expected. The
suite passes seven tests. The existing
charged-preflight suite also passes seven tests. Protocol validation confirms
the derived plan reserves 971 CPU-seconds and 1,029 wall-seconds for exactly
nine runs.

The saved, byte-identical predecessor program and its admission record are
under `inputs/`; they let clean checkouts reproduce the fixture without the
original machine paths. Their absolute runtime pins remain untouched in the
frozen protocol bytes. Live admission and all six target slots remain pending
independent review.
