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
RECOVERY_FIELDS = {
    "schema", "correction_id", "predecessor_protocol_dir",
    "predecessor_protocol_sha256", "predecessor_ledger_head",
    "failed_receipt_sha256", "predecessor_outputs_sha256",
    "correction_spec_path", "correction_spec_sha256",
    "authorization_path", "authorization_sha256",
    "review_decision_path", "review_decision_sha256",
    "review_events_path", "review_events_sha256",
    "activation_cpu_seconds", "activation_elapsed_seconds", "activation_attempts",
}
HEX = set("0123456789abcdef")
# Keep enough of the absolute authorization deadline for systemd to terminate
# the unit and for the authority to persist its terminal receipt.
TERMINATION_MARGIN_SECONDS = 5.0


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
        if (not isinstance(entry, dict)
                or set(entry) not in (DELEGATION_FIELDS, DELEGATION_FIELDS | {"recovery"})):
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
        recovery = entry.get("recovery")
        if recovery is not None:
            if not isinstance(recovery, dict) or set(recovery) != RECOVERY_FIELDS or recovery.get("schema") != 1:
                raise AuthorityError("reviewed correction binding has unknown or missing fields")
            if (not isinstance(recovery.get("correction_id"), str) or not recovery["correction_id"]
                    or recovery.get("predecessor_protocol_sha256") == entry["protocol_sha256"]):
                raise AuthorityError("reviewed correction must bind distinct predecessor and successor protocols")
            for field in ("predecessor_protocol_sha256", "predecessor_ledger_head",
                          "failed_receipt_sha256", "predecessor_outputs_sha256",
                          "correction_spec_sha256", "authorization_sha256",
                          "review_decision_sha256", "review_events_sha256"):
                _digest(recovery.get(field), f"recovery.{field}")
            for field in ("activation_cpu_seconds", "activation_elapsed_seconds"):
                value = recovery.get(field)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                    raise AuthorityError(f"recovery.{field} must be a positive reservation")
            attempts = recovery.get("activation_attempts")
            if isinstance(attempts, bool) or not isinstance(attempts, int) or not 1 <= attempts <= 3:
                raise AuthorityError("recovery.activation_attempts must be between one and three")
            for field in ("predecessor_protocol_dir", "correction_spec_path",
                          "authorization_path", "review_decision_path", "review_events_path"):
                value = recovery.get(field)
                if not isinstance(value, str) or not Path(value).is_absolute():
                    raise AuthorityError(f"recovery.{field} must be an absolute protected path")
            if entry["max_repair_attempts"] < 1:
                raise AuthorityError("a recovery-bound delegation must allow its reviewed correction")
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
        if recovery is not None and (
                run_cpu + recovery["activation_cpu_seconds"] > entry["max_cpu_seconds"]
                or run_elapsed + recovery["activation_elapsed_seconds"] > entry["max_elapsed_seconds"]):
            raise AuthorityError("run plan and correction activation exceed the delegated envelope")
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
    activation_pending: str | None
    activation_reservation_head: str | None
    activation_reserved_cpu_seconds: float
    activation_reserved_elapsed_seconds: float
    activation_started: bool
    activation_attempt_count: int
    activation_attempt_pending: str | None
    activation_attempt_unit: str | None
    activation_attempt_start_boottime_ns: int | None
    activation_attempt_cpu_cap: float
    activation_attempt_elapsed_cap: float
    activation_used_cpu_seconds: float
    activation_used_elapsed_seconds: float


def replay_ledger(path: Path, delegation: dict[str, Any]) -> LedgerState:
    """Replay a hash-chained append-only event file, failing on ambiguity."""
    delegation = _validate_delegation(delegation)
    _require_ledger_files(path, path.with_suffix(path.suffix + ".lock"))
    if not path.exists():
        return LedgerState(ZERO_HASH, 0, 0.0, 0.0, 0, 0, False, None,
                           (), frozenset(), (), None, None, 0.0, 0.0, False,
                           0, None, None, None, 0.0, 0.0, 0.0, 0.0)
    previous = ZERO_HASH
    invocations = repairs = measurements = 0
    cpu = elapsed = 0.0
    measurement_started = False
    pending: str | None = None
    activated: list[str] = []
    seen_invocation_ids: set[str] = set()
    completed_outcomes: dict[str, str] = {}
    activation_pending: str | None = None
    activation_reservation_head: str | None = None
    activation_cpu = activation_elapsed = 0.0
    activation_started = False
    activation_attempt_count = 0
    activation_attempt_ids: set[str] = set()
    activation_attempt_units: set[str] = set()
    activation_attempt_pending: str | None = None
    activation_attempt_unit: str | None = None
    activation_attempt_start: int | None = None
    activation_attempt_cpu_cap = activation_attempt_elapsed_cap = 0.0
    activation_used_cpu = activation_used_elapsed = 0.0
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
                        or event.get("delegation_id") != delegation["delegation_id"]
                        or correction_id in activated or len(activated) >= 1):
                    raise AuthorityError("duplicate or scientifically ineligible correction activation")
                reservation_head = event.get("activation_reservation_head")
                if reservation_head is not None:
                    recovery = delegation.get("recovery")
                    expected_fields = {
                        "predecessor_protocol_sha256": "predecessor_protocol_sha256",
                        "predecessor_ledger_head": "predecessor_ledger_head",
                        "failed_receipt_sha256": "failed_receipt_sha256",
                        "predecessor_outputs_sha256": "predecessor_outputs_sha256",
                        "correction_spec_sha256": "correction_spec_sha256",
                        "authorization_sha256": "authorization_sha256",
                        "review_decision_sha256": "review_decision_sha256",
                        "review_events_sha256": "review_events_sha256",
                    }
                    if (activation_pending != correction_id
                            or activation_reservation_head != reservation_head
                            or not activation_started
                            or activation_attempt_pending is not None
                            or not recovery
                            or any(event.get(name) != recovery.get(bound)
                                   for name, bound in expected_fields.items())
                            or event.get("activation_cpu_seconds", 0) > activation_cpu
                            or event.get("activation_elapsed_seconds", 0) > activation_elapsed
                            or event.get("activation_cpu_seconds") != activation_used_cpu
                            or event.get("activation_elapsed_seconds") != activation_used_elapsed):
                        raise AuthorityError("correction completion does not match its durable reservation")
                    activation_pending = None
                    activation_started = False
                activated.append(correction_id)
            elif kind == "correction_activation_reserved":
                recovery = delegation.get("recovery")
                correction_id = event.get("correction_id")
                if (pending is not None or measurement_started or activated
                        or activation_pending is not None or not recovery
                        or event.get("delegation_id") != delegation["delegation_id"]
                        or correction_id != recovery.get("correction_id")
                        or event.get("reserved_cpu_seconds") != recovery.get("activation_cpu_seconds")
                        or event.get("reserved_elapsed_seconds") != recovery.get("activation_elapsed_seconds")):
                    raise AuthorityError("invalid, duplicate, or scientifically ineligible correction reservation")
                activation_pending = correction_id
                activation_reservation_head = event["event_sha256"]
                activation_cpu = float(event["reserved_cpu_seconds"])
                activation_elapsed = float(event["reserved_elapsed_seconds"])
                cpu += activation_cpu
                elapsed += activation_elapsed
            elif kind == "correction_activation_started":
                if (activation_pending != event.get("correction_id") or activation_started
                        or event.get("delegation_id") != delegation["delegation_id"]
                        or event.get("reservation_head") != activation_reservation_head):
                    raise AuthorityError("correction start does not match its unique durable reservation")
                activation_started = True
            elif kind == "correction_activation_attempt_started":
                recovery = delegation.get("recovery")
                attempt_number = activation_attempt_count + 1
                if (not activation_started or activation_pending != event.get("correction_id")
                        or activation_attempt_pending is not None or not recovery
                        or attempt_number > recovery.get("activation_attempts", 0)
                        or event.get("attempt_number") != attempt_number
                        or not isinstance(event.get("attempt_id"), str) or not event["attempt_id"]
                        or not isinstance(event.get("unit"), str) or not event["unit"]
                        or event["attempt_id"] in activation_attempt_ids
                        or event["unit"] in activation_attempt_units
                        or type(event.get("started_at_boottime_ns")) is not int
                        or event["started_at_boottime_ns"] <= 0):
                    raise AuthorityError("correction activation attempt is duplicate, out of order, or invalid")
                cpu_cap, elapsed_cap = event.get("cpu_cap_seconds"), event.get("elapsed_cap_seconds")
                if (isinstance(cpu_cap, bool) or not isinstance(cpu_cap, (int, float)) or cpu_cap <= 0
                        or isinstance(elapsed_cap, bool) or not isinstance(elapsed_cap, (int, float))
                        or elapsed_cap <= 0
                        or activation_used_cpu + cpu_cap > activation_cpu
                        or activation_used_elapsed + elapsed_cap > activation_elapsed):
                    raise AuthorityError("correction activation attempt exceeds its remaining reservation")
                activation_attempt_count = attempt_number
                activation_attempt_ids.add(event["attempt_id"])
                activation_attempt_units.add(event["unit"])
                activation_attempt_pending = event["attempt_id"]
                activation_attempt_unit = event["unit"]
                activation_attempt_start = event["started_at_boottime_ns"]
                activation_attempt_cpu_cap = float(cpu_cap)
                activation_attempt_elapsed_cap = float(elapsed_cap)
            elif kind == "correction_activation_attempt_finished":
                if (activation_attempt_pending is None
                        or event.get("correction_id") != activation_pending
                        or event.get("attempt_id") != activation_attempt_pending
                        or event.get("unit") != activation_attempt_unit):
                    raise AuthorityError("correction activation attempt completion has no matching start")
                cpu_used, elapsed_used = event.get("charged_cpu_seconds"), event.get("charged_elapsed_seconds")
                if (isinstance(cpu_used, bool) or not isinstance(cpu_used, (int, float))
                        or cpu_used < 0 or cpu_used > activation_attempt_cpu_cap
                        or isinstance(elapsed_used, bool) or not isinstance(elapsed_used, (int, float))
                        or elapsed_used < 0 or elapsed_used > activation_attempt_elapsed_cap
                        or not isinstance(event.get("outcome"), str) or not event["outcome"]):
                    raise AuthorityError("correction activation attempt charge exceeds its reservation")
                activation_used_cpu += float(cpu_used)
                activation_used_elapsed += float(elapsed_used)
                activation_attempt_pending = None
                activation_attempt_unit = None
                activation_attempt_start = None
                activation_attempt_cpu_cap = activation_attempt_elapsed_cap = 0.0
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
                       tuple(completed_outcomes.items()), activation_pending,
                       activation_reservation_head, activation_cpu, activation_elapsed,
                       activation_started, activation_attempt_count,
                       activation_attempt_pending, activation_attempt_unit,
                       activation_attempt_start, activation_attempt_cpu_cap,
                       activation_attempt_elapsed_cap, activation_used_cpu,
                       activation_used_elapsed)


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
    deadline_remaining = (delegation["deadline_boottime_ns"] - boottime_ns) / 1_000_000_000
    slot = _slot_for(delegation, invocation_id)
    if boot_id != delegation["deadline_boot_id"]:
        raise AuthorityError("delegation deadline is stale")
    if slot is None:
        raise AuthorityError("invocation ID is not in the protected reviewed plan")
    if deadline_remaining < float(slot["elapsed_seconds"]) + TERMINATION_MARGIN_SECONDS:
        raise AuthorityError("absolute delegation deadline cannot fit this reservation and termination margin")
    role = slot["role"]
    cpu_seconds = slot["cpu_seconds"]
    elapsed_seconds = slot["elapsed_seconds"]
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if delegation.get("recovery") and not state.activated_correction_ids:
            raise AuthorityError("invocations are blocked until the reviewed correction is activated")
        if state.activation_pending:
            raise AuthorityError("an interrupted correction activation blocks invocation admission")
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


def reserve_correction_activation(path: Path, lock_path: Path,
                                  delegation: dict[str, Any], *,
                                  correction_id: str, expected_head: str) -> str:
    """Durably consume the one protected activation allowance before recovery work."""
    delegation = _validate_delegation(delegation)
    recovery = delegation.get("recovery")
    if not recovery or recovery.get("correction_id") != correction_id:
        raise AuthorityError("correction is not in the protected recovery binding")
    _digest(expected_head, "expected authority ledger head")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if state.head != expected_head:
            raise AuthorityError("correction activation authority-ledger head is stale")
        if state.activation_pending == correction_id:
            return state.activation_reservation_head or state.head
        if state.pending or state.invocations or state.measurement_started or state.activated_correction_ids:
            raise AuthorityError("correction activation is duplicate or measurements have started")
        cpu = float(recovery["activation_cpu_seconds"])
        elapsed = float(recovery["activation_elapsed_seconds"])
        if (state.cpu_reserved_seconds + cpu > delegation["max_cpu_seconds"]
                or state.elapsed_reserved_seconds + elapsed > delegation["max_elapsed_seconds"]):
            raise AuthorityError("correction activation exceeds remaining delegated resources")
        return _append_locked(path, {
            "event": "correction_activation_reserved",
            "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": correction_id,
            "reserved_cpu_seconds": cpu,
            "reserved_elapsed_seconds": elapsed,
            "reserved_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })


def mark_correction_activation_started(path: Path, lock_path: Path,
                                       delegation: dict[str, Any], *,
                                       correction_id: str) -> str:
    """Record entry into bounded recovery execution exactly once."""
    delegation = _validate_delegation(delegation)
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if state.activation_pending != correction_id or state.activation_started:
            raise AuthorityError("correction activation is absent, already started, or consumed")
        return _append_locked(path, {
            "event": "correction_activation_started",
            "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": correction_id,
            "reservation_head": state.activation_reservation_head,
            "started_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })


def begin_correction_activation_attempt(path: Path, lock_path: Path,
                                        delegation: dict[str, Any], *,
                                        correction_id: str, attempt_id: str,
                                        unit: str, cpu_cap_seconds: float,
                                        elapsed_cap_seconds: float) -> str:
    """Append one bounded gate attempt within the single activation envelope."""
    delegation = _validate_delegation(delegation)
    for label, value in (("attempt CPU", cpu_cap_seconds),
                         ("attempt elapsed", elapsed_cap_seconds)):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not 0 < value < float("inf")):
            raise AuthorityError(f"{label} cap must be finite and positive")
    if not isinstance(attempt_id, str) or not attempt_id or not isinstance(unit, str) or not unit:
        raise AuthorityError("activation attempt identity and transient unit are required")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        recovery = delegation.get("recovery")
        if (not recovery or recovery.get("correction_id") != correction_id
                or state.activation_pending != correction_id or not state.activation_started
                or state.activation_attempt_pending is not None
                or state.activation_attempt_count >= recovery["activation_attempts"]):
            raise AuthorityError("correction activation has no available bounded attempt")
        if (state.activation_used_cpu_seconds + cpu_cap_seconds > state.activation_reserved_cpu_seconds
                or state.activation_used_elapsed_seconds + elapsed_cap_seconds
                > state.activation_reserved_elapsed_seconds):
            raise AuthorityError("activation attempt does not fit its remaining reserved envelope")
        return _append_locked(path, {
            "event": "correction_activation_attempt_started",
            "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": correction_id,
            "attempt_number": state.activation_attempt_count + 1,
            "attempt_id": attempt_id,
            "unit": unit,
            "cpu_cap_seconds": cpu_cap_seconds,
            "elapsed_cap_seconds": elapsed_cap_seconds,
            "started_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })


def finish_correction_activation_attempt(path: Path, lock_path: Path,
                                         delegation: dict[str, Any], *,
                                         attempt_id: str, unit: str,
                                         charged_cpu_seconds: float,
                                         charged_elapsed_seconds: float,
                                         outcome: str) -> str:
    """Durably close an attempt; interrupted unknown use is charged at its cap."""
    delegation = _validate_delegation(delegation)
    for label, value in (("attempt CPU charge", charged_cpu_seconds),
                         ("attempt elapsed charge", charged_elapsed_seconds)):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not 0 <= value < float("inf")):
            raise AuthorityError(f"{label} must be finite and nonnegative")
    if not isinstance(outcome, str) or not outcome:
        raise AuthorityError("activation attempt outcome is required")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if (state.activation_attempt_pending != attempt_id
                or state.activation_attempt_unit != unit
                or charged_cpu_seconds > state.activation_attempt_cpu_cap
                or charged_elapsed_seconds > state.activation_attempt_elapsed_cap):
            raise AuthorityError("activation attempt completion differs from its outstanding reservation")
        return _append_locked(path, {
            "event": "correction_activation_attempt_finished",
            "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": delegation["recovery"]["correction_id"],
            "attempt_id": attempt_id,
            "unit": unit,
            "charged_cpu_seconds": charged_cpu_seconds,
            "charged_elapsed_seconds": charged_elapsed_seconds,
            "outcome": outcome,
            "finished_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })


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
                        authorization_sha256: str, review_decision_sha256: str,
                        expected_authority_head: str,
                        successor_program_dir: str,
                        activation_cpu_seconds: float,
                        activation_elapsed_seconds: float) -> str:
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
    _digest(authorization_sha256, "operator authorization digest")
    _digest(review_events_sha256, "independent review events digest")
    _digest(review_decision_sha256, "independent review decision digest")
    _digest(expected_authority_head, "expected authority ledger head")
    for label, value in (("activation CPU", activation_cpu_seconds),
                         ("activation elapsed", activation_elapsed_seconds)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float("inf"):
            raise AuthorityError(f"{label} charge must be finite and nonnegative")
    if not isinstance(successor_program_dir, str) or not Path(successor_program_dir).is_absolute():
        raise AuthorityError("activated successor directory must be absolute")
    with _ledger_lock(path, lock_path):
        state = replay_ledger(path, delegation)
        if (state.pending or state.invocations or state.measurement_started
                or state.activated_correction_ids or state.activation_pending != correction_id
                or not state.activation_started or state.activation_attempt_pending is not None):
            raise AuthorityError("correction is duplicate or measurements have started")
        if current_protocol_sha256 != predecessor_protocol_sha256:
            raise AuthorityError("correction predecessor protocol digest is stale")
        if predecessor_ledger_head != verified_ledger_head:
            raise AuthorityError("correction predecessor canonical ledger head was not independently verified")
        if state.head != expected_authority_head:
            raise AuthorityError("correction authority-ledger head is stale")
        recovery = delegation.get("recovery")
        if (activation_cpu_seconds != state.activation_used_cpu_seconds
                or activation_elapsed_seconds != state.activation_used_elapsed_seconds):
            raise AuthorityError("correction activation charge differs from completed attempt accounting")
        if (not recovery or recovery.get("correction_id") != correction_id
                or recovery.get("predecessor_protocol_sha256") != predecessor_protocol_sha256
                or recovery.get("predecessor_ledger_head") != predecessor_ledger_head
                or recovery.get("failed_receipt_sha256") != failed_receipt_sha256
                or recovery.get("predecessor_outputs_sha256") != predecessor_outputs_sha256
                or recovery.get("correction_spec_sha256") != correction_spec_sha256
                or recovery.get("authorization_sha256") != authorization_sha256
                or recovery.get("review_decision_sha256") != review_decision_sha256
                or recovery.get("review_events_sha256") != review_events_sha256):
            raise AuthorityError("correction is stale or differs from the administrator-protected recovery binding")
        if not correction_id:
            raise AuthorityError("correction ID is required")
        return _append_locked(path, {
            "event": "correction_activated", "delegation_id": delegation["delegation_id"],
            "delegation_sha256": _delegation_hash(delegation),
            "correction_id": correction_id,
            "predecessor_protocol_sha256": predecessor_protocol_sha256,
            "successor_protocol_sha256": successor_protocol_sha256,
            "predecessor_ledger_head": predecessor_ledger_head,
            "authority_predecessor_head": state.head,
            "activation_reservation_head": state.activation_reservation_head,
            "current_protocol_sha256": current_protocol_sha256,
            "successor_program_dir": successor_program_dir,
            "failed_receipt_sha256": failed_receipt_sha256,
            "predecessor_outputs_sha256": predecessor_outputs_sha256,
            "correction_spec_sha256": correction_spec_sha256,
            "authorization_sha256": authorization_sha256,
            "review_events_sha256": review_events_sha256,
            "review_decision_sha256": review_decision_sha256,
            "activation_cpu_seconds": activation_cpu_seconds,
            "activation_elapsed_seconds": activation_elapsed_seconds,
            "activated_at_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        })
