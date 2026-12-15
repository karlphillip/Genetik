# Local delegated research authority

## Architecture

The authority has four distinct roles:

1. A local administrator installs a root-owned, read-only policy in `/etc/genetik-authority/`. The policy delegates fixed CPU, elapsed, invocation, repair, measurement, scope, access, source-path, protocol, and executable ceilings. It is not writable by the requester or research worker. An empty `delegations` list authorizes no execution.
2. The requesting coordinator connects to a systemd-activated Unix socket. The socket group and Linux `SO_PEERCRED` restrict callers to the configured UID. Requests identify a previously delegated invocation; they cannot supply limits, commands, approval assertions, or new protocols.
3. The root-owned authority and installed research gate verify the frozen program, exact file digest marker, declared artifact hashes, pinned Git source commit, and protected canonical ledger snapshot. They bind verified copies into a transient systemd service. The transient service has a dedicated cgroup, CPU accounting/quota, a monotonic runtime ceiling, `KillMode=control-group`, private networking, and a read-only system tree. The gate's writable mounts are limited to that invocation's protected protocol/output snapshot, its protected canonical process-ledger directory, and the frozen input path covered by that bind mount; it receives no writable mount for policy or authority accounting. Before each run the installed gate's read-only `verify-program` path validates prior receipts, captured streams, output slots, and the canonical process ledger; it checks that the requested run ID has not already been reserved.
4. The trusted gate drops each admitted target command to the separate `genetik-worker` UID, clears supplementary groups, sets `NoNewPrivileges`, and applies the existing per-process limits. The worker cannot write the root-owned policy, authority ledger, or installed gate. Completed run evidence is sealed root-owned before later invocations.

The system socket activates one request handler at a time; there is no continuously running authority daemon. Unix sockets, protected files, and systemd's local manager require no network connection. The root-owned authority service is deliberately small but privileged because it must authenticate the kernel peer, reserve the root-owned ledger, snapshot protected inputs, and start the fixed transient unit. Its systemd unit has a bounded capability set, filesystem protections, private networking, and a coarse runtime backstop. It starts only the installed, hash-checked gate entry point. The gate remains part of the trusted computing base because it runs as root to seal evidence, but the per-invocation mount namespace does not grant it writable access to protected policy or authority accounting. The research executable and target scripts run as the unprivileged worker.

The protocol directory may originate in the submitter's writable workspace: the root-owned delegation pins its exact bytes and the service copies them into protected state before execution. The protected source-path allowlist limits which tracked repository subtrees are copied from the frozen Git commit. All other inputs must be listed as hash-pinned regular-file artifacts. Unlisted repository paths and arbitrary files in the caller's checkout are not mounted into the transient unit. OS interpreter and shared-library files remain part of the locally installed operating-system trust base; the deployment does not claim a hermetic operating-system image.

Every reservation is fsynced before input snapshotting and consumes its full reserved allowance after success, failure, or interruption. The service measures its own cgroup CPU from reservation time and adds the transient worker cgroup CPU, so setup, output draining, and worker descendants share the per-invocation budget. A stable invocation-to-unit name lets restart recovery stop and inspect the prior cgroup before it closes an interrupted reservation. A measurement interruption is terminal for that delegation. A stale, active, or unaccounted cgroup blocks further admission. A new request cannot reuse a reserved invocation ID.

## Current qualification status

The candidate contains socket and service units, an installer and rollback script, a read-only health check, a request client, a privileged disposable cgroup qualification command, root-owned input snapshots, a transient cgroup launcher, and the gate's explicit worker UID drop. Ordinary installer errors trigger cleanup of only the files and identities created by that invocation; protected authority state and accounting are preserved. A forced power loss or SIGKILL can prevent shell cleanup, so the administrator must inspect the retained state and rerun the idempotent installer or rollback script. The Python authority tests exercise policy, reservation, restart, duplicate, concurrency, and artifact-snapshot logic. They are unprivileged tests and do **not** prove cross-UID behavior, systemd cgroup accounting, descendant cleanup, mount substitution resistance, installed policy protection, or installer rollback on this Jetson.

No privileged installation was made. This Codex process is UID 1000; `sudo -n true` reports that a password is required. The existing systemd user scheduler is the same UID and is not an authority boundary. The installed system qualification therefore remains outstanding and must be run after an administrator reviews and installs the candidate. A hosted or mocked test cannot replace it.

The Stage D-specific correction is not activated. The existing preparation request and all historical research records remain unchanged. The authority source now exposes a protected correction activation operation: it verifies the root-protected correction, operator authorization and independent review bundle, snapshots both protocols and predecessor evidence, and delegates append-only migration to `research_execution.py`. It durably reserves the complete activation envelope before recovery work and divides it into the configured finite number of attempt slots. A restart waits while a prior transient unit is active; after it is inactive, the service reconciles its systemd CPU usage and boottime, charging the full slot when systemd cannot retain a counter. It then may retry only the same reviewed migration within unused slots and the original envelope. If the gate committed a successor, restart verifies that exact commit and completes the authority record without rerunning it. If no bounded slot remains or systemd cannot prove that the prior unit is inactive, execution stays blocked; no allowance is reset or replenished.

Remaining integration and qualification conditions are:

- The exact Stage D predecessor is independently verifiable with `research_execution.py verify-program`. It reports one reserved invocation and the failed receipt SHA recorded below; captured output hashes match the receipt. The protected canonical process ledger remains authoritative for historical charge continuity; the separate authority ledger records new reservations and the reviewed correction activation.
- Stage D remains inactive. The corrected successor and a gate dry run against disposable copies of the predecessor and canonical ledger now pass; the retained bundle is `Genetik-data/engineering-reviews/local-authority-20261215/stage-d-successor-review-r3/`. Its authorization and review documents are explicit test fixtures and do not authorize or activate Stage D. The original request remains byte-identical, but its 90-second build reservation is below the retained four-artifact build measurements. `docs/STAGE_D_RESOURCE_REDISTRIBUTION_PROPOSAL.json` is a separate inactive proposal that increases invocation reservations and reduces non-invocation reserves by equal amounts, preserving the 2,700 CPU-second, 3,600 elapsed-second and 10-new-invocation totals. Its exact successor and allocation still require genuine independent review and fresh operator authorization.
- The existing authority ledger is root-owned against ordinary requesters and workers, but the root service is the trusted writer. A compromise of that installed authority code or the Jetson administrator is outside the unprivileged requester/worker boundary; full-machine physical rollback is also outside it.
- The privilege separation and cgroup termination script has not run on the kernel. Its disposable qualification command must pass before any real allocation is activated.
- The unchanged prepared request has not been admitted through this authority. The service must not be given a Stage D policy entry until independent review verifies the actual predecessor chain, corrected successor protocol, all ten fresh invocation identities, and remaining resources.

Until those gates pass, do not install a research delegation, activate Stage D, or treat a unit-file verification as deployment qualification.

## Local installation and rollback

The installer refuses to execute from a requester-writable checkout. First verify the exact reviewed candidate, export its committed files as data, and extract them into a root-only staging directory. The root installer then rechecks the content manifest and systemd units before installing only hash-listed components with read-only modes. It refuses to overwrite different pre-existing files, creates only the dedicated `genetik-submit` group and `genetik-worker` account, creates a root-owned `0400` policy with **no** active delegations, and enables the socket. It does not change sudo policy, AppArmor, global namespace settings, existing engineering units, or compiler/search configuration.

```sh
set -euo pipefail
repo=/home/karlphillip/workspaces/primeResearcher/Genetik
reviewed_candidate=REPLACE_WITH_EXACT_REVIEWED_PR_130_CANDIDATE_SHA
test "$(git -C "$repo" rev-parse "$reviewed_candidate^{commit}")" = "$reviewed_candidate"
stage=$(sudo mktemp -d /run/genetik-authority-install.XXXXXX)
git -C "$repo" archive --format=tar "$reviewed_candidate" scripts docs |
  sudo tar --extract --file=- --directory="$stage" --no-same-owner --no-same-permissions
sudo chown -R root:root "$stage"
sudo chmod -R go-w "$stage"
sudo sh -c 'cd "$1" && sha256sum --check --strict scripts/local_authority_install_manifest.sha256' sh "$stage"
sudo python3 -B "$stage/scripts/check_local_authority_install_manifest.py" "$stage"
sudo "$stage/scripts/install_local_research_authority.sh" "$USER"
```

Start a new login session after installation so the submitter receives the socket group. Then run the non-authorizing health probe and the actual kernel qualification:

```sh
python3 -B scripts/check_local_research_authority.py
sudo /usr/bin/python3 -B /usr/lib/genetik-authority/scripts/qualify_installed_local_research_authority.py
```

The installed qualification builds a disposable bounded-program package and sends each request over stdin from the configured unprivileged submitter, through the installed systemd-activated socket and production service handler. Request files are not placed under root-only temporary directories. The fixture directory permits traversal only; protected policy and accounting remain private, while the declared executable and input are individually read-only and worker-readable. It exercises durable reservation, input snapshotting, transient systemd gate launch, worker UID/GID drop, CPU and wall termination, descendant cleanup, restricted filesystem access, interruption recovery, captured output, receipts and replay against the protected program and canonical ledger. Expected workload failures retain the client exit code of `1` and are accepted only when the structured response, peer credentials, outcome, receipt and ledger agree; transport errors, authorization refusals, malformed output and wrong peer identity fail qualification. Disposable sentinels and systemd units are exclusively created and removed only if their recorded file identity still matches. Failure evidence is retained. It reads the installed empty policy and refuses to run if any production delegation is active. It runs no scientific protocol. It must report `status: passed`; otherwise do not install a resource delegation. The separate Python test suite remains required for deterministic authorization and ledger behavior. This qualification is privileged and has not been run as part of source review.

After a delegation is independently reviewed and installed by a local administrator, the coordinator submits only a predeclared invocation ID using `submit_local_research_invocation.py REQUEST.json`; the service obtains budgets, objective, executable, protocol and run identity from its protected policy.

Rollback stops and disables the socket, removes only the exact installed units and package files, removes only identities/group membership created by this installation when safe, and moves the protected policy into the preserved state directory. It keeps authority accounting and retired configuration for inspection:

```sh
set -euo pipefail
repo=/home/karlphillip/workspaces/primeResearcher/Genetik
reviewed_candidate=REPLACE_WITH_EXACT_REVIEWED_PR_130_CANDIDATE_SHA
test "$(git -C "$repo" rev-parse "$reviewed_candidate^{commit}")" = "$reviewed_candidate"
stage=$(sudo mktemp -d /run/genetik-authority-rollback.XXXXXX)
git -C "$repo" archive --format=tar "$reviewed_candidate" scripts docs |
  sudo tar --extract --file=- --directory="$stage" --no-same-owner --no-same-permissions
sudo chown -R root:root "$stage"
sudo chmod -R go-w "$stage"
sudo sh -c 'cd "$1" && sha256sum --check --strict scripts/local_authority_install_manifest.sha256' sh "$stage"
sudo python3 -B "$stage/scripts/check_local_authority_install_manifest.py" "$stage"
sudo "$stage/scripts/uninstall_local_research_authority.sh"
```

The installer and rollback commands are themselves local shell programs and must be reviewed from the exact published candidate before running as root. Installation does not request or store passwords, keys, or network credentials.

## Stage D prospective continuation

The existing prepared request remains unchanged at `docs/STAGE_D_LOCAL_AUTHORIZATION_REQUEST.json`, SHA-256 `c51135c35e09194f7f6fd64785370ce50297087817efbcc33a9277eb6b4d17bd`. It is a request record, not an installed policy entry, amendment activation, or permission to execute science.

The verified predecessor is protocol SHA-256 `21c43f835aa87ae7a680cfb2944a5f64b0fdda5177cc4335a731f8a63770946b`, canonical ledger head `b80058a8954947c7d53344c42202b1f7d508b39c7e4961dd337d6c85a6e1ac37`, and failed receipt SHA-256 `035c8d9de959366015e4f00835a4f2d18a64995db82e2feefe247a055b689639`. The receipt reserves one invocation and records 3.076508 CPU seconds and 3.148035726044327 elapsed seconds. The target itself used 0.07650799999999999 CPU seconds and 0.14803572604432702 seconds wall; supervisor charges account for the difference.

The prepared request separates the fresh allocation from the inclusive lifetime totals:

| Resource | New authorized allocation requested | Historical charge | Inclusive lifetime ceiling requested |
| --- | ---: | ---: | ---: |
| CPU | 2,700 s (45 min) | 3.076508 s | 2,703.076508 s |
| Elapsed | 3,600 s (60 min) | 3.148035726044327 s | 3,603.1480357260443 s |
| Invocations | 10 new | 1 reserved | 11 lifetime |

The ten requested invocations comprise fresh build qualification, fresh smoke qualification, and the eight unchanged measurement arms. The existing three-event canonical ledger, failed receipt, frozen protocol, and output evidence remain byte-for-byte preserved. The older expired 2,450/3,100-second ceiling is not added to the new allocation. No prospective deadline has been activated. The original request's arithmetic is internally consistent but its build reservation is not sufficient. The separate redistribution proposal partitions 2,620 CPU-seconds and 3,255 elapsed-seconds across ten invocations (including supervisor reserves), with 80 CPU-seconds and 345 elapsed-seconds for non-invocation work. This continuation did not modify the canonical ledger, activate recovery, or launch a scientific invocation. Independent review and authorization of the successor/proposal remain outstanding.
