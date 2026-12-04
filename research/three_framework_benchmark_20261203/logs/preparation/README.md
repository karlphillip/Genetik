# Pre-freeze preparation notes

A first `freeze-program` validation rejected duplicate runtime identities because both pinned virtual-environment Python links resolve to the already pinned `/usr/bin/python3.12` executable. It occurred before ledger initialization and before any invocation reservation. The allowlist now pins the common interpreter once and separately pins each venv's `pyvenv.cfg`. The corrected bounded program froze successfully; no target or synthetic search ran under the rejected draft.
