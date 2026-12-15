#!/usr/bin/env python3
"""One-request systemd socket-activated local research authority service."""

from __future__ import annotations

import json
import os
import selectors
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import local_research_authority as authority


POLICY_PATH = Path("/etc/genetik-authority/policy.json")
STATE_ROOT = Path("/var/lib/genetik-authority")
MAX_REQUEST_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
SYSTEMD_RUNNER = "/usr/bin/python3"


def _read_frame(connection: socket.socket) -> bytes:
    data = bytearray()
    while len(data) <= MAX_REQUEST_BYTES:
        chunk = connection.recv(min(4096, MAX_REQUEST_BYTES + 1 - len(data)))
        if not chunk:
            break
        data.extend(chunk)
        if b"\n" in chunk:
            frame, extra = bytes(data).split(b"\n", 1)
            if extra.strip():
                raise authority.AuthorityError("request must contain exactly one JSON line")
            return frame
    if len(data) > MAX_REQUEST_BYTES:
        raise authority.AuthorityError("request frame exceeds the configured byte limit")
    return bytes(data).strip()


def _protocol_digest(program_dir: Path) -> str:
    package_path = program_dir / "program.json"
    authority.require_protected_file(package_path)
    try:
        package = json.loads(package_path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise authority.AuthorityError(f"cannot read protected frozen program: {exc}") from exc
    digest = authority.sha256_bytes(authority.canonical_json(package))
    return digest


def _read_cgroup_cpu_usec() -> int:
    """Read this systemd invocation's unified cgroup aggregate CPU counter."""
    try:
        entries = Path("/proc/self/cgroup").read_text().splitlines()
        relative = next(line.split("::", 1)[1] for line in entries if line.startswith("0::"))
        cpu_stat = Path("/sys/fs/cgroup") / relative.lstrip("/") / "cpu.stat"
        values = dict(line.split() for line in cpu_stat.read_text().splitlines())
        return int(values["usage_usec"])
    except (OSError, StopIteration, KeyError, ValueError) as exc:
        raise authority.AuthorityError(f"cannot read systemd cgroup CPU accounting: {exc}") from exc


def _protocol_contains_run(program_dir: Path, run_id: str) -> bool:
    package = json.loads((program_dir / "program.json").read_text())
    phase_plan = package.get("phase_plan")
    if not isinstance(phase_plan, list):
        return False
    ordered = []
    for phase in phase_plan:
        if not isinstance(phase, dict) or not isinstance(phase.get("run_ids"), list):
            return False
        ordered.extend(phase["run_ids"])
    return run_id in ordered


def _terminate_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _execute_gate(command: list[str], *, cpu_cap: float, elapsed_cap: float,
                  cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec,
                  state_root: Path = STATE_ROOT,
                  output_cap: int = MAX_RESPONSE_BYTES) -> dict[str, Any]:
    started_wall = time.monotonic()
    started_cpu = cpu_reader()
    output = bytearray()
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                                    "PYTHONHASHSEED": "0",
                                    "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": str(state_root / "process-ledgers"),
                                    "GENETIK_AUTHORITY_WORKER_USER": "genetik-worker"},
                               close_fds=True, start_new_session=True)
    selector = selectors.DefaultSelector()
    assert process.stdout is not None
    os.set_blocking(process.stdout.fileno(), False)
    selector.register(process.stdout, selectors.EVENT_READ)
    reason: str | None = None
    try:
        while process.poll() is None or selector.get_map():
            elapsed = time.monotonic() - started_wall
            cpu = (cpu_reader() - started_cpu) / 1_000_000
            if elapsed >= elapsed_cap:
                reason = "elapsed_limit"
                _terminate_group(process)
            elif cpu >= cpu_cap:
                reason = "cpu_limit"
                _terminate_group(process)
            for key, _ in selector.select(0.01):
                try:
                    chunk = os.read(key.fd, min(65536, output_cap + 1 - len(output)))
                except BlockingIOError:
                    continue
                if not chunk:
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                else:
                    output.extend(chunk)
                    if len(output) > output_cap:
                        reason = "output_limit"
                        _terminate_group(process)
            if reason is not None and process.poll() is not None:
                # Continue draining until EOF after group termination.
                pass
        returncode = process.wait()
    finally:
        selector.close()
        if process.poll() is None:
            _terminate_group(process)
            process.wait()
    elapsed = time.monotonic() - started_wall
    cpu = max(0.0, (cpu_reader() - started_cpu) / 1_000_000)
    return {"returncode": returncode, "reason": reason,
            "elapsed_seconds": elapsed, "cpu_seconds": cpu,
            "output": bytes(output)}


def execute_request(request: dict[str, Any], policy: dict[str, Any], *,
                    state_root: Path = STATE_ROOT,
                    cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec) -> dict[str, Any]:
    if os.geteuid() == 0:
        raise authority.AuthorityError(
            "root authority execution is disabled until the separate worker-UID launch is qualified")
    delegation, slot = authority.validate_invocation_request(request, policy)
    program_dir = Path(delegation["protocol_dir"])
    if _protocol_digest(program_dir) != delegation["protocol_sha256"]:
        raise authority.AuthorityError("frozen program digest differs from protected delegation")
    gate_path = Path(delegation["gate_path"])
    authority.require_protected_file(gate_path)
    if authority.sha256_bytes(gate_path.read_bytes()) != delegation["gate_sha256"]:
        raise authority.AuthorityError("installed research gate digest differs from policy")
    invocation_id = request["invocation_id"]
    if not _protocol_contains_run(program_dir, invocation_id):
        raise authority.AuthorityError("requested invocation is not in the frozen protocol plan")

    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    boottime_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    ledger_dir = state_root / "accounting" / delegation["program_id"]
    ledger = ledger_dir / "events.jsonl"
    lock = ledger_dir / "events.lock"
    authority.reserve_invocation(ledger, lock, delegation,
                                 invocation_id=invocation_id,
                                 boot_id=boot_id, boottime_ns=boottime_ns)
    command = [SYSTEMD_RUNNER, "-B", str(gate_path), "run-program",
               "--protocol-dir", str(program_dir), "--run-id", invocation_id]
    result = _execute_gate(command, cpu_cap=float(slot["cpu_seconds"]),
                           elapsed_cap=float(slot["elapsed_seconds"]),
                           cpu_reader=cpu_reader, state_root=state_root)
    if result["reason"] is not None:
        outcome = result["reason"]
    else:
        outcome = "completed" if result["returncode"] == 0 else "failed"
    authority.finish_invocation(
        ledger, lock, delegation, invocation_id=invocation_id, outcome=outcome,
        measured_cpu_seconds=result["cpu_seconds"],
        measured_elapsed_seconds=result["elapsed_seconds"])
    return {"schema": 1, "request_id": request["request_id"],
            "program_id": delegation["program_id"], "invocation_id": invocation_id,
            "outcome": outcome, "returncode": result["returncode"],
            "cpu_seconds": result["cpu_seconds"],
            "elapsed_seconds": result["elapsed_seconds"],
            "output_sha256": authority.sha256_bytes(result["output"]),
            "output": result["output"].decode("utf-8", errors="replace")}


def serve_connection(connection: socket.socket, *, policy_path: Path = POLICY_PATH,
                     state_root: Path = STATE_ROOT,
                     cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec) -> dict[str, Any]:
    policy = authority.load_protected_policy(policy_path)
    peer = authority.require_peer_uid(connection, policy)
    request_bytes = _read_frame(connection)
    try:
        request = json.loads(request_bytes)
    except json.JSONDecodeError as exc:
        raise authority.AuthorityError(f"invalid request JSON: {exc}") from exc
    response = execute_request(request, policy, state_root=state_root,
                               cpu_reader=cpu_reader)
    response["peer"] = {"pid": peer[0], "uid": peer[1], "gid": peer[2]}
    return response


def main() -> int:
    try:
        connection = socket.socket(fileno=os.dup(0))
        with connection:
            try:
                response = serve_connection(connection)
            except Exception as exc:
                response = {"schema": 1, "status": "refused",
                            "reason": f"{type(exc).__name__}: {exc}"}
            connection.sendall(authority.canonical_json(response) + b"\n")
        return 0
    except Exception as exc:
        print(f"local research authority failed closed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
