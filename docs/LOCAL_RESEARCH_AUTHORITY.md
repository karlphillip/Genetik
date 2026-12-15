# Local delegated research authority

## Purpose

Genetik's repository checks and research ledger are useful admission controls,
but they are not an operating-system trust boundary. A process running as the
repository owner can edit user-owned units, task JSON, and the current
`~/.local/state/genetik` ledger. The existing `genetik-engineering.service` is
a systemd **user** unit with the same UID as the interactive Codex process; it
has no `ProtectSystem`, namespace, or `NoNewPrivileges` restrictions. It is a
scheduler, not an isolation boundary.

The durable boundary must be installed once by an administrator and then
operate without network access. The administrator's installation is the
resource delegation. No terminal prompt, PTY, environment value, caller JSON,
repository file, or model response can expand that delegation.

## Proposed local trust boundary

Use a systemd **system** socket unit and short-lived service activation rather
than a continuously running daemon:

1. A root-owned, read-only policy in `/etc/genetik-authority/` contains the
   overall CPU, elapsed, invocation, recovery, access, and scope ceilings.
   Only the administrator can replace it. The allowed policy is immutable to
   Codex and to every worker.
2. The system socket accepts requests from a dedicated submitter group. The
   activated service checks `SO_PEERCRED`; it does not trust a UID in request
   JSON. The service implementation, verifier, units, and policy are installed
   root-owned. A Unix socket is local and remains available offline.
3. A dedicated authority identity owns persistent append-only accounting in
   `/var/lib/genetik-authority/`. A distinct worker identity executes frozen
   protocol commands in a systemd-controlled unit. The worker cannot write the
   policy or accounting. A task request can select an already delegated scope,
   but cannot supply new ceilings.
4. Admission locks the program, replays the hash chain, checks the exact
   protocol and canonical predecessor state, verifies there is no pending
   reservation, reserves resources, and fsyncs before launch. The charged
   reservation is never returned after failure or interruption. A worker
   restart cannot reuse an invocation identifier.
5. The authority supervises the whole worker cgroup. systemd enforces an
   independent elapsed deadline and kills the control group; the authority
   monitors cgroup CPU accounting against the cumulative CPU reservation. The
   existing research gate remains the protocol-level verifier. Both records
   must reconcile before another invocation is admitted.
6. Premeasurement recovery is a separate state transition within the
   delegation. It requires the exact predecessor protocol digest, authority
   ledger head, canonical research-ledger head, receipt/output hashes, no
   outstanding reservation and no measurement observation. It can consume
   only predelegated repair capacity, and it appends a successor activation;
   it does not edit history or make an unfavorable result retryable.

The service must not run repository-controlled Python as root. The intended
privileged component is narrow: authenticate the local peer, validate the
root-owned delegation, reserve and account resources, snapshot hash-pinned
inputs, and start/stop the fixed worker unit. The worker must have no
capabilities, no network, a read-only source snapshot, and a task-owned output
directory. Review and qualification are required admission stages; they are
not operator authorization and cannot change the policy.

## Implementation status and qualification boundary

The current branch contains an accounting prototype and a one-request service
prototype, not an installed or usable operating-system authority. In
particular, the service refuses to run as root and does not yet drop to a
dedicated worker UID, snapshot protected protocol inputs, install systemd
socket/service units, or supply an installer and rollback. Its socket and
subprocess tests use disposable same-UID fixtures and monkeypatched protected
file checks; they demonstrate request parsing and accounting behavior only.
They do not prove cross-UID isolation, filesystem immutability, network denial,
systemd cgroup enforcement, or resistance to PTY/self-authorization. Do not
install this prototype, use it to authorize work, or activate the Stage D
request. A complete trusted launcher and its kernel-enforced qualification
remain blocking work.

## Resource and recovery rules

The delegated envelope is independent of each experiment's protocol. A
protocol may subdivide the remaining envelope into phases and invocations, but
the authority verifies their sum and reserves supervisor, setup, review,
analysis, reporting, and contingency costs before activation. Unused capacity
can be reassigned to another already-delegated phase only when its reviewed
protocol permits that use. The authority never increases the outer ceiling.

Every reservation consumes its full reserved allowance, including a failed,
interrupted, or incomplete invocation. Results and measured CPU/wall are
recorded separately. An interrupted or ambiguous reservation blocks
scientific continuation until replay proves its terminal state; it is never
silently treated as unused capacity.

The portable accounting module added with this proposal is deliberately not
an installed authority by itself. Running it from a checkout, or storing its
policy beside repository files, provides no security. The root-owned system
installation and separate worker identity are required for enforcement.

## Current machine assessment

On the inspected Jetson workspace, the interactive process runs as UID 1000.
It belongs to the sudo group, but `sudo -n true` fails; no password was
available to this session. The active Codex process is in the GNOME Terminal
user cgroup. The installed engineering timer invokes the same UID through a
systemd user unit and therefore does not isolate it. systemd 255 and unified
cgroup v2 controllers (`cpu`, `memory`, `pids`, among others) are available.
No system-level Genetik authority unit or dedicated authority/worker identity
is currently installed. No privileged change was made during this task.

This establishes that a protected system installation is feasible in principle,
but does not qualify its kernel-enforced behavior. The proposed unit sandbox,
peer credential checks, cross-UID file permissions, cgroup accounting, crash
recovery, and rollback must be exercised after an administrator performs the
one-time installation. Disposable same-UID tests cannot prove those properties.
The current code is not ready for that installation.

## Stage D prospective adoption request

This is a prepared request, not an activated policy or a live-ledger change.
It binds to the preserved failed preflight and the one already charged
reservation:

| Field | Verified value |
| --- | --- |
| Program | `stage-d-jacobian-20261214` |
| Predecessor protocol SHA-256 | `21c43f835aa87ae7a680cfb2944a5f64b0fdda5177cc4335a731f8a63770946b` |
| Canonical ledger head | `b80058a8954947c7d53344c42202b1f7d508b39c7e4961dd337d6c85a6e1ac37` |
| Failed receipt SHA-256 | `035c8d9de959366015e4f00835a4f2d18a64995db82e2feefe247a055b689639` |
| Existing reservation | 1 invocation; 3.076508 charged CPU seconds; 3.148035726044327 charged wall seconds |
| New prospective allocation | 2,700 CPU seconds; 3,600 elapsed seconds |
| Prospective lifetime CPU/wall ceilings | 2,703.076508 CPU seconds; 3,603.1480357260443 elapsed seconds, including the original charged reservation |
| New invocation slots | 10: fresh build, fresh smoke, and eight unchanged measurement arms |
| Lifetime invocation ceiling | 11, including the preserved reservation |
| Correction activations | 1 |

The expired 2,450 CPU-second / 3,100-second wall authorization is not carried
forward. The new lifetime ceilings equal only the new allocation plus the
exact historical charges; the unused portion of the expired envelope is not
recovered. The expected existing science matrix, objective, inputs, seeds, order, and
acceptance criteria remain unchanged. The amendment may include only the
reviewed software/configuration correction. This request must be copied into
the protected policy only after the local authority implementation and exact
successor protocol receive independent review. This task does not activate it,
create a new scientific receipt, or change the canonical ledger.

## One-time deployment and rollback

An eventual deployment package must provide an idempotent installer and a
matching rollback. The operator should be able to inspect the exact installer,
unit files, policy contents, source hashes, group membership, and Stage D
request before one local administrative installation action creates the
dedicated identities and installs root-owned files. It must not disable
AppArmor, change global namespace policy, grant capabilities to general
executables, or change existing engineering services. Rollback must stop the
socket, preserve authority accounting, remove only exact installed files, and
leave research records untouched. No installer or rollback is included in
this candidate, so there is not yet an installation command to run.

Until that installation and cross-identity qualification are complete, use
the existing gate only in its current manually qualified mode. Do not treat
this proposal or the prepared Stage D request as permission to execute Stage D.
