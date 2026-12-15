#!/usr/bin/env python3
"""Local delegated resource accounting primitives.

This module is intended to be installed root-owned and called by the
systemd-activated authority described in docs/LOCAL_RESEARCH_AUTHORITY.md.
It is not a security boundary when run from a user-owned checkout.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import socket
import stat
import struct
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ZERO_HASH = "0" * 64
POLICY_FIELDS = {
    "schema", "authority_id", "policy_revision", "submitter_uids", "delegations"
}
DELEGATION_FIELDS = {
    "delegation_id", "program_id", "protocol_sha256", "objective_sha256",
    "max_cpu_seconds", "max_elapsed_seconds", "max_invocations",
    "max_repair_attempts", "max_measurement_attempts", "max_parallel",
    "deadline_boot_id", "deadline_boottime_ns", "access_allowlist",
    "scope_allowlist", "repair_path_allowlist", "source_path_allowlist",
    "run_plan", "protocol_dir",
    "gate_path", "gate_sha256",
}
HEX = set("0123456789abcdef")


class AuthorityError(RuntimeError):
    pass


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _digest(value: Any, label: str) -> None:
    if (not isinstance(value, str) or len(value) != 64
            or any(char not in HEX for char in value)):
        raise AuthorityError(f"{label} must be a lowercase SHA-256 digest")


def validate_policy(policy: Any, *, now_boot_id: str | None = None,
                    now_boottime_ns: int | None = None) -> dict[str, Any]:
    """Validate the immutable envelope and reject unknown/ambiguous fields."""
    if not isinstance(policy, dict) or set(policy) != POLICY_FIELDS:
        raise AuthorityError("policy has unknown or missing top-level fields")
    if policy.get("schema") != 1:
        raise AuthorityError("unsupported local authority policy schema")
    if not isinstance(policy.get("authority_id"), str) or not policy["authority_id"]:
        raise AuthorityError("policy authority_id is required")
    if (not isinstance(policy.get("policy_revision"), int)
            or policy["policy_revision"] < 1):
        raise AuthorityError("policy_revision must be a positive integer")
    submitters = policy.get("submitter_uids")
    if (not isinstance(submitters, list) or not submitters
            or any(isinstance(uid, bool) or not isinstance(uid, int) or uid < 1 for uid in submitters)
            or len(submitters) != len(set(submitters))):
        raise AuthorityError("submitter_uids must be a nonempty duplicate-free UID allowlist")
    delegations = policy.get("delegations")
    if not isinstance(delegations, list):
        raise AuthorityError("policy delegations must be a list")
    ids: set[str] = set()
    programs: set[str] = set()
    for entry in delegations:
        if not isinstance(entry, dict) or set(entry) != DELEGATION_FIELDS:
            raise AuthorityError("delegation has unknown or missing fields")
        delegation_id = entry.get("delegation_id")
        program_id = entry.get("program_id")
        if not isinstance(delegation_id, str) or not delegation_id or delegation_id in ids:
            raise AuthorityError("delegation IDs must be unique nonempty strings")
        if not isinstance(program_id, str) or not program_id or program_id in programs:
            raise AuthorityError("each program may have only one active delegation")
        ids.add(delegation_id)
        programs.add(program_id)
        _digest(entry.get("protocol_sha256"), "protocol_sha256")
        _digest(entry.get("objective_sha256"), "objective_sha256")
        _digest(entry.get("gate_sha256"), "gate_sha256")
        for field in ("protocol_dir", "gate_path"):
            value = entry.get(field)
            if not isinstance(value, str) or not Path(value).is_absolute():
                raise AuthorityError(f"{field} must be an absolute installed path")
        for field in ("max_cpu_seconds", "max_elapsed_seconds"):
            value = entry.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise AuthorityError(f"{field} must be positive")
        for field in ("max_invocations", "max_repair_attempts",
                      "max_measurement_attempts", "max_parallel"):
            value = entry.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise AuthorityError(f"{field} must be a nonnegative integer")
        if entry["max_invocations"] < 1 or entry["max_parallel"] != 1:
            raise AuthorityError("invocations must be positive and max_parallel must be 1")
        if entry["max_measurement_attempts"] > entry["max_invocations"]:
            raise AuthorityError("measurement attempts exceed invocation ceiling")
        if entry["max_repair_attempts"] > entry["max_invocations"]:
            raise AuthorityError("repair attempts exceed invocation ceiling")
        if not isinstance(entry.get("deadline_boot_id"), str) or not entry["deadline_boot_id"]:
            raise AuthorityError("delegation must bind to a kernel boot ID")
        deadline = entry.get("deadline_boottime_ns")
        if isinstance(deadline, bool) or not isinstance(deadline, int) or deadline <= 0:
            raise AuthorityError("delegation must bind to a monotonic boot-time deadline")
        for field in ("access_allowlist", "scope_allowlist", "repair_path_allowlist",
                      "source_path_allowlist"):
            values = entry.get(field)
            if (not isinstance(values, list) or any(not isinstance(item, str) or not item for item in values)
                    or len(values) != len(set(values))):
                raise AuthorityError(f"{field} must be a duplicate-free string list")
        if not entry["access_allowlist"] or not entry["scope_allowlist"]:
            raise AuthorityError("access and scientific scope allowlists cannot be empty")
        for item in entry["source_path_allowlist"]:
            path = Path(item)
            if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
                raise AuthorityError("source path allowlist entries must be safe repository-relative paths")
        run_plan = entry.get("run_plan")
        if not isinstance(run_plan, list) or len(run_plan) != entry["max_invocations"]:
            raise AuthorityError("run_plan must declare every consumed invocation slot")
        run_ids: set[str] = set()
        run_cpu = run_elapsed = 0.0
        role_counts = {"repair": 0, "measurement": 0}
        for slot in run_plan:
            if not isinstance(slot, dict) or set(slot) != {
                    "invocation_id", "role", "cpu_seconds", "elapsed_seconds"}:
                raise AuthorityError("run_plan slot has unknown or missing fields")
            run_id, role = slot.get("invocation_id"), slot.get("role")
            if not isinstance(run_id, str) or not run_id or run_id in run_ids:
                raise AuthorityError("run_plan invocation IDs must be unique nonempty strings")
            if role not in {"qualification", "repair", "measurement", "analysis", "reporting"}:
                raise AuthorityError("run_plan has an unsupported invocation role")
            for field in ("cpu_seconds", "elapsed_seconds"):
                value = slot.get(field)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                    raise AuthorityError(f"run_plan.{field} must be positive")
                if value < 1.0:
                    raise AuthorityError(f"run_plan.{field} must be at least one second for enforceable supervision")
            run_ids.add(run_id)
            run_cpu += float(slot["cpu_seconds"])
            run_elapsed += float(slot["elapsed_seconds"])
            if role in role_counts:
                role_counts[role] += 1
        if run_cpu > entry["max_cpu_seconds"] or run_elapsed > entry["max_elapsed_seconds"]:
            raise AuthorityError("run_plan reservations exceed the delegated envelope")
        if role_counts["repair"] > entry["max_repair_attempts"]:
            raise AuthorityError("run_plan exceeds the delegated repair count")
        if role_counts["measurement"] > entry["max_measurement_attempts"]:
            raise AuthorityError("run_plan exceeds the delegated measurement count")
        if now_boot_id is not None and entry["deadline_boot_id"] != now_boot_id:
            raise AuthorityError("delegation deadline belongs to a different kernel boot")
        if now_boottime_ns is not None and now_boottime_ns >= deadline:
            raise AuthorityError("delegation monotonic deadline has expired")
    return policy


def _validate_delegation(delegation: dict[str, Any]) -> dict[str, Any]:
    wrapper = {"schema": 1, "authority_id": "validated-delegation",
               "policy_revision": 1, "submitter_uids": [1],
               "delegations": [delegation]}
    validate_policy(wrapper)
    return delegation


def require_protected_file(path: Path, *, owner_uid: int = 0) -> None:
    """Fail closed unless the file and every ancestor are trusted and immutable."""
    try:
        file_stat = path.stat(follow_symlinks=False)
    except OSError as exc:
        raise AuthorityError(f"cannot inspect protected policy path: {exc}") from exc
    if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_uid != owner_uid:
        raise AuthorityError("policy must be a regular file owned by the authority UID")
    if file_stat.st_mode & 0o222:
        raise AuthorityError("policy must not be writable by its owner, group, or world")
    ancestors = [path.parent, *path.parent.parents]
    for ancestor in ancestors:
        try:
            ancestor_stat = ancestor.stat(follow_symlinks=False)
        except OSError as exc:
            raise AuthorityError(f"cannot inspect policy directory: {exc}") from exc
        if not stat.S_ISDIR(ancestor_stat.st_mode) or ancestor_stat.st_uid != owner_uid:
            raise AuthorityError("every policy ancestor must be a real authority-owned directory")
        if ancestor_stat.st_mode & 0o022:
            raise AuthorityError("policy ancestors must not be group/world writable")


def load_protected_policy(path: Path = Path("/etc/genetik-authority/policy.json"),
                          *, owner_uid: int = 0) -> dict[str, Any]:
    require_protected_file(path, owner_uid=owner_uid)
    try:
        policy = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthorityError(f"cannot load protected authority policy: {exc}") from exc
    return validate_policy(policy)


def validate_request(request: Any, policy: dict[str, Any]) -> dict[str, Any]:
    """Check a submitter request against policy without accepting authority data."""
    policy = validate_policy(policy)
    fields = {"schema", "request_id", "delegation_id", "program_id",
              "protocol_sha256", "objective_sha256", "scope", "access"}
    if not isinstance(request, dict) or set(request) != fields:
        raise AuthorityError("request has unknown fields or attempts to supply policy")
    if request.get("schema") != 1:
        raise AuthorityError("unsupported request schema")
    for field in ("request_id", "delegation_id", "program_id", "scope", "access"):
        if not isinstance(request.get(field), str) or not request[field]:
            raise AuthorityError(f"request {field} is required")
    _digest(request.get("protocol_sha256"), "request protocol digest")
    _digest(request.get("objective_sha256"), "request objective digest")
    delegation = next((item for item in policy["delegations"]
                       if item["delegation_id"] == request["delegation_id"]), None)
    if delegation is None or request["program_id"] != delegation["program_id"]:
        raise AuthorityError("request does not match an active delegation")
    if (request["protocol_sha256"] != delegation["protocol_sha256"]
            or request["objective_sha256"] != delegation["objective_sha256"]):
        raise AuthorityError("request protocol or objective is outside delegated authority")
    if request["scope"] not in delegation["scope_allowlist"]:
        raise AuthorityError("request scope is outside delegated authority")
    if request["access"] not in delegation["access_allowlist"]:
        raise AuthorityError("request access is outside delegated authority")
    return delegation


def validate_invocation_request(request: Any, policy: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Authorize only a predeclared invocation ID; requests carry no budgets."""
    fields = {"schema", "request_id", "delegation_id", "program_id",
              "protocol_sha256", "objective_sha256", "scope", "access",
              "invocation_id"}
    if not isinstance(request, dict) or set(request) != fields:
        raise AuthorityError("invocation request has unknown or missing fields")
    delegation = validate_request({key: value for key, value in request.items()
                                   if key != "invocation_id"}, policy)
    invocation_id = request.get("invocation_id")
    if not isinstance(invocation_id, str) or not invocation_id:
        raise AuthorityError("invocation_id is required")
    slot = _slot_for(delegation, invocation_id)
    if slot is None:
        raise AuthorityError("requested invocation is not in the protected plan")
    return delegation, slot


def require_peer_uid(connection: socket.socket, policy: dict[str, Any]) -> tuple[int, int, int]:
    """Authenticate the actual connected process using Linux SO_PEERCRED."""
    policy = validate_policy(policy)
    if not hasattr(socket, "SO_PEERCRED"):
        raise AuthorityError("kernel Unix-socket peer credentials are unavailable")
    try:
        peer = struct.unpack("3i", connection.getsockopt(socket.SOL_SOCKET,
                                                          socket.SO_PEERCRED,
                                                          struct.calcsize("3i")))
    except OSError as exc:
        raise AuthorityError(f"cannot read Unix-socket peer credentials: {exc}") from exc
    pid, uid, gid = peer
    if uid not in policy["submitter_uids"]:
        raise AuthorityError("connected UID is not an authorized local submitter")
    return pid, uid, gid


def _event_hash(event: dict[str, Any]) -> str:
    body = {key: value for key, value in event.items() if key != "event_sha256"}
    return sha256_bytes(canonical_json(body))


def _delegation_hash(delegation: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json(delegation))


def _slot_for(delegation: dict[str, Any], invocation_id: str) -> dict[str, Any] | None:
    return next((slot for slot in delegation["run_plan"]
                 if slot["invocation_id"] == invocation_id), None)


def _require_ledger_files(path: Path, lock_path: Path) -> None:
    """Require service-owned private state before reading or appending it."""
    expected_uid = os.geteuid()
    for candidate, label in ((path.parent, "ledger directory"),):
        try:
            info = candidate.stat(follow_symlinks=False)
        except OSError as exc:
            raise AuthorityError(f"cannot inspect {label}: {exc}") from exc
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != expected_uid
                or info.st_mode & 0o077):
            raise AuthorityError(f"{label} must be a private directory owned by the authority service")
    for candidate, label in ((path, "ledger"), (lock_path, "ledger lock")):
        if not candidate.exists():
            continue
        try:
            info = candidate.stat(follow_symlinks=False)
        except OSError as exc:
            raise AuthorityError(f"cannot inspect {label}: {exc}") from exc
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != expected_uid
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise AuthorityError(f"{label} must be a private regular authority-owned file")


@dataclass(frozen=True)
class LedgerState:
    head: str
    invocations: int
    cpu_reserved_seconds: float
    elapsed_reserved_seconds: float
    repairs: int
    measurement_attempts: int
    measurement_started: bool
    pending: str | None
    activated_correction_ids: tuple[str, ...]
    invocation_ids: frozenset[str]
    completed_outcomes: tuple[tuple[str, str], ...]


def replay_ledger(path: Path, delegation: dict[str, Any]) -> LedgerState:
    """Replay a hash-chained append-only event file, failing on ambiguity."""
    delegation = _validate_delegation(delegation)
    _require_ledger_files(path, path.with_suffix(path.suffix + ".lock"))
    if not path.exists():
        return LedgerState(ZERO_HASH, 0, 0.0, 0.0, 0, 0, False, None,
                           (), frozenset(), ())
    previous = ZERO_HASH
    invocations = repairs = measurements = 0
    cpu = elapsed = 0.0
    measurement_started = False
    pending: str | None = None
    activated: list[str] = []
    seen_invocation_ids: set[str] = set()
    completed_outcomes: dict[str, str] = {}
    try:
        lines = path.read_bytes().splitlines()
        for number, line in enumerate(lines, 1):
            event = json.loads(line)
            if not isinstance(event, dict) or event.get("previous_hash") != previous:
                raise AuthorityError(f"ledger chain breaks at event {number}")
            if event.get("delegation_sha256") != _delegation_hash(delegation):
                raise AuthorityError("ledger delegation identity differs from protected policy")
            if event.get("event_sha256") != _event_hash(event):
                raise AuthorityError(f"ledger event {number} digest mismatch")
            kind = event.get("event")
            if kind == "invocation_reserved":
                invocation_id = event.get("invocation_id")
                if (pending is not None or not isinstance(invocation_id, str)
                        or invocation_id in seen_invocation_ids):
                    raise AuthorityError("duplicate or concurrent invocation reservation")
                if event.get("delegation_id") != delegation["delegation_id"]:
                    raise AuthorityError("ledger event belongs to another delegation")
                slot = _slot_for(delegation, invocation_id)
                if slot is None:
                    raise AuthorityError("ledger invocation is absent from the protected reviewed plan")
                next_slot = next((candidate for candidate in delegation["run_plan"]
                                  if candidate["invocation_id"] not in seen_invocation_ids), None)
                if next_slot is None or next_slot["invocation_id"] != invocation_id:
                    raise AuthorityError("ledger invocation order differs from the protected plan")
                cpu_cap = event.get("reserved_cpu_seconds")
                elapsed_cap = event.get("reserved_elapsed_seconds")
                if (event.get("role") != slot["role"]
                        or cpu_cap != slot["cpu_seconds"]
                        or elapsed_cap != slot["elapsed_seconds"]):
                    raise AuthorityError("ledger reservation differs from the reviewed invocation plan")
                if (isinstance(cpu_cap, bool) or not isinstance(cpu_cap, (int, float)) or cpu_cap <= 0
                        or isinstance(elapsed_cap, bool) or not isinstance(elapsed_cap, (int, float))
                        or elapsed_cap <= 0):
                    raise AuthorityError("ledger reservation has invalid resource limits")
                invocations += 1
                cpu += float(cpu_cap)
                elapsed += float(elapsed_cap)
                role = event.get("role")
                if role == "repair":
                    repairs += 1
                elif role == "measurement":
                    measurements += 1
                    measurement_started = True
                elif role not in {"qualification", "analysis", "reporting"}:
                    raise AuthorityError("ledger contains an unknown invocation role")
                seen_invocation_ids.add(invocation_id)
                pending = invocation_id
            elif kind == "invocation_finished":
                if pending is None or event.get("invocation_id") != pending:
                    raise AuthorityError("completion has no matching pending invocation")
                outcome = event.get("outcome")
                if not isinstance(outcome, str) or not outcome:
                    raise AuthorityError("completion outcome is missing")
                completed_outcomes[pending] = outcome
                pending = None
            elif kind == "correction_activated":
                correction_id = event.get("correction_id")
                if (pending is not None or measurement_started or not isinstance(correction_id, str)
                        or correction_id in activated or len(activated) >= 1):
                    raise AuthorityError("duplicate or scientifically ineligible correction activation")
                activated.append(correction_id)
            else:
                raise AuthorityError(f"unknown ledger event at event {number}")
            previous = event["event_sha256"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        if isinstance(exc, AuthorityError):
            raise
        raise AuthorityError(f"cannot replay local authority ledger: {exc}") from exc
    if (invocations > delegation["max_invocations"]
            or cpu > delegation["max_cpu_seconds"]
            or elapsed > delegation["max_elapsed_seconds"]
            or repairs > delegation["max_repair_attempts"]
            or measurements > delegation["max_measurement_attempts"]):
        raise AuthorityError("ledger exceeds its immutable delegated envelope")
    return LedgerState(previous, invocations, cpu, elapsed, repairs, measurements,
                       measurement_started, pending, tuple(activated),
                       frozenset(seen_invocation_ids),
                       tuple(completed_outcomes.items()))


def _append_event(path: Path, lock_path: Path, event_body: dict[str, Any]) -> str:
    with _ledger_lock(path, lock_path):
        return _append_locked(path, event_body)


@contextmanager
def _ledger_lock(path: Path, lock_path: Path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _require_ledger_files(path, lock_path)
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(lock_path, flags, 0o600)
    with os.fdopen(descriptor, "r+b") as lock_file:
        _require_ledger_files(path, lock_path)
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        yield


def _append_locked(path: Path, event_body: dict[str, Any]) -> str:
    state_head = ZERO_HASH
    if path.exists():
        for line in path.read_bytes().splitlines():
            existing = json.loads(line)
            if (existing.get("previous_hash") != state_head
                    or existing.get("event_sha256") != _event_hash(existing)):
                raise AuthorityError("refusing to append to a corrupt authority ledger")
            state_head = existing["event_sha256"]
    event = {**event_body, "previous_hash": state_head}
    event["event_sha256"] = _event_hash(event)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        payload = canonical_json(event) + b"\n"
        if os.write(descriptor, payload) != len(payload):
            raise AuthorityError("short write while appending authority ledger")
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return event["event_sha256"]


def reserve_invocation(path: Path, lock_path: Path, delegation: dict[str, Any],
                       *, invocation_id: str,
                       boot_id: str, boottime_ns: int) -> str:
    """Durably charge an invocation before launch; failures never refund it."""
    delegation = _validate_delegation(delegation)
    if boot_id != delegation["deadline_boot_id"] or boottime_ns >= delegation["deadline_boottime_ns"]:
        raise AuthorityError("delegation deadline is stale or expired")
    slot = _slot_for(delegation, invocation_id)
    if slot is None:
        raise AuthorityError("invocation ID is not in the protected reviewed plan")
    role = slot["role"]
    cpu_seconds = slot["cpu_seconds"]
    elapsed_seconds = slot["elapsed_seconds"]
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if state.pending is not None:
            raise AuthorityError("an unfinished reservation blocks new work")
        if invocation_id in state.invocation_ids:
            raise AuthorityError("invocation identifier has already been consumed")
        next_slot = next((candidate for candidate in delegation["run_plan"]
                          if candidate["invocation_id"] not in state.invocation_ids), None)
        if next_slot is None or next_slot["invocation_id"] != invocation_id:
            raise AuthorityError("invocation is out of order for the protected run plan")
        if role == "measurement":
            outcomes = dict(state.completed_outcomes)
            prior_slots = delegation["run_plan"][:delegation["run_plan"].index(slot)]
            if any(outcomes.get(previous["invocation_id"]) != "completed"
                   for previous in prior_slots):
                raise AuthorityError("measurement is blocked until every prior planned invocation completes successfully")
        if state.invocations + 1 > delegation["max_invocations"]:
            raise AuthorityError("delegated invocation capacity exhausted")
        if state.cpu_reserved_seconds + cpu_seconds > delegation["max_cpu_seconds"]:
            raise AuthorityError("delegated CPU capacity exhausted")
        if state.elapsed_reserved_seconds + elapsed_seconds > delegation["max_elapsed_seconds"]:
            raise AuthorityError("delegated elapsed capacity exhausted")
        if role == "repair" and state.repairs + 1 > delegation["max_repair_attempts"]:
            raise AuthorityError("delegated repair capacity exhausted")
        if role == "measurement" and state.measurement_attempts + 1 > delegation["max_measurement_attempts"]:
            raise AuthorityError("delegated measurement capacity exhausted")
        event = {
            "event": "invocation_reserved", "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "invocation_id": invocation_id, "role": role,
            "reserved_cpu_seconds": cpu_seconds,
            "reserved_elapsed_seconds": elapsed_seconds,
            "reserved_at_boottime_ns": boottime_ns, "boot_id": boot_id,
        }
        return _append_locked(path, event)


def finish_invocation(path: Path, lock_path: Path, delegation: dict[str, Any],
                      *, invocation_id: str, outcome: str,
                      measured_cpu_seconds: float | None,
                      measured_elapsed_seconds: float | None) -> str:
    """Close a reservation without refunding its conservative charge."""
    delegation = _validate_delegation(delegation)
    if not isinstance(outcome, str) or not outcome:
        raise AuthorityError("invocation outcome is required")
    for value in (measured_cpu_seconds, measured_elapsed_seconds):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
            raise AuthorityError("measured resource values must be nonnegative or unavailable")
    slot = _slot_for(delegation, invocation_id)
    if slot is None:
        raise AuthorityError("invocation is absent from the protected plan")
    if ((measured_cpu_seconds is not None and measured_cpu_seconds > slot["cpu_seconds"])
            or (measured_elapsed_seconds is not None
                and measured_elapsed_seconds > slot["elapsed_seconds"])):
        raise AuthorityError("measured use exceeded its reservation; pending charge remains fail-closed")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if state.pending != invocation_id:
            raise AuthorityError("no matching pending invocation to finish")
        return _append_locked(path, {
            "event": "invocation_finished", "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "invocation_id": invocation_id, "outcome": outcome,
            "measured_cpu_seconds": measured_cpu_seconds,
            "measured_elapsed_seconds": measured_elapsed_seconds,
            "finished_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })


def activate_correction(path: Path, lock_path: Path, delegation: dict[str, Any],
                        *, correction_id: str, predecessor_protocol_sha256: str,
                        successor_protocol_sha256: str, predecessor_ledger_head: str,
                        current_protocol_sha256: str,
                        verified_ledger_head: str, failed_receipt_sha256: str,
                        predecessor_outputs_sha256: str,
                        correction_spec_sha256: str, review_events_sha256: str,
                        review_decision_sha256: str) -> str:
    """Record one reviewed correction only before any measurement reservation.

    The trusted caller must independently verify each referenced artifact
    before calling this function. Their exact digests are retained in the
    ledger; a digest alone is not proof that review or receipt verification
    occurred.
    """
    delegation = _validate_delegation(delegation)
    _digest(predecessor_protocol_sha256, "predecessor protocol digest")
    _digest(successor_protocol_sha256, "successor protocol digest")
    _digest(failed_receipt_sha256, "failed receipt digest")
    _digest(predecessor_outputs_sha256, "predecessor outputs digest")
    _digest(correction_spec_sha256, "correction specification digest")
    _digest(review_events_sha256, "independent review events digest")
    _digest(review_decision_sha256, "independent review decision digest")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if state.pending or state.measurement_started or state.activated_correction_ids:
            raise AuthorityError("correction is duplicate or measurements have started")
        if current_protocol_sha256 != predecessor_protocol_sha256:
            raise AuthorityError("correction predecessor protocol digest is stale")
        if state.head != predecessor_ledger_head or state.head != verified_ledger_head:
            raise AuthorityError("correction predecessor authority-ledger head is stale")
        if not correction_id:
            raise AuthorityError("correction ID is required")
        return _append_locked(path, {
            "event": "correction_activated", "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": correction_id,
            "predecessor_protocol_sha256": predecessor_protocol_sha256,
            "successor_protocol_sha256": successor_protocol_sha256,
            "predecessor_ledger_head": predecessor_ledger_head,
            "failed_receipt_sha256": failed_receipt_sha256,
            "predecessor_outputs_sha256": predecessor_outputs_sha256,
            "correction_spec_sha256": correction_spec_sha256,
            "review_events_sha256": review_events_sha256,
            "review_decision_sha256": review_decision_sha256,
            "activated_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })
