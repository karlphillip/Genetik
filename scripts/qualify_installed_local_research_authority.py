#!/usr/bin/env python3
"""Disposable integration qualification through the installed authority path.

Run as root only after installation, with no active production delegations.
The probe builds an isolated bounded protocol, connects as the configured
unprivileged submitter, and calls the same socket handler used by systemd
activation. It performs no scientific search or measurement.
"""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import socket
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parent
POLICY_PATH = Path("/etc/genetik-authority/policy.json")
STATE_ROOT = Path("/var/lib/genetik-authority")
SOCKET_PREFIX = "/run/genetik-authority-qualification-"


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
    try: open("/root/genetik-authority-qualification-secret","rb").read()
    except OSError: denied=True
    write_denied=False
    try: open("/etc/genetik-authority/qualification-write-probe","w").write("bad")
    except OSError: write_denied=True
    print(json.dumps({"uid":os.getuid(),"gid":os.getgid(),"home_denied":denied,
                      "system_write_denied":write_denied}),flush=True)
'''


def _build_protocol(temp: Path, research_execution, worker, gate: Path) -> tuple[Path, str, dict]:
    program_id = "authority-qual-" + uuid.uuid4().hex[:12]
    script = temp / "qualification_target.py"
    script.write_text(_target_source())
    script.chmod(0o555)
    python = Path(sys.executable).resolve()
    runs = [
        {"run_id": "cpu-enforcement", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["cpu"], "max_cpu_seconds": 1.25, "max_wall_seconds": 12,
         "max_supervisor_cpu_seconds": 3},
        {"run_id": "wall-enforcement", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["wall"], "max_cpu_seconds": 4, "max_wall_seconds": 2,
         "max_supervisor_cpu_seconds": 3},
        {"run_id": "identity-check", "phase_id": "preflight", "stdin_artifact": None,
         "args": ["identity"], "max_cpu_seconds": 4, "max_wall_seconds": 8,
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
                        {"path": str(script), "sha256": sha(script)}]},
        "artifacts": [
            {"id": "authority-execution-gate", "path": str(gate), "sha256": sha(gate),
             "role": "execution-gate"},
            {"id": "qualification-target", "path": str(script), "sha256": sha(script),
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


def _request_via_submitter(handler, policy_path: Path, state_root: Path,
                           request: dict, submitter_uid: int) -> dict:
    nonce = uuid.uuid4().hex[:12]
    socket_path = Path(SOCKET_PREFIX + nonce + ".sock")
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(socket_path))
    socket_path.chmod(0o666)
    listener.listen(1)
    child = os.fork()
    if child == 0:
        try:
            account = pwd.getpwuid(submitter_uid)
            os.setgroups([])
            os.setgid(account.pw_gid)
            os.setuid(submitter_uid)
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.connect(str(socket_path))
            client.sendall(json.dumps(request, sort_keys=True, separators=(",", ":")).encode() + b"\n")
            data = bytearray()
            while b"\n" not in data:
                chunk = client.recv(65536)
                if not chunk:
                    break
                data.extend(chunk)
            os.write(1, bytes(data))
            os._exit(0)
        except BaseException as error:
            os.write(2, f"submitter fixture failed: {error}\n".encode())
            os._exit(1)
    try:
        connection, _ = listener.accept()
        with connection:
            response = handler.serve_connection(connection, policy_path=policy_path,
                                                state_root=state_root)
            connection.sendall(json.dumps(response, sort_keys=True, separators=(",", ":")).encode() + b"\n")
        _, status = os.waitpid(child, 0)
        if status != 0:
            raise RuntimeError(f"unprivileged request client exited with wait status {status}")
        return response
    finally:
        listener.close()
        socket_path.unlink(missing_ok=True)


def main() -> int:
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

    temp = Path(tempfile.mkdtemp(prefix="genetik-authority-qualify-", dir="/run"))
    temp.chmod(0o700)
    secret = Path("/root/genetik-authority-qualification-secret")
    secret.write_text("disposable qualification sentinel\n")
    secret.chmod(0o600)
    try:
        ledger_root = temp / "process-ledgers"
        os.environ["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(ledger_root)
        sys.path.insert(0, str(SCRIPTS))
        import research_execution
        import local_research_authority_service as service

        gate = SCRIPTS / "research_execution.py"
        frozen, protocol_sha, protocol = _build_protocol(temp, research_execution, worker, gate)
        state_root = temp / "authority-state"
        state_root.mkdir(mode=0o700)
        budget = protocol["program_budget"]
        ledger_dir = Path(budget["ledger_dir"])
        ledger_dir.mkdir(mode=0o700, parents=True)
        slots = [
            {"invocation_id": "qualification-interrupted", "role": "qualification",
             "cpu_seconds": 1.0, "elapsed_seconds": 2.0},
            {"invocation_id": "cpu-enforcement", "role": "qualification",
             "cpu_seconds": 1.25, "elapsed_seconds": 12.0},
            {"invocation_id": "wall-enforcement", "role": "qualification",
             "cpu_seconds": 4.0, "elapsed_seconds": 2.0},
            {"invocation_id": "identity-check", "role": "qualification",
             "cpu_seconds": 4.0, "elapsed_seconds": 8.0},
        ]
        deadline_boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        delegation = {
            "delegation_id": "disposable-" + uuid.uuid4().hex,
            "program_id": budget["program_id"], "protocol_sha256": protocol_sha,
            "objective_sha256": hashlib.sha256(b"non-scientific-authority-qualification").hexdigest(),
            "max_cpu_seconds": 12.0, "max_elapsed_seconds": 30.0,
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
            response = _request_via_submitter(service, policy_path, state_root, request, submitter_uid)
            reports.append(response)

        protected_program = next((state_root / "snapshots" / protocol_sha).glob("*/program"))
        def stdout(run_id: str) -> bytes:
            return (protected_program / "runs" / run_id / "stdout.bin").read_bytes()
        cpu_rows = json.loads((protected_program / "runs" / "cpu-enforcement" /
                               "receipt.json").read_bytes())
        wall_rows = json.loads(stdout("wall-enforcement").decode().splitlines()[-1])
        identity = json.loads(stdout("identity-check").decode().splitlines()[-1])
        if (cpu_rows.get("status") != "cpu_limit" or reports[0].get("outcome") != "failed"):
            raise RuntimeError("production request path did not enforce the CPU ceiling")
        if reports[1].get("outcome") != "elapsed_limit":
            raise RuntimeError("production request path did not enforce the wall ceiling")
        child_pid = wall_rows.get("child_pid")
        if not isinstance(child_pid, int) or _process_alive(child_pid):
            raise RuntimeError("wall termination left a live detached descendant")
        if (identity.get("uid") != worker.pw_uid or identity.get("gid") != worker.pw_gid
                or not identity.get("home_denied") or not identity.get("system_write_denied")):
            raise RuntimeError("worker identity or filesystem restrictions did not match the installed policy")

        replayed = authority.replay_ledger(authority_ledger_dir / "events.jsonl",
                                           authority.validate_policy(policy)["delegations"][0])
        if (replayed.invocations != 4 or replayed.pending is not None
                or not {"qualification-interrupted", "cpu-enforcement", "wall-enforcement",
                        "identity-check"}.issubset(replayed.invocation_ids)):
            raise RuntimeError("persistent authority accounting or interruption recovery did not reconcile")
        verification = research_execution.verify_program(frozen)
        if verification.get("status") != "valid":
            raise RuntimeError("bounded research receipts did not verify after authority execution")
        print(json.dumps({"status": "passed", "qualification": "production-request-path",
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
        secret.unlink(missing_ok=True)
        # Preserve evidence on failure for administrator diagnosis; remove only
        # a fully successful disposable tree.
        if "reports" in locals() and len(reports) == 3 and all(
                item.get("outcome") in {"failed", "elapsed_limit", "completed"} for item in reports):
            import shutil
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"installed authority qualification failed: {type(error).__name__}: {error}",
              file=sys.stderr)
        raise SystemExit(1)
