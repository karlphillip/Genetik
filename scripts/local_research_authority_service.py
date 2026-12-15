#!/usr/bin/env python3
"""One-request systemd socket-activated local research authority service."""

from __future__ import annotations

import json
import argparse
import fcntl
import os
import grp
import pwd
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any, Callable
from dataclasses import dataclass

import local_research_authority as authority
import research_execution


POLICY_PATH = Path("/etc/genetik-authority/policy.json")
STATE_ROOT = Path("/var/lib/genetik-authority")
MAX_REQUEST_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
SYSTEMD_RUNNER = "/usr/bin/python3"
SYSTEMD_RUN = "/usr/bin/systemd-run"
SYSTEMCTL = "/usr/bin/systemctl"
WORKER_USER = "genetik-worker"
MAX_CANONICAL_LEDGER_BYTES = 16 * 1024 * 1024
TERMINATION_MARGIN_SECONDS = authority.TERMINATION_MARGIN_SECONDS


@dataclass(frozen=True)
class ProtocolSnapshot:
    snapshot_program_directory: Path
    bind_configuration: list[str]
    original_ledger_root: Path
    canonical_ledger_directory: Path
    protected_ledger_directory: Path
    gate_writable_paths: list[Path]


def _is_root_authority() -> bool:
    return os.geteuid() == 0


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
    marker_path = program_dir / "PROGRAM.sha256"
    try:
        if (package_path.is_symlink() or marker_path.is_symlink()
                or not package_path.is_file() or not marker_path.is_file()):
            raise authority.AuthorityError("frozen program and marker must be regular non-symlink files")
        raw = package_path.read_bytes()
        json.loads(raw)
        marker = marker_path.read_text(encoding="ascii").split()
    except (OSError, json.JSONDecodeError) as exc:
        raise authority.AuthorityError(f"cannot read the delegated frozen program: {exc}") from exc
    digest = authority.sha256_bytes(raw)
    if marker != [digest, "program.json"]:
        raise authority.AuthorityError("frozen program checksum marker does not match exact file bytes")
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


def _worker_identity_environment(*, user: str = WORKER_USER,
                                 ledger_root: Path | None = None,
                                 environ: dict[str, str] | None = None) -> dict[str, str]:
    """Return the complete, verified identity handoff for a transient service.

    systemd-run's client environment is not an authorization channel for a
    system service. These values must be explicitly installed as unit
    Environment properties and revalidated by the research gate.
    """
    if environ is not None:
        uid_text = environ.get("GENETIK_RESEARCH_WORKER_UID")
        gid_text = environ.get("GENETIK_RESEARCH_WORKER_GID")
        ledger_text = environ.get("GENETIK_RESEARCH_PROCESS_LEDGER_ROOT")
        if uid_text is None and gid_text is None and ledger_text is None:
            raise authority.AuthorityError("authority worker identity binding is missing")
        if uid_text is None or gid_text is None or ledger_text is None:
            raise authority.AuthorityError("authority worker identity binding is incomplete")
        if (not uid_text.isdecimal() or not gid_text.isdecimal()
                or str(int(uid_text)) != uid_text or str(int(gid_text)) != gid_text):
            raise authority.AuthorityError("authority worker identity binding is malformed")
        uid, gid = int(uid_text), int(gid_text)
        expected = pwd.getpwnam(user)
        expected_gid = grp.getgrnam(user).gr_gid
        if uid <= 0 or gid <= 0 or uid != expected.pw_uid or gid != expected_gid:
            raise authority.AuthorityError("authority worker identity binding does not match the restricted worker")
        path = Path(ledger_text)
        if not path.is_absolute() or path != path.resolve(strict=False):
            raise authority.AuthorityError("authority process-ledger root must be a canonical absolute path")
        return {"GENETIK_RESEARCH_WORKER_UID": uid_text,
                "GENETIK_RESEARCH_WORKER_GID": gid_text,
                "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": str(path)}

    worker = pwd.getpwnam(user)
    group = grp.getgrnam(user)
    if worker.pw_uid <= 0 or group.gr_gid <= 0:
        raise authority.AuthorityError("configured authority worker must have non-root UID and GID")
    if ledger_root is None or not ledger_root.is_absolute():
        raise authority.AuthorityError("authority process-ledger root must be an absolute path")
    return {"GENETIK_RESEARCH_WORKER_UID": str(worker.pw_uid),
            "GENETIK_RESEARCH_WORKER_GID": str(group.gr_gid),
            "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": str(ledger_root)}


def _deadline_remaining(delegation: dict[str, Any], *, boot_id: str | None = None,
                        boottime_ns: int | None = None) -> float:
    current_boot = boot_id or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    current_time = (time.clock_gettime_ns(time.CLOCK_BOOTTIME)
                    if boottime_ns is None else boottime_ns)
    if current_boot != delegation["deadline_boot_id"]:
        raise authority.AuthorityError("absolute delegation deadline belongs to a different kernel boot")
    remaining = (int(delegation["deadline_boottime_ns"]) - current_time) / 1_000_000_000
    if remaining <= 0:
        raise authority.AuthorityError("absolute delegation deadline has expired")
    return remaining


def _require_snapshot_deadline(delegation: dict[str, Any]) -> None:
    if _deadline_remaining(delegation) <= TERMINATION_MARGIN_SECONDS:
        raise authority.AuthorityError(
            "absolute delegation deadline leaves no termination margin during input preparation")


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


def _run_id_already_reserved(program_dir: Path, run_id: str) -> bool:
    package = json.loads((program_dir / "program.json").read_bytes())
    budget = package.get("program_budget")
    if not isinstance(budget, dict) or not isinstance(budget.get("ledger_dir"), str):
        raise authority.AuthorityError("protocol lacks a canonical process ledger path")
    ledger = Path(budget["ledger_dir"]) / "process-events.jsonl"
    if not ledger.exists():
        return False
    if ledger.is_symlink() or not ledger.is_file():
        raise authority.AuthorityError("canonical process ledger event stream is not a regular file")
    if ledger.stat().st_size > MAX_CANONICAL_LEDGER_BYTES:
        raise authority.AuthorityError("canonical process ledger exceeds the bounded admission read size")
    try:
        for line in ledger.read_bytes().splitlines():
            event = json.loads(line)
            if event.get("event") == "reserved" and event.get("run_id") == run_id:
                return True
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        raise authority.AuthorityError("canonical process ledger cannot be inspected safely") from exc
    return False


def _snapshot_source_tree(package: dict[str, Any], snapshot_root: Path,
                          path_allowlist: list[str],
                          deadline: dict[str, Any] | None = None) -> list[str]:
    """Materialize the exact Git tree named by source_commit, without hooks."""
    source_files = [item for item in package.get("artifacts", [])
                    if isinstance(item, dict) and item.get("role") == "source"]
    if not source_files:
        return []
    if not path_allowlist:
        raise authority.AuthorityError("source execution requires a root-owned repository path allowlist")
    for entry in path_allowlist:
        path = PurePosixPath(entry)
        if (not entry or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts)
                or any(char in entry for char in "*?[]")):
            raise authority.AuthorityError("source tree policy has an unsafe path prefix")
    commit = package.get("source_commit")
    if (not isinstance(commit, str) or len(commit) != 40
            or any(char not in "0123456789abcdef" for char in commit)):
        raise authority.AuthorityError("source artifacts require a full frozen source_commit")
    roots: set[Path] = set()
    for item in source_files:
        if deadline is not None:
            _require_snapshot_deadline(deadline)
        path = Path(item["path"]).resolve(strict=True)
        result = subprocess.run(["/usr/bin/git", "-c", "core.hooksPath=/dev/null",
                                 "-C", str(path.parent), "rev-parse", "--show-toplevel"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=5, check=False,
                                env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
        if result.returncode != 0:
            raise authority.AuthorityError("cannot identify the Git root for a pinned source artifact")
        roots.add(Path(result.stdout.strip()).resolve(strict=True))
    if len(roots) != 1:
        raise authority.AuthorityError("one protocol must resolve its source artifacts to one Git tree")
    root = next(iter(roots))
    tree_dir = snapshot_root / "source-tree"
    tree_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    tree_digest = subprocess.run(["/usr/bin/git", "-C", str(root), "rev-parse",
                                  commit + "^{tree}"], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, timeout=5, check=False,
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
    if tree_digest.returncode != 0 or len(tree_digest.stdout.strip()) not in {40, 64}:
        raise authority.AuthorityError("frozen source commit is absent from the source repository")
    archive_paths = [":(literal)" + entry for entry in path_allowlist]
    archive_timeout = 30
    if deadline is not None:
        _require_snapshot_deadline(deadline)
        archive_timeout = min(archive_timeout, max(1, int(
            _deadline_remaining(deadline) - TERMINATION_MARGIN_SECONDS)))
    archive = subprocess.run(["/usr/bin/git", "-C", str(root), "-c", "core.hooksPath=/dev/null",
                              "archive", "--format=tar", commit, "--", *archive_paths],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=archive_timeout, check=False,
                            env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
    if archive.returncode != 0:
        raise authority.AuthorityError("cannot archive the frozen source commit")
    try:
        with tarfile.open(fileobj=__import__("io").BytesIO(archive.stdout), mode="r:") as tar:
            for member in tar:
                if deadline is not None:
                    _require_snapshot_deadline(deadline)
                path = PurePosixPath(member.name)
                if path.is_absolute() or ".." in path.parts or member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                    raise authority.AuthorityError("frozen Git source tree contains an unsupported entry")
                destination = tree_dir.joinpath(*path.parts)
                if member.isdir():
                    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
                else:
                    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    content = tar.extractfile(member)
                    if content is None:
                        raise authority.AuthorityError("frozen source tree entry has no bytes")
                    destination.write_bytes(content.read())
                    destination.chmod(0o555 if member.mode & 0o111 else 0o444)
        # mkdir(mode=...) is filtered by the authority service's umask. Make
        # every directory explicitly traversable by the worker after extraction.
        directories = sorted((path for path in tree_dir.rglob("*") if path.is_dir()),
                             key=lambda path: len(path.parts), reverse=True)
        for directory in directories:
            directory.chmod(0o555)
        tree_dir.chmod(0o555)
        for item in source_files:
            original = Path(item["path"]).resolve(strict=True)
            try:
                relative = original.relative_to(root)
            except ValueError:
                raise authority.AuthorityError(
                    f"source artifact {item['id']} is outside its pinned Git repository")
            if not any(relative == Path(prefix) or Path(prefix) in relative.parents
                       for prefix in path_allowlist):
                raise authority.AuthorityError(
                    f"source artifact {item['id']} is outside the root-owned source-path allowlist")
            frozen = tree_dir / relative
            if (not frozen.is_file()
                    or authority.sha256_bytes(frozen.read_bytes()) != item["sha256"]):
                raise authority.AuthorityError(f"source artifact {item['id']} differs from frozen source_commit")
    except (OSError, tarfile.TarError, ValueError) as exc:
        if isinstance(exc, authority.AuthorityError):
            raise
        raise authority.AuthorityError(f"cannot safely materialize the frozen source tree: {exc}") from exc
    binding = str(tree_dir) + ":" + str(root)
    if any(char.isspace() or char in ":\\" for value in (str(tree_dir), str(root)) for char in value):
        raise authority.AuthorityError("source bind paths with whitespace, colon, or backslash are unsupported")
    return [binding]


def _snapshot_protocol(program_dir: Path, state_root: Path,
                       protocol_sha256: str, delegation_sha256: str,
                       source_path_allowlist: list[str],
                       deadline: dict[str, Any] | None = None
                       ) -> ProtocolSnapshot:
    """Copy the frozen package and every declared file into protected state.

    The transient unit bind-mounts the verified copies over the original
    absolute artifact paths. The original workspace is never made visible as
    an input source after this point.
    """
    supplied_source = Path(program_dir)
    try:
        source = supplied_source.resolve(strict=True)
    except OSError as exc:
        raise authority.AuthorityError("protocol input directory is unavailable") from exc
    if (supplied_source.is_symlink() or supplied_source.absolute() != source
            or not source.is_dir()):
        raise authority.AuthorityError("protocol directory must be a real directory")
    package_path = source / "program.json"
    marker_path = source / "PROGRAM.sha256"
    if (package_path.is_symlink() or marker_path.is_symlink()
            or not package_path.is_file() or not marker_path.is_file()):
        raise authority.AuthorityError("frozen program and marker must be regular non-symlink files")
    package_bytes = package_path.read_bytes()
    try:
        package = json.loads(package_bytes)
    except json.JSONDecodeError as exc:
        raise authority.AuthorityError("frozen program JSON is invalid") from exc
    if authority.sha256_bytes(package_bytes) != protocol_sha256:
        raise authority.AuthorityError("frozen program differs from delegated protocol digest")
    if deadline is not None:
        _require_snapshot_deadline(deadline)

    snapshot_root = state_root / "snapshots" / protocol_sha256 / delegation_sha256
    snapshot_program = snapshot_root / "program"
    if snapshot_root.exists():
        existing = snapshot_program / "program.json"
        if not existing.is_file() or existing.read_bytes() != package_bytes:
            raise authority.AuthorityError("existing protected snapshot conflicts with this protocol")
    else:
        snapshot_root.mkdir(mode=0o700, parents=True)
        snapshot_program.mkdir(mode=0o700)
        marker_bytes = marker_path.read_bytes()
        if marker_bytes.split() != [protocol_sha256.encode("ascii"), b"program.json"]:
            raise authority.AuthorityError("frozen package marker differs from exact protocol bytes")
        shutil.copyfile(package_path, snapshot_program / "program.json")
        shutil.copyfile(marker_path, snapshot_program / "PROGRAM.sha256")
        (snapshot_program / "program.json").chmod(0o444)
        (snapshot_program / "PROGRAM.sha256").chmod(0o444)
        (snapshot_program / "runs").mkdir(mode=0o711)
        source_runs = source / "runs"
        if source_runs.exists():
            if source_runs.is_symlink() or not source_runs.is_dir():
                raise authority.AuthorityError("frozen run evidence path must be a real directory")
            for run in package.get("runs", []):
                if deadline is not None:
                    _require_snapshot_deadline(deadline)
                run_id = run.get("run_id") if isinstance(run, dict) else None
                if not isinstance(run_id, str) or not run_id or "/" in run_id or run_id in {".", ".."}:
                    raise authority.AuthorityError("frozen protocol has an unsafe run identifier")
                source_run = source_runs / run_id
                if not source_run.exists():
                    continue
                if source_run.is_symlink() or not source_run.is_dir():
                    raise authority.AuthorityError("frozen run evidence contains an unsupported entry")
                for item in source_run.rglob("*"):
                    if deadline is not None:
                        _require_snapshot_deadline(deadline)
                    if item.is_symlink() or not (item.is_file() or item.is_dir()):
                        raise authority.AuthorityError("frozen run evidence contains a symlink or special file")
                destination_run = snapshot_program / "runs" / run_id
                shutil.copytree(source_run, destination_run)
                for item in destination_run.rglob("*"):
                    item.chmod(0o444 if item.is_file() else 0o555)
                destination_run.chmod(0o555)
        (snapshot_program / "runs").chmod(0o711)

    snapshot_program.chmod(0o555)

    readonly_binds: list[str] = []
    artifacts = package.get("artifacts")
    if not isinstance(artifacts, list):
        raise authority.AuthorityError("frozen protocol has no artifact manifest")
    gate_artifacts = [item for item in artifacts
                      if isinstance(item, dict) and item.get("role") == "execution-gate"]
    if (len(gate_artifacts) != 1
            or gate_artifacts[0].get("sha256") is None):
        raise authority.AuthorityError("protocol must pin exactly one execution-gate artifact")
    artifact_root = snapshot_root / "artifacts"
    artifact_root.mkdir(mode=0o700, exist_ok=True)
    # Mount the allowlisted repository subset first. Individual pinned files
    # below it are then restored at their original paths in the unit namespace.
    readonly_binds.extend(_snapshot_source_tree(
        package, snapshot_root, source_path_allowlist, deadline))
    ids: set[str] = set()
    for artifact in artifacts:
        if deadline is not None:
            _require_snapshot_deadline(deadline)
        if not isinstance(artifact, dict) or not {
                "id", "path", "sha256", "role"}.issubset(artifact):
            raise authority.AuthorityError("frozen artifact record is incomplete")
        artifact_id, raw_path = artifact["id"], artifact["path"]
        if not isinstance(artifact_id, str) or not artifact_id or artifact_id in ids:
            raise authority.AuthorityError("frozen artifact IDs are invalid or duplicated")
        ids.add(artifact_id)
        target = Path(raw_path)
        if (not target.is_absolute() or target.is_symlink()
                or target.resolve(strict=False) != target.absolute()
                or not target.is_file()):
            raise authority.AuthorityError(f"frozen artifact {artifact_id} is not a regular absolute file")
        actual = authority.sha256_bytes(target.read_bytes())
        if actual != artifact["sha256"]:
            raise authority.AuthorityError(f"frozen artifact {artifact_id} digest mismatch")
        saved = artifact_root / (authority.sha256_bytes(artifact_id.encode()) + ".blob")
        if not saved.exists():
            shutil.copyfile(target, saved)
            saved.chmod(0o444)
        if authority.sha256_bytes(saved.read_bytes()) != actual:
            raise authority.AuthorityError(f"protected artifact snapshot {artifact_id} changed")
        if any(char.isspace() or char in ":\\" for value in (str(saved), str(target)) for char in value):
            raise authority.AuthorityError("artifact paths with whitespace, colon, or backslash are unsupported")
        readonly_binds.append(str(saved) + ":" + str(target))
    if authority.sha256_bytes((snapshot_program / "program.json").read_bytes()) != authority.sha256_bytes(package_bytes):
        raise authority.AuthorityError("protected protocol snapshot differs from its source bytes")
    if snapshot_program.stat().st_mode & 0o111 != 0o111:
        raise authority.AuthorityError("protected protocol snapshot is not traversable")
    budget = package.get("program_budget")
    if not isinstance(budget, dict) or not isinstance(budget.get("ledger_dir"), str):
        raise authority.AuthorityError("frozen program has no canonical ledger directory")
    source_ledger = Path(budget["ledger_dir"])
    program_id = budget.get("program_id")
    if (not source_ledger.is_absolute() or source_ledger.is_symlink()
            or not isinstance(program_id, str) or not program_id
            or "/" in program_id or program_id in {".", ".."}):
        raise authority.AuthorityError("frozen canonical ledger identity is invalid")
    if (not source_ledger.is_dir()
            or source_ledger.resolve(strict=True) != source_ledger.absolute()):
        raise authority.AuthorityError("canonical process ledger must be an existing real directory")
    protected_ledger = state_root / "canonical-ledgers" / program_id
    protected_ledger.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not protected_ledger.exists():
        protected_ledger.mkdir(mode=0o700, parents=False)
        if source_ledger.exists():
            for entry in source_ledger.iterdir():
                if entry.is_symlink() or not entry.is_file():
                    raise authority.AuthorityError("canonical ledger contains an unsupported file type")
                shutil.copyfile(entry, protected_ledger / entry.name)
    for entry in protected_ledger.iterdir():
        if entry.is_symlink() or not entry.is_file():
            raise authority.AuthorityError("protected canonical ledger contains an unsupported file type")
        entry.chmod(0o600)
    if source_ledger.exists():
        if source_ledger.is_symlink() or not source_ledger.is_dir():
            raise authority.AuthorityError("canonical ledger path must be a real directory")
    if any(char.isspace() for char in str(protected_ledger) + str(source_ledger)):
        raise authority.AuthorityError("canonical ledger paths containing whitespace are unsupported")
    rw_binds = [str(snapshot_program) + ":" + str(source),
                str(protected_ledger) + ":" + str(source_ledger)]
    if any(char.isspace() or char in ":\\" for item in rw_binds
           for value in item.split(":", 1) for char in value):
        raise authority.AuthorityError("protocol or ledger bind paths with whitespace, colon, or backslash are unsupported")
    bind_properties = []
    if readonly_binds:
        bind_properties.append("--property=BindReadOnlyPaths=" + " ".join(readonly_binds))
    bind_properties.append("--property=BindPaths=" + " ".join(rw_binds))
    # The privileged gate may write only this invocation's snapshotted run
    # tree and the protected canonical process ledger mounted at its declared
    # path. It cannot write policy, authority accounting, or another program's
    # snapshots.
    return ProtocolSnapshot(
        snapshot_program_directory=snapshot_program,
        bind_configuration=bind_properties,
        original_ledger_root=source_ledger.parent,
        canonical_ledger_directory=source_ledger,
        protected_ledger_directory=protected_ledger,
        gate_writable_paths=[snapshot_program, protected_ledger, source])


def _terminate_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _systemd_cpu_usec(unit: str) -> int:
    result = subprocess.run([SYSTEMCTL, "show", "--property=CPUUsageNSec", "--value", unit],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=2, check=False)
    if result.returncode != 0:
        raise authority.AuthorityError("systemd worker unit CPU accounting is unavailable")
    try:
        return int(result.stdout.strip()) // 1000
    except ValueError as exc:
        raise authority.AuthorityError("systemd returned an invalid worker CPU counter") from exc


def _systemd_unit_load_and_active(unit: str) -> tuple[str, str]:
    result = subprocess.run(
        [SYSTEMCTL, "show", "--property=LoadState,ActiveState", "--value", unit],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=2, check=False)
    if result.returncode != 0:
        raise authority.AuthorityError("systemd cannot establish prior correction-unit state")
    values = result.stdout.splitlines()
    if len(values) < 2:
        raise authority.AuthorityError("systemd returned incomplete prior correction-unit state")
    load_state, active_state = values[0].strip(), values[1].strip()
    if load_state not in {"loaded", "not-found"}:
        raise authority.AuthorityError("systemd returned an ambiguous prior correction-unit load state")
    return load_state, active_state


def _close_interrupted_activation_attempt(ledger: Path, lock: Path,
                                          delegation: dict[str, Any],
                                          state: authority.LedgerState, *,
                                          cpu_reader: Callable[[], int]) -> authority.LedgerState:
    """Close a stopped attempt conservatively, then permit only reserved remainder."""
    unit = state.activation_attempt_unit
    attempt_id = state.activation_attempt_pending
    start = state.activation_attempt_start_boottime_ns
    if not unit or not attempt_id or start is None:
        raise authority.AuthorityError("interrupted correction attempt has incomplete durable identity")
    load_state, active_state = _systemd_unit_load_and_active(unit)
    if active_state in {"active", "activating", "deactivating", "reloading"}:
        raise authority.AuthorityError("prior correction gate remains active; refusing concurrent recovery")
    if active_state not in {"inactive", "failed"} and load_state != "not-found":
        raise authority.AuthorityError("prior correction gate has an ambiguous systemd state")
    if load_state == "loaded":
        try:
            cpu_seconds = _systemd_cpu_usec(unit) / 1_000_000.0
        except authority.AuthorityError:
            # The fixed attempt cap is the conservative charge when systemd
            # cannot retain its final counter for an inactive transient unit.
            cpu_seconds = state.activation_attempt_cpu_cap
    else:
        # A not-found unit cannot be executing. Since it may have been
        # collected after exit, charge its full sub-reservation rather than
        # assuming that it was never launched.
        cpu_seconds = state.activation_attempt_cpu_cap
    elapsed_seconds = ((time.clock_gettime_ns(time.CLOCK_BOOTTIME) - start) / 1e9)
    elapsed_seconds = min(state.activation_attempt_elapsed_cap, max(0.0, elapsed_seconds))
    cpu_seconds = min(state.activation_attempt_cpu_cap, max(0.0, cpu_seconds))
    authority.finish_correction_activation_attempt(
        ledger, lock, delegation, attempt_id=attempt_id, unit=unit,
        charged_cpu_seconds=cpu_seconds,
        charged_elapsed_seconds=elapsed_seconds,
        outcome="interrupted-conservative-recovery")
    return authority.replay_ledger(ledger, delegation)


def _stop_unit(unit: str) -> None:
    subprocess.run([SYSTEMCTL, "kill", "--kill-whom=all", "--signal=SIGTERM", unit],
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=2, check=False)
    time.sleep(0.25)
    subprocess.run([SYSTEMCTL, "stop", unit], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=3, check=False)


def _unit_id(delegation: dict[str, Any], invocation_id: str) -> str:
    seed = f"{delegation['delegation_id']}\n{invocation_id}".encode()
    return "genetik-research-" + authority.sha256_bytes(seed)[:20] + ".service"


def _authority_events(ledger: Path, delegation: dict[str, Any]) -> tuple[authority.LedgerState, list[dict[str, Any]]]:
    state = authority.replay_ledger(ledger, delegation)
    if not ledger.exists():
        return state, []
    try:
        events = [json.loads(line) for line in ledger.read_bytes().splitlines()]
    except (OSError, json.JSONDecodeError) as exc:
        raise authority.AuthorityError("authority recovery ledger cannot be read") from exc
    return state, events


def _active_successor_directory(delegation: dict[str, Any], state_root: Path,
                                ledger: Path) -> Path | None:
    recovery = delegation.get("recovery")
    if recovery is None:
        return None
    _state, events = _authority_events(ledger, delegation)
    activated = [event for event in events if event.get("event") == "correction_activated"
                 and event.get("correction_id") == recovery["correction_id"]]
    if len(activated) != 1:
        raise authority.AuthorityError("reviewed correction has not been activated by the protected authority")
    event = activated[0]
    destination = state_root / "successors" / delegation["program_id"] / delegation["protocol_sha256"]
    if (event.get("successor_protocol_sha256") != delegation["protocol_sha256"]
            or event.get("successor_program_dir") != str(destination)
            or _protocol_digest(destination) != delegation["protocol_sha256"]):
        raise authority.AuthorityError("protected correction successor package is missing or changed")
    return destination


def _verified_capture_digest(source_protocol_dir: Path, snapshot_protocol_dir: Path,
                             ledger_dir: Path, successor_directory: Path,
                             successor_sha256: str) -> tuple[str, str, str]:
    """Return verified failed-receipt, capture-set, and canonical-ledger identities."""
    predecessor_sha = authority.sha256_bytes((snapshot_protocol_dir / "program.json").read_bytes())
    events = research_execution._read_process_ledger_events(ledger_dir)
    state = json.loads((ledger_dir / "process-budget.json").read_bytes())
    successor_record = ledger_dir / "protocol-successor.json"
    if successor_record.exists():
        activation = json.loads(successor_record.read_bytes())
        successor, config, digest = research_execution.read_frozen_program(
            successor_directory, require_active=False)
        if digest != successor_sha256:
            raise authority.AuthorityError("recovery ledger names a different successor protocol")
        config["ledger_dir"] = ledger_dir
        research_execution._check_smoke_correction_package(
            successor_directory, config, digest, activation, events)
        predecessor_events = events[:activation["event_index"]]
        predecessor_head = activation["predecessor_ledger_head"]
        if not predecessor_events or predecessor_events[-1]["event_sha256"] != predecessor_head:
            raise authority.AuthorityError("interrupted correction lost its exact predecessor ledger prefix")
    else:
        verification = research_execution.verify_program(
            snapshot_protocol_dir, ledger_snapshot=ledger_dir,
            path_remap=(source_protocol_dir, snapshot_protocol_dir))
        if verification.get("status") != "valid":
            raise authority.AuthorityError("predecessor bounded-program receipts and captured outputs are not valid")
        predecessor_events = events
        predecessor_head = events[-1]["event_sha256"] if events else authority.ZERO_HASH
    if (not events or events[-1]["event_sha256"] != state.get("ledger_head")):
        raise authority.AuthorityError("predecessor canonical ledger head does not reconcile")
    completed = [event for event in predecessor_events if event.get("event") == "completed"
                 and event.get("protocol_sha256") == predecessor_sha]
    failures = [event for event in completed if event.get("status") not in {"completed", "success"}]
    if len(failures) != 1:
        raise authority.AuthorityError("recovery requires exactly one verified failed premeasurement receipt")
    capture_rows = []
    for event in completed:
        run_dir = snapshot_protocol_dir / "runs" / event["run_id"]
        receipt = json.loads((run_dir / "receipt.json").read_bytes())
        for name in ("receipt.json", "stdout.bin", "stderr.bin"):
            path = run_dir / name
            capture_rows.append({"run_id": event["run_id"], "kind": name,
                                 "sha256": authority.sha256_bytes(path.read_bytes())})
        for slot, output in sorted(receipt.get("output_slots", {}).items()):
            capture_rows.append({"run_id": event["run_id"], "kind": "output-slot",
                                 "slot": slot, "sha256": output["sha256"]})
    return (failures[0]["receipt_sha256"],
            authority.sha256_bytes(authority.canonical_json(capture_rows)),
            predecessor_head)


def _gate_driver() -> str:
    """Fixed root-owned wrapper: verify prior evidence, then run one new ID."""
    return (
        "import grp,json,os,pathlib,pwd,subprocess,sys; gate,directory,run_id=sys.argv[1:]; "
        "uid=os.environ.get('GENETIK_RESEARCH_WORKER_UID'); "
        "gid=os.environ.get('GENETIK_RESEARCH_WORKER_GID'); "
        "ledger_root=os.environ.get('GENETIK_RESEARCH_PROCESS_LEDGER_ROOT'); "
        "sys.exit(125) if os.environ.get('GENETIK_RESEARCH_AUTHORITY_MODE')!='1' or uid is None or gid is None or ledger_root is None else None; "
        "expected_uid=pwd.getpwnam('genetik-worker').pw_uid; "
        "expected_gid=grp.getgrnam('genetik-worker').gr_gid; "
        "sys.exit(125) if not uid.isdecimal() or not gid.isdecimal() or str(int(uid))!=uid or str(int(gid))!=gid or (int(uid),int(gid))!=(expected_uid,expected_gid) or int(uid)==0 else None; "
        "package=json.loads((pathlib.Path(directory)/'program.json').read_bytes()); "
        "expected_root=str(pathlib.Path(package['program_budget']['ledger_dir']).parent); "
        "sys.exit(125) if not pathlib.Path(ledger_root).is_absolute() or str(pathlib.Path(ledger_root))!=expected_root else None; "
        "base=[sys.executable,'-B',gate]; "
        "verify=subprocess.run(base+['verify-program','--protocol-dir',directory],"
        "stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True); "
        "print(verify.stdout,end=''); print(verify.stderr,file=sys.stderr,end=''); "
        "sys.exit(verify.returncode or 125) if verify.returncode else None; "
        "summary=json.loads(verify.stdout); "
        "sys.exit(125) if summary.get('status')!='valid' else None; "
        "ledger=pathlib.Path(package['program_budget']['ledger_dir'])/'process-events.jsonl'; "
        "events=[json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []; "
        "sys.exit(125) if any(e.get('run_id')==run_id and e.get('event')=='reserved' for e in events) else None; "
        "run=subprocess.run(base+['run-program','--protocol-dir',directory,'--run-id',run_id]); "
        "sys.exit(run.returncode) if run.returncode else None; "
        "check=subprocess.run(base+['verify-program','--protocol-dir',directory]); "
        "sys.exit(check.returncode)"
    )


def _unit_processes(unit: str) -> tuple[str | None, list[int]]:
    state = subprocess.run([SYSTEMCTL, "show", "--property=ActiveState", "--value", unit],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=2, check=False,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
    if state.returncode != 0:
        # A transient unit is garbage-collected after it becomes inactive.
        # Its cgroup directory disappears only after systemd has reaped every
        # process in the unit. Treat an absent unit as stopped only when the
        # corresponding system.slice cgroup is also absent.
        if state.returncode != 4 or "could not be found" not in state.stderr:
            raise authority.AuthorityError("cannot query the interrupted systemd worker unit")
        cgroup = Path("/sys/fs/cgroup/system.slice") / unit
        if cgroup.exists():
            pids: list[int] = []
            for candidate in [cgroup, *cgroup.rglob("*")]:
                if candidate.is_dir():
                    try:
                        pids.extend(int(value) for value in
                                    (candidate / "cgroup.procs").read_text().split())
                    except (OSError, ValueError) as exc:
                        raise authority.AuthorityError(
                            "cannot enumerate a transient unit whose systemd record disappeared") from exc
            return "unknown", sorted(set(pids))
        return "absent", []
    group = subprocess.run([SYSTEMCTL, "show", "--property=ControlGroup", "--value", unit],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=2, check=False,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
    if group.returncode != 0 or not group.stdout.strip().startswith("/"):
        raise authority.AuthorityError("cannot verify the interrupted worker cgroup")
    directory = Path("/sys/fs/cgroup") / group.stdout.strip().lstrip("/")
    if not directory.exists():
        return state.stdout.strip(), []
    pids: list[int] = []
    for candidate in [directory, *directory.rglob("*")]:
        if not candidate.is_dir():
            continue
        procs = candidate / "cgroup.procs"
        try:
            pids.extend(int(value) for value in procs.read_text().split())
        except (OSError, ValueError) as exc:
            raise authority.AuthorityError("cannot enumerate interrupted worker descendants") from exc
    return state.stdout.strip(), sorted(set(pids))


def _recover_interrupted_reservation(ledger: Path, lock: Path,
                                     delegation: dict[str, Any]) -> str | None:
    state = authority.replay_ledger(ledger, delegation)
    if state.pending is None:
        return None
    event = next((json.loads(line) for line in ledger.read_bytes().splitlines()
                  if json.loads(line).get("event") == "invocation_reserved"
                  and json.loads(line).get("invocation_id") == state.pending), None)
    if event is None:
        raise authority.AuthorityError("pending reservation has no durable admission record")
    current_boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    unit = _unit_id(delegation, state.pending)
    if event.get("boot_id") == current_boot:
        before, _ = _unit_processes(unit)
        if before == "unknown":
            raise authority.AuthorityError("interrupted worker cgroup exists without a readable systemd unit")
        if before != "absent":
            _stop_unit(unit)
            after, pids = _unit_processes(unit)
            if after not in {"inactive", "failed", "absent"} or pids:
                raise authority.AuthorityError("interrupted worker descendants remain; reservation stays pending")
    authority.finish_invocation(
        ledger, lock, delegation, invocation_id=state.pending, outcome="interrupted",
        measured_cpu_seconds=None, measured_elapsed_seconds=None)
    return state.pending


def _verified_completed_correction(destination: Path, ledger_dir: Path,
                                   expected_protocol_sha256: str) -> str:
    """Recover a committed gate migration without rerunning its consumed allowance."""
    record_path = ledger_dir / "protocol-successor.json"
    if not record_path.is_file() or record_path.is_symlink():
        raise authority.AuthorityError(
            "interrupted correction has no committed successor; its reservation remains charged and replay is refused")
    try:
        event = json.loads(record_path.read_bytes())
        successor, digest = research_execution._read_frozen_program_unchecked(destination)
        config = research_execution._validate_bounded_program(successor)
        config["ledger_dir"] = ledger_dir
        events = research_execution._read_process_ledger_events(ledger_dir)
        research_execution._check_smoke_correction_package(destination, config, digest, event, events)
    except Exception as exc:
        raise authority.AuthorityError(
            "interrupted correction successor does not pass exact gate replay verification") from exc
    if digest != expected_protocol_sha256:
        raise authority.AuthorityError("interrupted correction committed an unexpected successor")
    return digest


def activate_reviewed_correction(request: dict[str, Any], policy: dict[str, Any], *,
                                 state_root: Path = STATE_ROOT,
                                 cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec) -> dict[str, Any]:
    """Activate only the correction bundle fixed by the protected delegation."""
    fields = {"schema", "operation", "request_id", "delegation_id", "program_id", "correction_id"}
    if not isinstance(request, dict) or set(request) != fields or request.get("schema") != 1 \
            or request.get("operation") != "activate-correction":
        raise authority.AuthorityError("correction activation request has unknown or missing fields")
    if any(not isinstance(request.get(key), str) or not request[key]
           for key in ("request_id", "delegation_id", "program_id", "correction_id")):
        raise authority.AuthorityError("correction activation request identity is incomplete")
    delegation = next((entry for entry in policy["delegations"]
                       if entry["delegation_id"] == request["delegation_id"]), None)
    if delegation is None or delegation["program_id"] != request["program_id"]:
        raise authority.AuthorityError("correction request does not match an installed delegation")
    recovery = delegation.get("recovery")
    if recovery is None or request["correction_id"] != recovery["correction_id"]:
        raise authority.AuthorityError("correction is not explicitly bound by the protected delegation")
    ledger_dir = state_root / "accounting" / delegation["program_id"]
    ledger = ledger_dir / "events.jsonl"
    lock = ledger_dir / "events.lock"
    ledger_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    state, _events = _authority_events(ledger, delegation)
    deadline_remaining = _deadline_remaining(delegation)
    remaining_run_wall = sum(
        float(slot["elapsed_seconds"]) for slot in delegation["run_plan"]
        if slot["invocation_id"] not in state.invocation_ids)
    remaining_activation_wall = float(recovery["activation_elapsed_seconds"])
    if state.activation_pending == recovery["correction_id"]:
        remaining_activation_wall -= state.activation_used_elapsed_seconds
        if state.activation_attempt_pending is not None and state.activation_attempt_start_boottime_ns is not None:
            elapsed_current = max(0.0, (time.clock_gettime_ns(time.CLOCK_BOOTTIME)
                                        - state.activation_attempt_start_boottime_ns) / 1e9)
            remaining_activation_wall -= min(state.activation_attempt_elapsed_cap, elapsed_current)
    if deadline_remaining < (remaining_run_wall + max(0.0, remaining_activation_wall)
                             + TERMINATION_MARGIN_SECONDS):
        raise authority.AuthorityError(
            "absolute delegation deadline cannot accommodate remaining correction and invocation reservations")
    for path_field, digest_field in (
            ("correction_spec_path", "correction_spec_sha256"),
            ("authorization_path", "authorization_sha256"),
            ("review_decision_path", "review_decision_sha256"),
            ("review_events_path", "review_events_sha256")):
        path = Path(recovery[path_field])
        authority.require_protected_file(path)
        if authority.sha256_bytes(path.read_bytes()) != recovery[digest_field]:
            raise authority.AuthorityError(f"protected correction input changed: {path_field}")
    review = json.loads(Path(recovery["review_decision_path"]).read_bytes())
    if (review.get("decision") != "ready" or review.get("inspected") is not True
            or review.get("candidate_protocol_sha256") != delegation["protocol_sha256"]
            or review.get("correction_spec_sha256") != recovery["correction_spec_sha256"]
            or review.get("review_log_sha256") != recovery["review_events_sha256"]):
        raise authority.AuthorityError("independent review does not qualify the exact delegated successor")
    gate_path = Path(delegation["gate_path"])
    authority.require_protected_file(gate_path)
    if authority.sha256_bytes(gate_path.read_bytes()) != delegation["gate_sha256"]:
        raise authority.AuthorityError("installed research gate differs from the protected recovery delegation")

    state, _events = _authority_events(ledger, delegation)
    if state.pending or state.invocations or state.measurement_started or state.activated_correction_ids:
        raise authority.AuthorityError("correction activation is stale, duplicate, or already consuming resources")
    resuming_activation = state.activation_pending == recovery["correction_id"]
    activation_already_started = state.activation_started
    if activation_already_started and not resuming_activation:
        raise authority.AuthorityError("correction activation start has no matching durable reservation")
    activation_started = time.monotonic()
    activation_started_cpu = cpu_reader()
    authority.reserve_correction_activation(
        ledger, lock, delegation, correction_id=recovery["correction_id"],
        expected_head=state.head)
    if activation_already_started:
        authority_activation_head = state.head
    else:
        authority_activation_head = authority.mark_correction_activation_started(
            ledger, lock, delegation, correction_id=recovery["correction_id"])

    predecessor_dir = Path(recovery["predecessor_protocol_dir"])
    successor_source = Path(delegation["protocol_dir"])
    if _protocol_digest(predecessor_dir) != recovery["predecessor_protocol_sha256"]:
        raise authority.AuthorityError("protected correction predecessor protocol digest differs")
    if _protocol_digest(successor_source) != delegation["protocol_sha256"]:
        raise authority.AuthorityError("delegated successor protocol digest differs")
    predecessor_package = json.loads((predecessor_dir / "program.json").read_bytes())
    program_ledger = Path(predecessor_package["program_budget"]["ledger_dir"])
    source_lock_path = program_ledger / "process-budget.lock"
    if not source_lock_path.is_file() or source_lock_path.is_symlink():
        raise authority.AuthorityError("predecessor canonical ledger lock is missing")
    source_lock = source_lock_path.open("rb")
    fcntl.flock(source_lock, fcntl.LOCK_SH)
    started = activation_started
    started_cpu = activation_started_cpu
    destination = state_root / "successors" / delegation["program_id"] / delegation["protocol_sha256"]
    state, _events = _authority_events(ledger, delegation)
    successor_marker = program_ledger / "protocol-successor.json"
    successor_already_committed = activation_already_started and destination.exists() and successor_marker.is_file()
    attempt_id = None
    unit = None
    attempt_cpu_cap = attempt_elapsed_cap = 0.0
    if not successor_already_committed:
        if state.activation_attempt_pending is not None:
            state = _close_interrupted_activation_attempt(
                ledger, lock, delegation, state, cpu_reader=cpu_reader)
        remaining_cpu = state.activation_reserved_cpu_seconds - state.activation_used_cpu_seconds
        remaining_elapsed = state.activation_reserved_elapsed_seconds - state.activation_used_elapsed_seconds
        attempts_left = recovery["activation_attempts"] - state.activation_attempt_count
        if attempts_left <= 0 or remaining_cpu <= 0 or remaining_elapsed <= TERMINATION_MARGIN_SECONDS:
            raise authority.AuthorityError(
                "interrupted correction exhausted its bounded activation retry envelope")
        attempt_cpu_cap = remaining_cpu / attempts_left
        attempt_elapsed_cap = remaining_elapsed / attempts_left
        attempt_id = f"{recovery['correction_id']}-{state.activation_attempt_count + 1}"
        unit = _unit_id(delegation, "correction-" + attempt_id)
        authority.begin_correction_activation_attempt(
            ledger, lock, delegation, correction_id=recovery["correction_id"],
            attempt_id=attempt_id, unit=unit, cpu_cap_seconds=attempt_cpu_cap,
            elapsed_cap_seconds=attempt_elapsed_cap)
    try:
        # Snapshot both protocol generations and all their declared artifacts,
        # then verify receipt/capture bytes from the snapshots against an exact
        # byte-for-byte copy of the historical process ledger.
        predecessor_snapshot = _snapshot_protocol(
            predecessor_dir, state_root, recovery["predecessor_protocol_sha256"],
            authority.sha256_bytes(authority.canonical_json(delegation)),
            delegation["source_path_allowlist"], delegation)
        successor_snapshot = _snapshot_protocol(
            successor_source, state_root, delegation["protocol_sha256"],
            authority.sha256_bytes(authority.canonical_json(delegation)),
            delegation["source_path_allowlist"], delegation)
        if (predecessor_snapshot.canonical_ledger_directory
                != successor_snapshot.canonical_ledger_directory
                or predecessor_snapshot.protected_ledger_directory
                != successor_snapshot.protected_ledger_directory):
            raise authority.AuthorityError("predecessor and successor do not share the canonical ledger identity")
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        receipt_sha, outputs_sha, predecessor_head = _verified_capture_digest(
            predecessor_dir, predecessor_snapshot.snapshot_program_directory,
            predecessor_snapshot.protected_ledger_directory, destination,
            delegation["protocol_sha256"])
        if (receipt_sha != recovery["failed_receipt_sha256"]
                or outputs_sha != recovery["predecessor_outputs_sha256"]
                or predecessor_head != recovery["predecessor_ledger_head"]):
            raise authority.AuthorityError("predecessor receipt, captured outputs, or ledger head differs from review")
        writable_paths = {str(path) for path in (*predecessor_snapshot.gate_writable_paths,
                                                  *successor_snapshot.gate_writable_paths,
                                                  predecessor_snapshot.snapshot_program_directory,
                                                  successor_snapshot.snapshot_program_directory,
                                                  predecessor_snapshot.protected_ledger_directory,
                                                  destination.parent)}
        bind_readonly: set[str] = {"/proc/sys/kernel/random/boot_id"}
        bind_writable: set[str] = set()
        for binding in (*predecessor_snapshot.bind_configuration,
                        *successor_snapshot.bind_configuration):
            if binding.startswith("--property=BindReadOnlyPaths="):
                bind_readonly.update(binding.split("=", 1)[1].split())
            elif binding.startswith("--property=BindPaths="):
                bind_writable.update(binding.split("=", 1)[1].split())
        unit_properties = ["--property=ReadWritePaths=" + " ".join(sorted(writable_paths))]
        if bind_readonly:
            unit_properties.append("--property=BindReadOnlyPaths=" + " ".join(sorted(bind_readonly)))
        if bind_writable:
            unit_properties.append("--property=BindPaths=" + " ".join(sorted(bind_writable)))
        command = [SYSTEMD_RUNNER, "-B", str(gate_path), "continue-premeasurement-correction",
                   "--predecessor-dir", str(predecessor_snapshot.snapshot_program_directory), "--protocol",
                   str(successor_snapshot.snapshot_program_directory / "program.json"), "--destination", str(destination),
                   "--correction-spec", recovery["correction_spec_path"], "--authorization",
                   recovery["authorization_path"], "--review-decision",
                   recovery["review_decision_path"], "--ledger-snapshot",
                   str(predecessor_snapshot.protected_ledger_directory),
                   "--evidence-source-dir", str(predecessor_dir), "--review-log",
                   recovery["review_events_path"]]
        state, _events = _authority_events(ledger, delegation)
        if (activation_already_started and destination.exists()
                and (predecessor_snapshot.protected_ledger_directory / "protocol-successor.json").is_file()):
            # The research gate commits the successor package and ledger under
            # one idempotent operation. If that commit is present, reconcile
            # the last unit charge and finish the authority side without rerun.
            activated = _verified_completed_correction(
                destination, predecessor_snapshot.protected_ledger_directory,
                delegation["protocol_sha256"])
            if state.activation_attempt_pending is not None:
                state = _close_interrupted_activation_attempt(
                    ledger, lock, delegation, state, cpu_reader=cpu_reader)
            activation_cpu = state.activation_used_cpu_seconds
            activation_elapsed = state.activation_used_elapsed_seconds
            authority_activation_head = state.head
        else:
            if attempt_id is None or unit is None:
                raise authority.AuthorityError("correction activation has no reserved transient attempt")
            # Include all snapshot preparation in this attempt's CPU/wall
            # reservation; the gate receives only the remaining per-attempt
            # budget after this handler's work.
            execution = _execute_gate(
                command, cpu_cap=attempt_cpu_cap, elapsed_cap=attempt_elapsed_cap,
                cpu_reader=cpu_reader, state_root=state_root, unit_properties=unit_properties,
                process_ledger_root=predecessor_snapshot.original_ledger_root, unit=unit,
                deadline_boottime_ns=delegation["deadline_boottime_ns"],
                deadline_boot_id=delegation["deadline_boot_id"],
                invocation_start_wall=started, invocation_start_cpu_usec=started_cpu)
            if execution["reason"] is not None or execution["returncode"] != 0:
                authority.finish_correction_activation_attempt(
                    ledger, lock, delegation, attempt_id=attempt_id, unit=unit,
                    charged_cpu_seconds=execution["cpu_seconds"],
                    charged_elapsed_seconds=execution["elapsed_seconds"],
                    outcome=execution["reason"] or f"exit:{execution['returncode']}")
                raise authority.AuthorityError(
                    f"bounded correction activation failed: {execution['reason'] or execution['returncode']}")
            activated = execution["output"].decode("utf-8", errors="replace").strip().splitlines()[-1]
            authority.finish_correction_activation_attempt(
                ledger, lock, delegation, attempt_id=attempt_id, unit=unit,
                charged_cpu_seconds=execution["cpu_seconds"],
                charged_elapsed_seconds=execution["elapsed_seconds"], outcome="success")
            state, _events = _authority_events(ledger, delegation)
            activation_cpu = state.activation_used_cpu_seconds
            activation_elapsed = state.activation_used_elapsed_seconds
            authority_activation_head = state.head
        if activated != delegation["protocol_sha256"]:
            raise authority.AuthorityError("research gate activated an unexpected successor protocol")
        authority.activate_correction(
            ledger, lock, delegation,
            correction_id=recovery["correction_id"],
            predecessor_protocol_sha256=recovery["predecessor_protocol_sha256"],
            successor_protocol_sha256=delegation["protocol_sha256"],
            predecessor_ledger_head=recovery["predecessor_ledger_head"],
            current_protocol_sha256=recovery["predecessor_protocol_sha256"],
            verified_ledger_head=predecessor_head,
            failed_receipt_sha256=receipt_sha,
            predecessor_outputs_sha256=outputs_sha,
            correction_spec_sha256=recovery["correction_spec_sha256"],
            review_events_sha256=recovery["review_events_sha256"],
            authorization_sha256=recovery["authorization_sha256"],
            review_decision_sha256=recovery["review_decision_sha256"],
            expected_authority_head=authority_activation_head,
            successor_program_dir=str(destination),
            activation_cpu_seconds=activation_cpu,
            activation_elapsed_seconds=activation_elapsed)
        return {"schema": 1, "status": "correction_activated",
                "program_id": delegation["program_id"],
                "correction_id": recovery["correction_id"],
                "protocol_sha256": activated,
                "successor_program_dir": str(destination),
                "predecessor_ledger_head": predecessor_head,
                "historical_receipt_sha256": receipt_sha,
                "historical_outputs_sha256": outputs_sha,
                "activation_cpu_seconds": activation_cpu,
                "activation_elapsed_seconds": activation_elapsed,
                "remaining_invocations": len(delegation["run_plan"]),
                "scientific_invocations_started": 0}
    finally:
        source_lock.close()


def _execute_gate(command: list[str], *, cpu_cap: float, elapsed_cap: float,
                  cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec,
                  state_root: Path = STATE_ROOT,
                  output_cap: int = MAX_RESPONSE_BYTES,
                  unit_runner: bool = True,
                  unit_properties: list[str] | None = None,
                  process_ledger_root: Path | None = None,
                  unit: str | None = None,
                  deadline_boottime_ns: int | None = None,
                  deadline_boot_id: str | None = None,
                  invocation_start_wall: float | None = None,
                  invocation_start_cpu_usec: int | None = None) -> dict[str, Any]:
    if not unit_runner:
        raise authority.AuthorityError("direct subprocess execution is test-only and cannot authorize work")
    if not _is_root_authority():
        raise authority.AuthorityError("system research authority must run as root")
    if not command or command[0] != SYSTEMD_RUNNER:
        raise authority.AuthorityError("worker command must use the installed Python interpreter")
    if unit is None or not unit.startswith("genetik-research-") or not unit.endswith(".service"):
        raise authority.AuthorityError("worker unit must be bound to a delegated invocation")
    # The paired quota and runtime ceiling provide an independent conservative
    # upper bound if this authority process itself is interrupted. Live CPU
    # monitoring below terminates earlier at the exact reserved ceiling.
    elapsed_before_worker = (max(0.0, time.monotonic() - invocation_start_wall)
                             if invocation_start_wall is not None else 0.0)
    safe_runtime = max(0.0, (elapsed_cap - elapsed_before_worker) * 0.90)
    deadline_backstop = False
    if deadline_boottime_ns is not None:
        if not deadline_boot_id:
            raise authority.AuthorityError("absolute deadline boot identity is required")
        remaining_to_deadline = _deadline_remaining(
            {"deadline_boot_id": deadline_boot_id,
             "deadline_boottime_ns": deadline_boottime_ns})
        deadline_runtime = remaining_to_deadline - TERMINATION_MARGIN_SECONDS
        deadline_backstop = deadline_runtime < safe_runtime
        safe_runtime = min(safe_runtime, deadline_runtime)
    if safe_runtime <= 0:
        raise authority.AuthorityError("absolute deadline leaves no safe transient-worker runtime")
    # Keep CPU exhaustion ahead of the independent RuntimeMaxSec backstop. A
    # 120% factor means the cgroup can consume the whole CPU reservation by
    # 5/6 of safe_runtime at one fully busy CPU, leaving time for the watchdog
    # to stop the unit and collect its final accounting.
    requested_quota = 120.0 * cpu_cap / safe_runtime
    if requested_quota < 1.0 or requested_quota > 1000.0:
        raise authority.AuthorityError(
            "systemd CPUQuota cannot enforce this CPU reservation within the available runtime")
    quota_percent = requested_quota
    worker_environment = _worker_identity_environment(
        ledger_root=process_ledger_root or (state_root / "process-ledgers"))
    unit_command = [SYSTEMD_RUN, "--system", "--wait", "--pipe", "--unit=" + unit,
                    "--uid=root", "--property=RuntimeMaxSec=" + f"{safe_runtime:.3f}s",
                    "--property=CPUAccounting=yes", "--property=CPUQuota=" + f"{quota_percent:.3f}%",
                    "--property=KillMode=control-group", "--property=TimeoutStopSec=1s",
                    "--property=SendSIGKILL=yes", "--property=NoNewPrivileges=yes",
                    "--property=ProtectSystem=strict", "--property=ProtectHome=tmpfs",
                    "--property=PrivateNetwork=yes", "--property=PrivateTmp=yes",
                    "--property=PrivateDevices=yes", "--property=ProtectKernelTunables=yes",
                    "--property=ProtectKernelModules=yes", "--property=ProtectControlGroups=yes",
                    "--property=RestrictSUIDSGID=yes", "--property=LockPersonality=yes",
                    # The gate's /proc sampler must see the dropped-UID child;
                    # ProcSubset=pid keeps non-process interfaces hidden. The
                    # one boot identity file used by the gate is bound below.
                    "--property=ProcSubset=pid",
                    "--property=RestrictNamespaces=yes",
                    "--property=CapabilityBoundingSet=CAP_CHOWN CAP_DAC_OVERRIDE CAP_DAC_READ_SEARCH CAP_FOWNER CAP_KILL CAP_SETGID CAP_SETUID CAP_SYS_RESOURCE",
                    "--property=RestrictAddressFamilies=AF_UNIX", "--property=TasksMax=512",
                    "--property=WorkingDirectory=" + str(state_root / "snapshots"),
                    *["--setenv=" + key + "=" + value
                      for key, value in worker_environment.items()],
                    "--setenv=GENETIK_RESEARCH_AUTHORITY_MODE=1",
                    *(unit_properties or []),
                    *command]
    started_wall = invocation_start_wall if invocation_start_wall is not None else time.monotonic()
    started_service_cpu = (invocation_start_cpu_usec if invocation_start_cpu_usec is not None
                           else cpu_reader())
    output = bytearray()
    process = subprocess.Popen(unit_command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
                                    "PYTHONHASHSEED": "0"},
                               close_fds=True, start_new_session=True)
    selector = selectors.DefaultSelector()
    assert process.stdout is not None
    os.set_blocking(process.stdout.fileno(), False)
    selector.register(process.stdout, selectors.EVENT_READ)
    reason: str | None = None
    try:
        while process.poll() is None or selector.get_map():
            elapsed = time.monotonic() - started_wall
            if deadline_boottime_ns is not None:
                try:
                    remaining_deadline = _deadline_remaining(
                        {"deadline_boot_id": deadline_boot_id,
                         "deadline_boottime_ns": deadline_boottime_ns})
                except authority.AuthorityError:
                    remaining_deadline = 0.0
                if reason is None and remaining_deadline <= TERMINATION_MARGIN_SECONDS:
                    reason = "absolute_deadline"
                    _stop_unit(unit)
            worker_cpu = _systemd_cpu_usec(unit) / 1_000_000
            service_cpu = max(0, cpu_reader() - started_service_cpu) / 1_000_000
            cpu = worker_cpu + service_cpu
            if reason is None and elapsed >= elapsed_cap:
                reason = "elapsed_limit"
                _stop_unit(unit)
            elif reason is None and cpu >= cpu_cap:
                reason = "cpu_limit"
                _stop_unit(unit)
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
                        _stop_unit(unit)
            if reason is not None and process.poll() is not None:
                # Continue draining until EOF after group termination.
                pass
        returncode = process.wait()
    finally:
        selector.close()
        if process.poll() is None:
            _stop_unit(unit)
            process.wait()
    elapsed = time.monotonic() - started_wall
    if reason is None and elapsed >= safe_runtime - 0.05:
        # RuntimeMaxSec is the independent backstop. Reflect its termination
        # in the receipt instead of misclassifying it as an ordinary failure.
        reason = "absolute_deadline" if deadline_backstop else "elapsed_limit"
    worker_cpu = max(0.0, _systemd_cpu_usec(unit) / 1_000_000)
    service_cpu = max(0, cpu_reader() - started_service_cpu) / 1_000_000
    cpu = worker_cpu + service_cpu
    subprocess.run([SYSTEMCTL, "reset-failed", unit], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=2, check=False)
    return {"returncode": returncode, "reason": reason,
            "elapsed_seconds": elapsed, "cpu_seconds": cpu,
            "worker_cgroup_cpu_seconds": worker_cpu,
            "authority_service_cpu_seconds": service_cpu,
            "output": bytes(output)}


def execute_request(request: dict[str, Any], policy: dict[str, Any], *,
                    state_root: Path = STATE_ROOT,
                    cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec) -> dict[str, Any]:
    if not _is_root_authority():
        raise authority.AuthorityError("installed local authority must run as root")
    delegation, slot = authority.validate_invocation_request(request, policy)
    gate_path = Path(delegation["gate_path"])
    authority.require_protected_file(gate_path)
    if authority.sha256_bytes(gate_path.read_bytes()) != delegation["gate_sha256"]:
        raise authority.AuthorityError("installed research gate digest differs from policy")
    invocation_id = request["invocation_id"]
    ledger_dir = state_root / "accounting" / delegation["program_id"]
    ledger = ledger_dir / "events.jsonl"
    lock = ledger_dir / "events.lock"
    ledger_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    active_successor = _active_successor_directory(delegation, state_root, ledger)
    program_dir = active_successor or Path(delegation["protocol_dir"])
    if _protocol_digest(program_dir) != delegation["protocol_sha256"]:
        raise authority.AuthorityError("frozen program digest differs from protected delegation")
    if not _protocol_contains_run(program_dir, invocation_id):
        raise authority.AuthorityError("requested invocation is not in the frozen protocol plan")
    if _run_id_already_reserved(program_dir, invocation_id):
        raise authority.AuthorityError("protocol run identifier has already been consumed")
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    invocation_start_wall = time.monotonic()
    invocation_start_cpu_usec = cpu_reader()
    interrupted = _recover_interrupted_reservation(ledger, lock, delegation)
    if interrupted is not None:
        prior_slot = next(item for item in delegation["run_plan"]
                          if item["invocation_id"] == interrupted)
        if prior_slot["role"] == "measurement":
            raise authority.AuthorityError(
                "an interrupted measurement is charged and terminates this scientific delegation")
    authority.reserve_invocation(
        ledger, lock, delegation, invocation_id=invocation_id,
        boot_id=boot_id,
        boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
    execution_program_dir = program_dir
    try:
        snapshot = _snapshot_protocol(
            execution_program_dir, state_root, delegation["protocol_sha256"],
            authority.sha256_bytes(authority.canonical_json(delegation)),
            delegation["source_path_allowlist"], delegation)
    except Exception:
        # A failed protected snapshot is still a consumed attempt. If even
        # writing its terminal event fails, the pending reservation blocks
        # every subsequent admission and restart recovery remains fail-closed.
        measured_cpu = max(0, cpu_reader() - invocation_start_cpu_usec) / 1_000_000
        measured_elapsed = time.monotonic() - invocation_start_wall
        authority.finish_invocation(
            ledger, lock, delegation, invocation_id=invocation_id,
            outcome="input_snapshot_failed", measured_cpu_seconds=measured_cpu,
            measured_elapsed_seconds=measured_elapsed)
        raise
    package = json.loads((snapshot.snapshot_program_directory / "program.json").read_bytes())
    gate_artifact = next(item for item in package["artifacts"]
                         if item["role"] == "execution-gate")
    if gate_artifact["sha256"] != delegation["gate_sha256"]:
        raise authority.AuthorityError("installed gate identity differs from the frozen execution-gate artifact")
    preparation_elapsed = time.monotonic() - invocation_start_wall
    preparation_cpu = max(0, cpu_reader() - invocation_start_cpu_usec) / 1_000_000
    deadline_remaining = _deadline_remaining(delegation)
    if (preparation_elapsed >= float(slot["elapsed_seconds"])
            or preparation_cpu >= float(slot["cpu_seconds"])
            or deadline_remaining <= TERMINATION_MARGIN_SECONDS):
        # The slot is already durably charged. Do not start a child after
        # snapshot preparation consumed its complete invocation allowance.
        authority.finish_invocation(
            ledger, lock, delegation, invocation_id=invocation_id,
            outcome="preparation_limit", measured_cpu_seconds=preparation_cpu,
            measured_elapsed_seconds=preparation_elapsed)
        raise authority.AuthorityError("protected input preparation exhausted the invocation allowance")

    driver = _gate_driver()
    command = [SYSTEMD_RUNNER, "-B", "-c", driver, str(gate_path),
               str(execution_program_dir), invocation_id]
    bind_args = list(snapshot.bind_configuration)
    read_only_bind = next((index for index, item in enumerate(bind_args)
                           if item.startswith("--property=BindReadOnlyPaths=")), None)
    boot_identity_bind = "/proc/sys/kernel/random/boot_id"
    if read_only_bind is None:
        bind_args.append("--property=BindReadOnlyPaths=" + boot_identity_bind)
    else:
        bind_args[read_only_bind] += " " + boot_identity_bind
    try:
        result = _execute_gate(command, cpu_cap=float(slot["cpu_seconds"]),
                               elapsed_cap=float(slot["elapsed_seconds"]),
                               cpu_reader=cpu_reader, state_root=state_root,
                               unit_properties=["--property=ReadWritePaths=" + " ".join(
                                   str(path) for path in snapshot.gate_writable_paths), *bind_args],
                               process_ledger_root=snapshot.original_ledger_root,
                               unit=_unit_id(delegation, invocation_id),
                               deadline_boottime_ns=delegation["deadline_boottime_ns"],
                               deadline_boot_id=delegation["deadline_boot_id"],
                               invocation_start_wall=invocation_start_wall,
                               invocation_start_cpu_usec=invocation_start_cpu_usec)
    except Exception:
        # Failure to start the fixed gate is still a consumed attempt. Close
        # with the full reservation rather than refunding it or leaving a
        # misleading uncharged pending entry.
        authority.finish_invocation(
            ledger, lock, delegation, invocation_id=invocation_id,
            outcome="gate_start_failed", measured_cpu_seconds=None,
            measured_elapsed_seconds=None)
        raise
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
            "worker_cgroup_cpu_seconds": result["worker_cgroup_cpu_seconds"],
            "authority_service_cpu_seconds": result["authority_service_cpu_seconds"],
            "elapsed_seconds": result["elapsed_seconds"],
            "output_sha256": authority.sha256_bytes(result["output"]),
            "output": result["output"].decode("utf-8", errors="replace")}


def serve_connection(connection: socket.socket, *, policy_path: Path = POLICY_PATH,
                     state_root: Path = STATE_ROOT,
                     cpu_reader: Callable[[], int] = _read_cgroup_cpu_usec) -> dict[str, Any]:
    policy = authority.load_protected_policy(policy_path)
    peer = authority.require_peer_uid(connection, policy)
    request_bytes = _read_frame(connection)
    connection.settimeout(None)
    try:
        request = json.loads(request_bytes)
    except json.JSONDecodeError as exc:
        raise authority.AuthorityError(f"invalid request JSON: {exc}") from exc
    if isinstance(request, dict) and request.get("operation") == "activate-correction":
        response = activate_reviewed_correction(request, policy, state_root=state_root,
                                                cpu_reader=cpu_reader)
    else:
        response = execute_request(request, policy, state_root=state_root,
                                   cpu_reader=cpu_reader)
    response["peer"] = {"pid": peer[0], "uid": peer[1], "gid": peer[2]}
    return response


def main(argv: list[str] | None = None) -> int:
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--qualification-policy", type=Path)
        parser.add_argument("--qualification-state-root", type=Path)
        args = parser.parse_args(argv)
        if (args.qualification_policy is None) != (args.qualification_state_root is None):
            raise authority.AuthorityError("qualification policy and state paths must be provided together")
        policy_path, state_root = POLICY_PATH, STATE_ROOT
        if args.qualification_policy is not None:
            policy_path = args.qualification_policy
            state_root = args.qualification_state_root
            if os.geteuid() != 0:
                raise authority.AuthorityError("disposable qualification service must run as root")
            expected_parent = policy_path.parent.resolve(strict=True)
            state_parent = state_root.parent.resolve(strict=True)
            if (not str(expected_parent).startswith("/run/genetik-authority-qualification-")
                    or expected_parent != state_parent
                    or policy_path.resolve(strict=True) != policy_path
                    or state_root.resolve(strict=True) != state_root
                    or policy_path.stat().st_uid != 0
                    or policy_path.stat().st_mode & 0o077
                    or state_root.stat().st_uid != 0
                    or state_root.stat().st_mode & 0o077):
                raise authority.AuthorityError("disposable qualification paths are not isolated root-owned state")
        expected_pid = int(os.environ.get("LISTEN_PID", "0"))
        descriptor_count = int(os.environ.get("LISTEN_FDS", "0"))
        if expected_pid != os.getpid() or descriptor_count != 1:
            raise authority.AuthorityError("service must be started by its installed systemd socket")
        listener = socket.socket(fileno=os.dup(3))
        listener.settimeout(10)
        connection, _peer_address = listener.accept()
        listener.close()
        connection.settimeout(10)
        with connection:
            try:
                response = serve_connection(connection, policy_path=policy_path,
                                            state_root=state_root)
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
