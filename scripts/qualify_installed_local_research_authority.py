#!/usr/bin/env python3
"""Disposable integration qualification through the installed authority path.

Run as root only after installation, with no active production delegations.
The probe builds an isolated bounded protocol, connects as the configured
unprivileged submitter, and calls the same socket handler used by systemd
activation. It performs no scientific search or measurement.
"""

from __future__ import annotations

import hashlib
import argparse
import json
import os
import pwd
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from dataclasses import dataclass


SCRIPTS = Path(__file__).resolve().parent
POLICY_PATH = Path("/etc/genetik-authority/policy.json")
STATE_ROOT = Path("/var/lib/genetik-authority")
SOCKET_PREFIX = "/run/genetik-authority-qualification-"
SOCKET_UNIT = Path("/etc/systemd/system/genetik-research-authority.socket")
SERVICE_UNIT = Path("/etc/systemd/system/genetik-research-authority.service")
SYSTEM_UNIT_DIR = Path("/run/systemd/system")


@dataclass(frozen=True)
class _OwnedUnitFile:
    path: Path
    device: int
    inode: int
    sha256: str | None


def _remove_owned_unit_file(unit: _OwnedUnitFile) -> bool:
    """Remove a qualification unit only while its recorded identity remains."""
    try:
        current = unit.path.lstat()
        if (not stat.S_ISREG(current.st_mode) or current.st_dev != unit.device
                or current.st_ino != unit.inode):
            return False
        if unit.sha256 is not None and sha(unit.path) != unit.sha256:
            return False
        # The installed caller is root, and the system unit directory is
        # required to be root-owned and non-writable by group/other. Under that OS boundary,
        # an unprivileged worker cannot replace the checked pathname here.
        unit.path.unlink()
        return True
    except FileNotFoundError:
        return False


def _require_protected_unit_directory(path: Path) -> None:
    info = path.stat()
    if info.st_uid != 0 or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise RuntimeError("systemd unit directory must be root-owned and not group/other writable")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _process_alive(pid: int) -> bool:
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().split()
        return len(fields) > 2 and fields[2] != "Z"
    except FileNotFoundError:
        return False


def _target_source() -> str:
    return r'''import json,os,subprocess,sys,time
mode=sys.argv[1]
if mode == "cpu":
    while True: pass
if mode == "wall":
    child=subprocess.Popen(["/usr/bin/sleep","30"],start_new_session=True)
    print(json.dumps({"uid":os.getuid(),"gid":os.getgid(),"child_pid":child.pid}),flush=True)
    time.sleep(30)
if mode == "identity":
    denied=False
    try: open(sys.argv[2],"rb").read()
    except OSError: denied=True
    input_read=False
    try: input_read=open(sys.argv[3],"rb").read()==b"disposable declared qualification input\n"
    except OSError: pass
    executable_read=os.access(sys.argv[0],os.R_OK)
    write_denied=False
    try: open("/etc/genetik-authority/qualification-write-probe","w").write("bad")
    except OSError: write_denied=True
    print(json.dumps({"uid":os.getuid(),"gid":os.getgid(),"home_denied":denied,
                      "executable_read":executable_read,"declared_input_read":input_read,
                      "system_write_denied":write_denied}),flush=True)
'''


def _build_protocol(temp: Path, research_execution, worker, gate: Path,
                    secret_path: Path | None = None) -> tuple[Path, str, dict]:
    program_id = "authority-qual-" + uuid.uuid4().hex[:12]
    script = temp / "qualification_target.py"
    script.write_text(_target_source())
    script.chmod(0o555)
    declared_input = temp / "declared-qualification-input.txt"
    declared_input.write_bytes(b"disposable declared qualification input\n")
    declared_input.chmod(0o444)
    temp.chmod(0o711)  # traverse only; protected entries remain individually unreadable
    python = Path(sys.executable).resolve()
    runs = [
        {"run_id": "cpu-enforcement", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["cpu"], "max_cpu_seconds": 1.25, "max_wall_seconds": 12,
         "max_supervisor_cpu_seconds": 3},
        {"run_id": "wall-enforcement", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["wall"], "max_cpu_seconds": 4, "max_wall_seconds": 2,
         "max_supervisor_cpu_seconds": 3},
        {"run_id": "identity-check", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["identity", str(secret_path or Path("/root/.genetik-authority-qualification-" + uuid.uuid4().hex)),
                  str(declared_input)], "max_cpu_seconds": 4, "max_wall_seconds": 8,
         "max_supervisor_cpu_seconds": 3},
    ]
    total_cpu = sum(row["max_cpu_seconds"] + row["max_supervisor_cpu_seconds"] for row in runs)
    total_wall = sum(row["max_wall_seconds"] + 3 for row in runs)
    protocol = {
        "schema": 1, "kind": "bounded_program", "protocol_id": program_id,
        "source_commit": "a" * 40,
        "program_budget": {"program_id": program_id,
                           "ledger_dir": str((Path(os.environ["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"])
                                               / program_id).resolve()),
                           "max_lifetime_invocations": len(runs),
                           "max_lifetime_cpu_seconds": total_cpu + 1,
                           "max_lifetime_wall_seconds": total_wall + 1},
        "command": {"executable": str(python), "sha256": sha(python),
                    "version": sys.version.split()[0], "args": [str(script)],
                    "environment": {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                                    "PYTHONHASHSEED": "0"}, "runtime_files": [
                        {"path": str(script), "sha256": sha(script)},
                        {"path": str(declared_input), "sha256": sha(declared_input)}]},
        "artifacts": [
            {"id": "authority-execution-gate", "path": str(gate), "sha256": sha(gate),
             "role": "execution-gate"},
            {"id": "qualification-target", "path": str(script), "sha256": sha(script),
             "role": "runtime"},
            {"id": "qualification-input", "path": str(declared_input), "sha256": sha(declared_input),
             "role": "runtime"},
        ],
        "limits": {"max_invocations": len(runs), "max_total_cpu_seconds": total_cpu + 1,
                   "max_total_wall_seconds": total_wall + 1, "max_cpu_seconds": 4,
                   "max_wall_seconds": 12, "max_address_space_bytes": 512 * 1024 * 1024,
                   "max_stdin_bytes": 0, "max_output_bytes": 4096,
                   "max_file_bytes": 1024 * 1024},
        "runs": runs,
        "phase_plan": [{"phase_id": phase,
                        "run_ids": [row["run_id"] for row in runs if row["phase_id"] == phase]}
                       for phase in ("preflight", "campaign", "verification", "scoring",
                                     "aggregation", "recovery")],
    }
    source = temp / "qualification-protocol.json"
    source.write_text(json.dumps(protocol, sort_keys=True))
    frozen = temp / "frozen"
    digest = research_execution.freeze_program_protocol(source, frozen)
    return frozen, digest, protocol


def _qualification_units(temp: Path, socket_path: Path, unit_name: str,
                         policy_path: Path, state_root: Path) -> tuple[_OwnedUnitFile, _OwnedUnitFile]:
    source_socket = SOCKET_UNIT.read_text()
    source_service = SERVICE_UNIT.read_text()
    socket_text = source_socket.replace(
        "ListenStream=/run/genetik-research-authority.sock",
        "ListenStream=" + str(socket_path))
    service_text = source_service.replace(
        "genetik-research-authority.socket", unit_name + ".socket")
    old_exec = "ExecStart=/usr/bin/python3 -B /usr/lib/genetik-authority/scripts/local_research_authority_service.py"
    new_exec = ("ExecStart=/usr/bin/python3 -B /usr/lib/genetik-authority/scripts/local_research_authority_service.py "
                "--qualification-policy " + str(policy_path) +
                " --qualification-state-root " + str(state_root))
    if old_exec not in service_text or "ListenStream=" + str(socket_path) not in socket_text:
        raise RuntimeError("installed authority units do not match the reviewed qualification template")
    service_text = service_text.replace(old_exec, new_exec)
    service_text = service_text.replace(
        "ReadWritePaths=/var/lib/genetik-authority",
        "ReadWritePaths=/var/lib/genetik-authority " + str(temp))
    socket_unit_path = SYSTEM_UNIT_DIR / (unit_name + ".socket")
    service_unit_path = SYSTEM_UNIT_DIR / (unit_name + ".service")
    _require_protected_unit_directory(SYSTEM_UNIT_DIR)
    for path in (socket_unit_path, service_unit_path):
        if path.exists() or path.is_symlink():
            raise RuntimeError("disposable systemd qualification unit name already exists")
    created: list[_OwnedUnitFile] = []

    def create_unit(path: Path, contents: str) -> None:
        # Exclusive creation prevents replacing a path that appeared after
        # the collision check. Track the inode before writing so even a
        # partial write failure can be rolled back safely.
        with path.open("x", encoding="utf-8") as handle:
            opened = os.fstat(handle.fileno())
            created.append(_OwnedUnitFile(path, opened.st_dev, opened.st_ino, None))
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
        unit = created[-1]
        created[-1] = _OwnedUnitFile(unit.path, unit.device, unit.inode,
                                    hashlib.sha256(contents.encode()).hexdigest())

    try:
        create_unit(socket_unit_path, socket_text)
        create_unit(service_unit_path, service_text)
        socket_unit_path.chmod(0o644)
        service_unit_path.chmod(0o644)
        subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["/usr/bin/systemctl", "start", unit_name + ".socket"], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        active = subprocess.run(["/usr/bin/systemctl", "is-active", "--quiet", unit_name + ".socket"],
                                check=False, stdin=subprocess.DEVNULL)
        if active.returncode != 0:
            raise RuntimeError("systemd did not activate the disposable qualification socket unit")
    except BaseException:
        # A failed daemon reload or socket start must not leave a partial
        # disposable installation behind. Stop by the unique unit name, then
        # unlink only files this invocation created and whose bytes still
        # match what it wrote.
        subprocess.run(["/usr/bin/systemctl", "stop", unit_name + ".socket",
                        unit_name + ".service"], check=False,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for unit in reversed(created):
            _remove_owned_unit_file(unit)
        subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=False,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        raise
    return created[0], created[1]


def _request_via_submitter(request: dict, socket_path: Path,
                           submitter_uid: int, submit_group_gid: int) -> tuple[dict, int]:
    request_bytes = json.dumps(request, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    read_fd, write_fd = os.pipe()
    child = os.fork()
    if child == 0:
        try:
            os.close(read_fd)
            account = pwd.getpwuid(submitter_uid)
            os.setgroups([submit_group_gid])
            os.setgid(account.pw_gid)
            os.setuid(submitter_uid)
            result = subprocess.run(["/usr/bin/python3", "-B",
                                     "/usr/lib/genetik-authority/scripts/submit_local_research_invocation.py",
                                     "-", "--socket", str(socket_path)],
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, input=request_bytes,
                                    timeout=30, check=False)
            envelope = {"returncode": result.returncode,
                        "stdout": result.stdout.decode("utf-8", errors="replace"),
                        "stderr": result.stderr.decode("utf-8", errors="replace")}
            os.write(write_fd, json.dumps(envelope, sort_keys=True).encode())
            os.close(write_fd)
            # A nonzero client status is part of the structured response and
            # is evaluated by the qualification parent, not a transport error.
            os._exit(0)
        except BaseException as error:
            os.write(2, f"submitter fixture failed: {error}\n".encode())
            os._exit(1)
    os.close(write_fd)
    response_text = bytearray()
    while True:
        chunk = os.read(read_fd, 65536)
        if not chunk:
            break
        response_text.extend(chunk)
    os.close(read_fd)
    _, status = os.waitpid(child, 0)
    return _decode_submitter_envelope(bytes(response_text), status, submitter_uid)


def _decode_submitter_envelope(response_text: bytes, child_status: int,
                               submitter_uid: int) -> tuple[dict, int]:
    if not os.WIFEXITED(child_status) or os.WEXITSTATUS(child_status) != 0:
        raise RuntimeError(f"socket-activated submitter transport failed with wait status {child_status}")
    try:
        envelope = json.loads(response_text)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("submitter transport returned malformed process output") from error
    if set(envelope) != {"returncode", "stdout", "stderr"}:
        raise RuntimeError("submission client did not return a valid process envelope")
    if not isinstance(envelope["returncode"], int) or not isinstance(envelope["stdout"], str):
        raise RuntimeError("submission client returned malformed exit status or output")
    try:
        response = json.loads(envelope["stdout"])
    except json.JSONDecodeError as error:
        raise RuntimeError("submission client returned no structured authority response") from error
    if not isinstance(response, dict) or response.get("schema") != 1:
        raise RuntimeError("submission client returned a malformed authority response")
    if response.get("peer", {}).get("uid") != submitter_uid:
        raise RuntimeError("systemd socket activation did not preserve the expected SO_PEERCRED identity")
    if response.get("status") == "refused":
        raise RuntimeError(f"authority refused qualification request: {response.get('reason', 'unknown reason')}")
    return response, envelope["returncode"]


def _require_expected_outcome(invocation_id: str, response: dict, client_exit: int,
                              submitter_uid: int) -> None:
    expected = {"cpu-enforcement": ({"failed"}, 1),
                # The outer authority can report its own elapsed limit when
                # its watchdog fires. Ordinarily the inner research runner
                # returns timed_out first, which the outer layer reports as
                # failed. The receipt is checked separately below and must
                # retain the research runner's timed_out status.
                "wall-enforcement": ({"failed", "elapsed_limit"}, 1),
                "identity-check": ({"completed"}, 0)}
    if invocation_id not in expected:
        raise RuntimeError("qualification received an unknown execution outcome")
    if not isinstance(response, dict) or response.get("schema") != 1:
        raise RuntimeError("submission client returned a malformed structured response")
    if response.get("status") == "refused" or "outcome" not in response:
        raise RuntimeError("authority refused the request or returned no execution outcome")
    if response.get("peer", {}).get("uid") != submitter_uid:
        raise RuntimeError("authority response has an unexpected socket peer identity")
    expected_outcomes, expected_exit = expected[invocation_id]
    if response["outcome"] not in expected_outcomes or client_exit != expected_exit:
        raise RuntimeError(f"unexpected qualification result for {invocation_id}: "
                           f"exit={client_exit}, outcome={response.get('outcome')!r}")


def _require_ordered_workload_ledger(events: list[dict], expected_run_ids: tuple[str, ...]) -> None:
    """Require genesis followed by one reservation/completion pair per workload."""
    execution_events = [event for event in events
                        if event.get("event") in {"created", "reserved", "completed"}]
    expected: list[tuple[str, str | None]] = [("created", None)]
    for run_id in expected_run_ids:
        expected.extend((("reserved", run_id), ("completed", run_id)))
    observed = [(event.get("event"), event.get("run_id")) for event in execution_events]
    if observed != expected:
        raise RuntimeError(f"protected process ledger execution order differs: {observed!r}")
    if execution_events[0].get("run_id") is not None:
        raise RuntimeError("protected process ledger creation event unexpectedly names a run")


def _require_complete_workload_replay(verification: dict, events: list[dict],
                                      expected_statuses: dict[str, str]) -> None:
    """Reject empty, incomplete, duplicate, reordered, or altered workload evidence."""
    expected_run_ids = tuple(expected_statuses)
    _require_ordered_workload_ledger(events, expected_run_ids)
    receipts = verification.get("receipts", [])
    if (verification.get("status") != "valid"
            or verification.get("invocations_reserved") != len(expected_run_ids)
            or [item.get("run_id") for item in receipts] != list(expected_run_ids)
            or {item.get("run_id"): item.get("status") for item in receipts} != expected_statuses):
        raise RuntimeError("protected research program replay lacks the expected invocation receipts")


def _prepare_unprivileged(output_dir: Path | None) -> int:
    if output_dir is None:
        temp_context = tempfile.TemporaryDirectory(prefix="genetik-authority-qualify-prep-")
        temp = Path(temp_context.name)
    else:
        temp = output_dir.absolute()
        if temp.exists():
            raise RuntimeError("preparation output directory already exists; refusing to overwrite it")
        temp.mkdir(mode=0o700, parents=True)
        temp_context = None
    temp.chmod(0o700)
    ledger_root = temp / "process-ledgers"
    os.environ["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(ledger_root)
    sys.path.insert(0, str(SCRIPTS))
    try:
        import research_execution
        import pwd
        worker = pwd.getpwuid(os.getuid())
        frozen, protocol_sha, protocol = _build_protocol(
            temp, research_execution, worker, SCRIPTS / "research_execution.py")
        ledger_dir = Path(protocol["program_budget"]["ledger_dir"])
        ledger_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        verification = research_execution.verify_program(frozen)
        if verification.get("status") != "valid":
            raise RuntimeError("prepared fixture does not pass frozen-program verification")
        expected = {"cpu-enforcement", "wall-enforcement", "identity-check"}
        observed = {row["run_id"] for row in protocol["runs"]}
        if observed != expected or any(row.get("phase_id") != "preflight" for row in protocol["runs"]):
            raise RuntimeError("prepared fixture dispatch differs from the disposable qualification plan")
        marker = frozen / "PROGRAM.sha256"
        output = {"status": "prepared", "qualification": "unprivileged-fixture-preparation",
                  "protocol_sha256": protocol_sha, "run_ids": sorted(observed),
                  "ledger_directory_created_once": ledger_dir.is_dir(),
                  "ledger_files": sorted(path.name for path in ledger_dir.iterdir()),
                  "verification": verification, "marker_sha256": sha(marker),
                  "scientific_invocations": 0, "privileged_operations": 0}
        print(json.dumps(output, sort_keys=True))
        return 0
    finally:
        if temp_context is not None:
            temp_context.cleanup()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true",
                        help="construct and verify the disposable fixture without privileged execution")
    parser.add_argument("--output-dir", type=Path,
                        help="new directory for retained unprivileged preparation evidence")
    args = parser.parse_args(argv)
    if args.prepare_only:
        return _prepare_unprivileged(args.output_dir)
    if args.output_dir is not None:
        parser.error("--output-dir is supported only with --prepare-only")
    if os.geteuid() != 0:
        print("run as root after installation; this command creates disposable protected state and units",
              file=sys.stderr)
        return 2
    if not Path("/sys/fs/cgroup/cgroup.controllers").is_file() or "cpu" not in Path(
            "/sys/fs/cgroup/cgroup.controllers").read_text().split():
        raise RuntimeError("unified cgroup CPU accounting is unavailable")
    import grp
    import local_research_authority as authority

    live_policy = authority.load_protected_policy(POLICY_PATH)
    if live_policy["delegations"]:
        raise RuntimeError("disposable qualification requires an empty production delegation list")
    worker = pwd.getpwnam("genetik-worker")
    submitter_uid = int(os.environ.get("SUDO_UID", "0"))
    if submitter_uid <= 0:
        raise RuntimeError("invoke with sudo from the configured non-root submitter account")
    submitter = pwd.getpwuid(submitter_uid)
    if submitter_uid not in live_policy["submitter_uids"]:
        raise RuntimeError("sudo caller is not an installed authority submitter")
    if grp.getgrnam("genetik-worker").gr_gid != worker.pw_gid:
        raise RuntimeError("worker primary group does not match the installed worker account")

    temp = Path(tempfile.mkdtemp(prefix="genetik-authority-qualification-", dir="/run"))
    temp.chmod(0o700)
    secret = Path("/root/.genetik-authority-qualification-" + uuid.uuid4().hex)
    secret_fd = os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        os.write(secret_fd, b"disposable qualification sentinel\n")
        os.fsync(secret_fd)
        secret_stat = os.fstat(secret_fd)
        secret_digest = hashlib.sha256(secret.read_bytes()).hexdigest()
    finally:
        os.close(secret_fd)
    qualification_passed = False
    try:
        ledger_root = temp / "process-ledgers"
        os.environ["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(ledger_root)
        sys.path.insert(0, str(SCRIPTS))
        import research_execution
        gate = SCRIPTS / "research_execution.py"
        frozen, protocol_sha, protocol = _build_protocol(temp, research_execution, worker, gate, secret)
        state_root = temp / "authority-state"
        state_root.mkdir(mode=0o700)
        budget = protocol["program_budget"]
        ledger_dir = Path(budget["ledger_dir"])
        ledger_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        slots = [{"invocation_id": "qualification-interrupted", "role": "qualification",
                  "cpu_seconds": 1.0, "elapsed_seconds": 2.0}]
        slots.extend({"invocation_id": run["run_id"], "role": "qualification",
                      "cpu_seconds": run["max_cpu_seconds"] + run["max_supervisor_cpu_seconds"],
                      "elapsed_seconds": run["max_wall_seconds"] + 3.0}
                     for run in protocol["runs"])
        reserved_cpu = sum(slot["cpu_seconds"] for slot in slots) + 1.0
        reserved_elapsed = sum(slot["elapsed_seconds"] for slot in slots) + 3.0
        deadline_boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        delegation = {
            "delegation_id": "disposable-" + uuid.uuid4().hex,
            "program_id": budget["program_id"], "protocol_sha256": protocol_sha,
            "objective_sha256": hashlib.sha256(b"non-scientific-authority-qualification").hexdigest(),
            "max_cpu_seconds": reserved_cpu, "max_elapsed_seconds": reserved_elapsed,
            "max_invocations": 4, "max_repair_attempts": 0,
            "max_measurement_attempts": 0, "max_parallel": 1,
            "deadline_boot_id": deadline_boot_id,
            "deadline_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 180_000_000_000,
            "access_allowlist": ["disposable-synthetic-fixture"],
            "scope_allowlist": ["authority-install-qualification"],
            "repair_path_allowlist": [], "source_path_allowlist": [],
            "run_plan": slots, "protocol_dir": str(frozen),
            "gate_path": str(gate), "gate_sha256": sha(gate),
        }
        policy = {"schema": 1, "authority_id": "disposable-authority-qualification",
                  "policy_revision": 1, "submitter_uids": [submitter_uid],
                  "delegations": [delegation]}
        policy_path = temp / "policy.json"
        policy_path.write_text(json.dumps(policy, sort_keys=True))
        policy_path.chmod(0o400)
        socket_path = Path(SOCKET_PREFIX + uuid.uuid4().hex + ".sock")
        unit_name = "genetik-research-authority-qual-" + uuid.uuid4().hex[:12]
        qualification_unit_files = _qualification_units(
            temp, socket_path, unit_name, policy_path, state_root)
        submit_group_gid = grp.getgrnam("genetik-submit").gr_gid
        if submit_group_gid not in os.getgrouplist(submitter.pw_name, submitter.pw_gid):
            raise RuntimeError("configured submitter is not a member of the installed socket group")

        # A durable reservation with no matching unit simulates an authority
        # restart between reservation and launch. The production handler must
        # close it as interrupted before reserving the next distinct slot.
        authority_ledger_dir = state_root / "accounting" / budget["program_id"]
        authority_ledger_dir.mkdir(mode=0o700, parents=True)
        authority.reserve_invocation(authority_ledger_dir / "events.jsonl",
                                    authority_ledger_dir / "events.lock", delegation,
                                    invocation_id="qualification-interrupted",
                                    boot_id=deadline_boot_id,
                                    boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME))

        reports = []
        for invocation_id in ("cpu-enforcement", "wall-enforcement", "identity-check"):
            request = {"schema": 1, "request_id": "qual-" + invocation_id,
                       "delegation_id": delegation["delegation_id"],
                       "program_id": delegation["program_id"],
                       "protocol_sha256": protocol_sha,
                       "objective_sha256": delegation["objective_sha256"],
                       "scope": "authority-install-qualification",
                       "access": "disposable-synthetic-fixture",
                       "invocation_id": invocation_id}
            response, client_exit = _request_via_submitter(
                request, socket_path, submitter_uid, submit_group_gid)
            _require_expected_outcome(invocation_id, response, client_exit, submitter_uid)
            reports.append(response)

        delegation_sha = authority.sha256_bytes(authority.canonical_json(delegation))
        protected_program = (state_root / "snapshots" / protocol_sha /
                             delegation_sha / "program")
        protected_ledger = state_root / "canonical-ledgers" / budget["program_id"]
        if not protected_program.is_dir() or not protected_ledger.is_dir():
            raise RuntimeError("actual execution snapshot or protected canonical ledger is unavailable")
        def stdout(run_id: str) -> bytes:
            return (protected_program / "runs" / run_id / "stdout.bin").read_bytes()
        cpu_rows = json.loads((protected_program / "runs" / "cpu-enforcement" /
                               "receipt.json").read_bytes())
        wall_rows = json.loads(stdout("wall-enforcement").decode().splitlines()[-1])
        identity = json.loads(stdout("identity-check").decode().splitlines()[-1])
        if (cpu_rows.get("status") != "cpu_limit" or reports[0].get("outcome") != "failed"):
            raise RuntimeError("production request path did not enforce the CPU ceiling")
        if json.loads((protected_program / "runs" / "wall-enforcement" /
                       "receipt.json").read_bytes()).get("status") != "timed_out":
            raise RuntimeError("research gate did not preserve the expected timed_out receipt")
        child_pid = wall_rows.get("child_pid")
        if not isinstance(child_pid, int) or _process_alive(child_pid):
            raise RuntimeError("wall termination left a live detached descendant")
        if (identity.get("uid") != worker.pw_uid or identity.get("gid") != worker.pw_gid
                or not identity.get("home_denied") or not identity.get("system_write_denied")
                or not identity.get("executable_read") or not identity.get("declared_input_read")):
            raise RuntimeError("worker identity or filesystem restrictions did not match the installed policy")
        if any(report.get("peer", {}).get("uid") != submitter_uid for report in reports):
            raise RuntimeError("socket-activated service reported an unexpected kernel peer UID")
        for report in reports:
            worker_cpu = report.get("worker_cgroup_cpu_seconds")
            service_cpu = report.get("authority_service_cpu_seconds")
            total_cpu = report.get("cpu_seconds")
            if (not all(isinstance(value, (int, float)) and value >= 0
                        for value in (worker_cpu, service_cpu, total_cpu))
                    or total_cpu + 1e-6 < worker_cpu + service_cpu):
                raise RuntimeError("post-termination cgroup CPU accounting is missing or inconsistent")

        replayed = authority.replay_ledger(authority_ledger_dir / "events.jsonl",
                                           authority.validate_policy(policy)["delegations"][0])
        if (replayed.invocations != 4 or replayed.pending is not None
                or not {"qualification-interrupted", "cpu-enforcement", "wall-enforcement",
                        "identity-check"}.issubset(replayed.invocation_ids)):
            raise RuntimeError("persistent authority accounting or interruption recovery did not reconcile")
        verification = research_execution.verify_program(
            frozen, ledger_snapshot=protected_ledger, path_remap=(frozen, protected_program))
        if verification.get("status") != "valid":
            raise RuntimeError("bounded research receipts did not verify after authority execution")
        expected_run_order = ("cpu-enforcement", "wall-enforcement", "identity-check")
        expected_run_ids = set(expected_run_order)
        actual_receipts = {path.parent.name for path in protected_program.glob("runs/*/receipt.json")}
        actual_ledger = research_execution._read_process_ledger_events(protected_ledger)
        if actual_receipts != expected_run_ids:
            raise RuntimeError("protected execution evidence does not contain every actual invocation and receipt")
        _require_complete_workload_replay(
            verification, actual_ledger,
            {"cpu-enforcement": "cpu_limit", "wall-enforcement": "timed_out",
             "identity-check": "completed"})
        qualification_passed = True
        print(json.dumps({"status": "passed", "qualification": "production-request-path",
                          "socket_activation": "systemd-activated-disposable-socket-unit",
                          "worker_uid": worker.pw_uid, "worker_gid": worker.pw_gid,
                          "cpu_enforcement": reports[0]["outcome"],
                          "wall_enforcement": reports[1]["outcome"],
                          "descendant_cleaned": True, "filesystem_restrictions": "passed",
                          "authority_invocations_charged": replayed.invocations,
                          "research_program_verification": verification,
                          "protocol_sha256": protocol_sha, "scientific_invocations": 0},
                         sort_keys=True))
        return 0
    finally:
        if "unit_name" in locals():
            subprocess.run(["/usr/bin/systemctl", "stop", unit_name + ".socket",
                            unit_name + ".service"], check=False,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for unit_file in reversed(locals().get("qualification_unit_files", ())):
            _remove_owned_unit_file(unit_file)
        if "unit_name" in locals():
            subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=False,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            current_secret = secret.lstat()
            if (current_secret.st_dev == secret_stat.st_dev and current_secret.st_ino == secret_stat.st_ino
                    and stat.S_ISREG(current_secret.st_mode) and sha(secret) == secret_digest):
                secret.unlink()
        except FileNotFoundError:
            pass
        # Preserve evidence on failure for administrator diagnosis; remove only
        # a fully successful disposable tree.
        if qualification_passed:
            import shutil
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"installed authority qualification failed: {type(error).__name__}: {error}",
              file=sys.stderr)
        raise SystemExit(1)
