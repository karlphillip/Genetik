# Running the Genetik engineering queue

Use this optional Linux tool from a trusted checkout. It runs one local task at
a time and stores the queue, action history, reviews and logs in the common Git
directory under `genetik-engineering/`. It requires Python 3.10+, Git, a configured
Git identity and an authenticated Codex CLI supporting `exec --ephemeral`,
sandbox modes, JSON events and structured output. Publishing also requires
authenticated Git push access and the GitHub CLI. Put the Jetson's local CMake
and CTest on PATH for C++ changes. Nothing in this tool is installed with the
library. No task, publication or timer is enabled by checkout.

## First use

Run from the root of a full clone. Check the CLI and run offline tests first.

```sh
codex exec --help
python3 -B scripts/test_engineering.py
python3 -B scripts/check_evidence.py
python3 -B scripts/engineering.py status
```

A trusted operator supplies a local JSON task. For example, save this as
`out/docs-task.json` after creating `out/`. This example is for a future docs
change and consumes model usage only after resuming and running it.

```json
{
  "title": "Explain how to reproduce a failed qualification",
  "kind": "maintenance",
  "objective": "Add a short worked example to the review guide for diagnosing a failed installed consumer test.",
  "acceptance": "Use the actual install and consumer test names. Give the command and explain what a missing test means.",
  "paths": ["docs/AUTONOMOUS_REVIEW.md"],
  "checks": [["python3", "-B", "scripts/check_hygiene.py"]],
  "rounds": 4,
  "minutes": 90,
  "polls": 180
}
```

```sh
python3 -B scripts/engineering.py add consumer-docs out/docs-task.json --paused
python3 -B scripts/engineering.py resume consumer-docs
python3 -B scripts/engineering.py run consumer-docs
python3 -B scripts/engineering.py status consumer-docs
python3 -B scripts/engineering.py history consumer-docs
python3 -B scripts/engineering.py metrics
```

**Trust boundary.** Only enqueue local assignments and checks you trust. Check
commands and builds run as your user, including code from the candidate tree.
Treat this like running an unreviewed local build. Use an isolated account or
machine with no unnecessary credentials. Do not copy issue or PR text into
executable checks. The allowlist restricts committed paths. It does not sandbox
host commands or prevent reads. Codex sees the repository and diagnostic text.
Keep credentials, sensitive data and sealed assessment material outside it.
Review the title, objective, acceptance criteria and check arguments before
publication because those fields become PR text. Logs may contain sensitive
output. Retain them locally and check disk usage.

## Workflow

1. `add` snapshots the task in SQLite. Use a unique lowercase slug. Each check
   is an argument array, with no shell expansion. Specify individual paths.
   Kinds are `maintenance`, `feature`, `research-plan` (docs only), and
   `evidence` (new files in research only). Only compatible maintenance can
   use the merge command. Choose feature for semantic or public API changes.
2. `run` advances the oldest runnable task or the named task. The coordinator
   fetches main, creates a new branch and worktree under `out/worktrees/`,
   and records the audit. It invokes the developer with workspace write
   access and owns staging and commits. An out-of-scope edit stops the task.
3. At each new commit it checks whitespace and evidence, then runs the
   operator's checks. For C++ and CMake edits it also configures a Release
   build, builds with two jobs and runs CTest with empty-suite rejection.
   Include focused reproducers, required sanitizer, package or compatibility
   gates in the task as applicable. A green local run covers only those checks.
4. A fresh read-only Codex invocation reviews the base-to-head diff without
   receiving the developer's self-assessment. The coordinator checks the CLI
   event log for a successful standalone diff using the full base and head
   hashes before accepting a pass or repair. This establishes that the command
   produced a patch. Human approval and any task-specific audit still require
   separate evidence.
   Findings and test failures return to development. Repeated failures,
   identical source trees, missing output, budget exhaustion and changed main
   stop progress. Every change needs fresh checks and review.
5. `ready` means inspect the local commit and decide whether to publish.
   `publish` and `merge` each require explicit task approval under AGENTS.md.
   The caller must supply the complete SHA shown by status. A task file,
   timer or model response cannot authorize either transition.

```sh
python3 -B scripts/engineering.py publish consumer-docs --head "$REVIEWED_SHA"
python3 -B scripts/engineering.py run consumer-docs
python3 -B scripts/engineering.py status consumer-docs
# Only after qualified status and separate approval of this exact revision
python3 -B scripts/engineering.py merge consumer-docs --head "$REVIEWED_SHA"
```

Publication targets karlphillip/Genetik and main. Each run polls CI once.
Both source and PR workflows must pass with the expected jobs on the approved
head and corresponding base. A failed hosted step can trigger a local repair
within the remaining budget. Changes need fresh approval before updating the
same PR. Resolve GitHub review threads explicitly. Use `revise ID "diagnosis"`
to request a local correction, or `recheck ID` after external review changes.
A clean review and mergeable PR can reach `qualified`. Merge rechecks the
gates, uses a normal merge with a head guard and verifies the merged tree and
ancestry on fetched main. Keep branch protection enabled. The queue retains
worktrees, branches and evidence for the existing verified cleanup procedure.

## Recovering a review or repair

A completed reviewer turn with a valid decision and **zero command events**
gets one automatic read-only retry per candidate. This uses the same cumulative
time allowance and no developer round. A second empty review, malformed log,
CLI failure or missing proof of the requested diff stops progress. A blocked
decision with a recorded command stays blocked. Some sandbox startup failures
can prevent the CLI from emitting a command event even when inspection was
requested. The absence of events alone cannot identify the cause. Inspect the step's
`codex.jsonl`, `codex.stderr`, `decision.json` and `activity.json` as available.
Never infer that a command was denied from a model message alone.

When upgrading, verify the CLI event format in a disposable task before
enabling unattended work. Confirm the review log shows a completed
`command_execution` with exit code zero, a patch in `aggregated_output`,
the requested standalone command and a completed turn. The activity summary
should have `inspected: true`. The two supported forms are the literal Git
command and a shell wrapper such as `/bin/bash -lc '...'`. Older decisions
are left untouched. For a required archive audit, also check its actual command
and exit status in the review log.

If a new local check or independent review requests a repair on the last
developer round, `status` records `pending_repair` with that exact head.
Inspect the finding and remaining time. After explicit approval for extra
developer rounds on that commit, a trusted operator can run

```sh
python3 -B scripts/engineering.py continue-repair consumer-docs \
  --head "$BLOCKED_SHA" --rounds 1 "Correct the missing reproduction step"
```

This records the grant in history and makes the same task runnable on the
next wake. The command keeps elapsed charges, previous failures, branch,
published PR and scope. It rejects a stale head, dirty checkout, changed
main, moved published branch, missing pending finding or exhausted time.
Round grants do not apply to historical blocks without this marker, repeated
findings, ambiguous publication, or scientific programs. Ordinary `retry`
cannot discard a pending repair. The next commit must pass fresh checks and
review and receive its own publication approval.

## Bounds and restart behavior

The example shows the default limits. Rounds count developer invocations.
Minutes cover cumulative local work including tests and review. A subprocess
deadline is enforced for Codex and checks. Git and GitHub calls have separate
120-second timeouts. CI and approval waits do not spend the model and testing
allowance. This is not a token or financial cap. Polls are per published
revision. Metrics summarize action counts, elapsed seconds, repair transitions
and intervention states. Review the event history for the cause of each stop.
For new CLI invocations, `metrics` also reports command and inspection counts
and developer/reviewer token totals from completed turns. Cached tokens are a
subset of input. `missing_usage` counts logged invocations without usable token
data. Interrupted processes may have no summary and totals may be incomplete.

A repository-wide advisory lock excludes a second writer. Status and history
remain readable. Pause between invocations with `pause ID`. A timer cannot
resume a paused task. After a crash the next writer replays only read-only CI
polling. Inspect the worktree and log before `retry ID` for a clean interrupted
development, verification, review or polling action. The prior attempt stays
charged. A dirty checkout, changed base or ambiguous GitHub write needs manual
reconciliation. Preserve the old task and use a new slug for a fresh base.
A timeout or nonzero CLI exit blocks the task. Avoid unbounded automatic retries.
Always use the same trusted coordinator checkout for a queue.

## Evidence and scientific execution

`check_evidence.py` reads regular Git blobs. It rejects missing files, duplicate
or unsafe paths, symlinks, malformed entries and mismatched hashes. With no
arguments it audits each tracked research EVIDENCE.SHA256 at the commit that
last changed it. For current changes use `--base origin/main --head HEAD`.
This checks all entries of changed manifests and changed listed payloads inside
unchanged archive directories. Shared files outside an old archive may evolve.
The checker supports repository paths beginning with research/ and paths
relative to the manifest. It verifies listed bytes only. Scientific completeness,
numerical recovery and exact symbolic equivalence require independent checks.

To replay the missing-bytecode failure and correction from PR 114, run these
commands in a full Genetik clone. The first is expected to exit with status 1.

```sh
python3 -B scripts/check_evidence.py --base 64738b5^ --head 64738b5
python3 -B scripts/check_evidence.py --base eedba9a^ --head eedba9a
```

A research plan does not authorize an experiment. For an explicitly approved,
already frozen and qualified descriptor-based program, the operator can queue
exact run IDs in order, repeating `--run-id` for additional approved slots.

```sh
python3 -B scripts/engineering.py program approved-batch --protocol-dir "$FROZEN_DIR" \
  --approve-sha256 "$APPROVED_PROGRAM_SHA256" --run-id "$APPROVED_RUN_ID"
```

This authorizes dispatch on the next run. Use the clean worktree at the exact
frozen source. The program adapter calls the existing research execution gate
and revalidates the ledger before and after each slot. It requires the next
contiguous IDs and stops on a failed or absent receipt. It cannot grant an
amendment, freeze a protocol, retry a charged run, or handle special continuation
plans. Never use development checks to launch experimental work. Keep other
builds and timing workloads off the machine during measurement.
`assessment_required` means the approved slots completed. Assess scientific
outcomes separately against the frozen criteria. Keep timeouts, exported
selections, held-out accuracy and proved exact equations distinct.

## Optional Jetson timer

The templates assume a checkout at `~/workspaces/Genetik`. Inspect the service
and adjust WorkingDirectory and PATH for the actual checkout, Codex, GitHub CLI
and CMake installation. Confirm noninteractive authentication first. Install only
when ready for queued tasks to run unattended.

```sh
mkdir -p ~/.config/systemd/user
cp scripts/systemd/genetik-engineering.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now genetik-engineering.timer
journalctl --user -u genetik-engineering.service -n 40
```

The timer wakes two minutes after each invocation finishes. To stop future
dispatches use `systemctl --user disable --now genetik-engineering.timer`.
An active service continues to its next stop. No service is required for
manual use.
