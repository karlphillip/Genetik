#!/usr/bin/env python3
"""Durable, deadline-bound snapshots of complete PySR Hall-of-Fame CSVs."""
from __future__ import annotations

import ast
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".tmp-{os.getpid()}-{time.monotonic_ns()}")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temp, path)
    fsync_dir(path.parent)


def _validate_expr(source: str) -> None:
    root = ast.parse(source.replace("^", "**"), mode="eval")

    def visit(node: ast.AST) -> None:
        if isinstance(node, ast.Expression):
            visit(node.body)
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if not math.isfinite(float(node.value)):
                raise ValueError("nonfinite literal")
        elif isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
            return
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            visit(node.operand)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            visit(node.left)
            visit(node.right)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin" and len(node.args) == 1 and not node.keywords:
            visit(node.args[0])
        else:
            raise ValueError(f"unsupported or incomplete equation: {ast.dump(node)}")


def parse_complete_hof(payload: bytes) -> list[dict]:
    """Accept only a whole, strict CSV with complete finite candidate rows."""
    text = payload.decode("utf-8", errors="strict")
    rows = list(csv.DictReader(io.StringIO(text, newline=""), strict=True))
    if not rows:
        raise ValueError("Hall of Fame has no complete candidate rows")
    if set(rows[0]) != {"Complexity", "Loss", "Equation"}:
        raise ValueError("Hall-of-Fame schema mismatch")
    result = []
    for row in rows:
        if set(row) != {"Complexity", "Loss", "Equation"} or None in row:
            raise ValueError("partial or malformed Hall-of-Fame row")
        complexity = int(row["Complexity"])
        loss = float(row["Loss"])
        equation = row["Equation"]
        if complexity < 1 or not math.isfinite(loss) or loss < 0 or not equation:
            raise ValueError("incomplete or nonfinite Hall-of-Fame candidate")
        _validate_expr(equation)
        result.append({"complexity": complexity, "loss": loss, "equation": equation})
    return result


def _writable_open_by_group(path: Path, pgrp: int) -> bool:
    """Avoid snapshots while a PySR/Julia process has the source open for write."""
    try:
        target = path.stat()
    except OSError:
        return False
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry / "stat").read_text().split(")", 1)[1].split()
            if int(fields[2]) != pgrp:
                continue
            for fd in (entry / "fd").iterdir():
                try:
                    st = fd.stat()
                    if st.st_dev != target.st_dev or st.st_ino != target.st_ino:
                        continue
                    info = (entry / "fdinfo" / fd.name).read_text()
                    flag_line = next(line for line in info.splitlines() if line.startswith("flags:"))
                    flags = int(flag_line.split()[1], 8)
                    if flags & os.O_ACCMODE in (os.O_WRONLY, os.O_RDWR):
                        return True
                except (OSError, StopIteration, ValueError, IndexError):
                    continue
        except (OSError, ValueError, IndexError):
            continue
    return False


class DurableHofCapture:
    def __init__(self, source: Path, destination: Path, run_id: str,
                 started_monotonic_ns: int, deadline_seconds: float = 120.0,
                 settle_seconds: float = 0.2):
        self.source = source
        self.destination = destination
        self.run_id = run_id
        self.started_ns = started_monotonic_ns
        self.deadline_ns = started_monotonic_ns + int(deadline_seconds * 1_000_000_000)
        self.settle_ns = int(settle_seconds * 1_000_000_000)
        self.last_signature = None
        self.stable_since_ns = None
        self.captured_hashes: set[str] = set()
        self.destination.mkdir(parents=True, exist_ok=True)

    def capture_once(self, now_ns: int | None = None, pgrp: int | None = None) -> bool:
        now_ns = time.monotonic_ns() if now_ns is None else now_ns
        if now_ns > self.deadline_ns:
            return False
        try:
            st = self.source.stat()
            signature = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
            if signature != self.last_signature:
                self.last_signature = signature
                self.stable_since_ns = now_ns
                return False
            if self.stable_since_ns is None or now_ns - self.stable_since_ns < self.settle_ns:
                return False
            if pgrp is not None and _writable_open_by_group(self.source, pgrp):
                return False
            payload = self.source.read_bytes()
            # Re-stat after reading so a concurrent truncate/replace is not accepted.
            after = self.source.stat()
            after_signature = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            if after_signature != signature or len(payload) != st.st_size:
                self.last_signature = None
                self.stable_since_ns = None
                return False
            candidates = parse_complete_hof(payload)
            digest = sha256(payload)
            if digest in self.captured_hashes:
                return False
            snapshot = self.destination / f"hall-of-fame-{digest}.csv"
            atomic_bytes(snapshot, payload)
            durable_at_ns = time.monotonic_ns()
            if durable_at_ns > self.deadline_ns:
                # The durable copy itself missed the deadline; retain it only as
                # a late diagnostic, never as a qualified candidate.
                snapshot.unlink(missing_ok=True)
                fsync_dir(self.destination)
                return False
            record = {
                "schema": 1,
                "run_id": self.run_id,
                "source": str(self.source.resolve()),
                "artifact": snapshot.name,
                "sha256": digest,
                "bytes": len(payload),
                "candidate_count": len(candidates),
                "supervisor_started_monotonic_ns": self.started_ns,
                "supervisor_deadline_monotonic_ns": self.deadline_ns,
                "durable_recorded_monotonic_ns": durable_at_ns,
                "deadline_eligible": durable_at_ns <= self.deadline_ns,
            }
            index = self.destination / "captures.jsonl"
            fd = os.open(index, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, canonical(record) + b"\n")
                os.fsync(fd)
            finally:
                os.close(fd)
            fsync_dir(self.destination)
            self.captured_hashes.add(digest)
            atomic_bytes(self.destination / "latest.json", canonical(record) + b"\n")
            return True
        except (OSError, UnicodeError, csv.Error, ValueError, TypeError):
            return False

