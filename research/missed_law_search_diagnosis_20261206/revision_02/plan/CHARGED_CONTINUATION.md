# Reviewing the charged continuation

The CLI derives the proposed nine-slot protocol from the original frozen package.
On the original Jetson worktree, restore the qualified adapter to a fresh path
outside the tracked source tree and use the read-only planning command. Use the
original frozen program directory containing the failed preflight receipt. The
original runtime and manifest paths must resolve on this host.

```sh
python3 -B scripts/research_execution.py plan-charged-program \
  --predecessor-dir "$original_frozen_dir" --adapter "$restored_adapter" \
  --write-proposal "$proposal_json"
sha256sum "$proposal_json"
```

Review the proposal and its digest, including all six seeds/slots, assessment
bindings, executable and source hashes, environment and budgets. The proposal
imports the four saved checks as qualification evidence. The failed historical
invocation keeps its receipt and charges. The nine future invocations reserve
926 CPU and 1,029 wall seconds including supervisor allowances.

After independent review, the operator can admit the reviewed proposal with
the following command. The new package needs its own evidence directory.

```sh
python3 -B scripts/research_execution.py admit-charged-program \
  --predecessor-dir "$original_frozen_dir" --adapter "$restored_adapter" \
  --destination "$continuation_dir" --reviewed-sha256 "$reviewed_digest"
```

Admission locks the existing ledger, checks the exact charged head and installs
one write-once event. A retry reconciles an interrupted admission cache update.
Use ordinary `run-program` and `verify-program` with the admitted directory.
Repeated completed runs return the original receipt. An unresolved reservation
blocks further launches and preserves the evidence for investigation.

The portable CLI regression uses the archived charged ledger and real saved
qualification files with native synthetic stage commands and disposable data.
The plan command checks the production Jetson runtime hashes on that host.
