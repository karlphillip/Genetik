#!/usr/bin/env python3
"""Verify research manifests from committed Git blobs, independent of local output."""

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], timeout=120)


def commit(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def manifests(repo, rev):
    paths = git(repo, "ls-tree", "-r", "--name-only", "-z", rev, "--", "research")
    return {p for p in paths.decode().split("\0") if p.endswith("/EVIDENCE.SHA256")}


def entries(name, data):
    lines = data.decode().splitlines()
    if not lines:
        raise ValueError(f"{name}: empty manifest")
    parsed = {}
    # A repository-relative Genetik manifest includes research/... entries.
    root = PurePosixPath(name).parent
    if any(line[66:].startswith("research/") for line in lines):
        root = PurePosixPath(".")
    for number, line in enumerate(lines, 1):
        if not re.fullmatch(r"[a-f0-9]{64}  [^\x00-\x1f\\]+", line):
            raise ValueError(f"{name}:{number}: malformed SHA256 entry")
        raw = line[66:].removeprefix("./")
        path = PurePosixPath(raw)
        if path.is_absolute() or ".." in path.parts or str(path) != raw or not path.name:
            raise ValueError(f"{name}:{number}: unsafe path {raw!r}")
        key = str(root / path)
        if key in parsed:
            raise ValueError(f"{name}:{number}: duplicate {key}")
        parsed[key] = line[:64]
    return parsed


def files(repo, rev):
    result = {}
    for item in git(repo, "ls-tree", "-rz", rev).split(b"\0"):
        if item:
            meta, path = item.split(b"\t", 1)
            mode, _, oid = meta.split()
            if mode in {b"100644", b"100755"}:
                result[path.decode()] = oid
    return result


def compare(repo, rev, name, changed=None):
    tree = files(repo, rev)
    if name not in tree:
        raise ValueError(f"{name}: missing or non-regular manifest")
    expected = entries(name, git(repo, "cat-file", "blob", tree[name].decode()))
    errors = []
    count = 0
    with subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as stream:
        for path, digest in expected.items():
            if changed is not None and path not in changed:
                continue
            count += 1
            if path not in tree:
                errors.append(f"{name}: missing or non-regular file {path}")
                continue
            stream.stdin.write(tree[path] + b"\n")
            stream.stdin.flush()
            header = stream.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError(f"unreadable blob for {path}")
            remaining = int(header[2])
            actual = hashlib.sha256()
            while remaining:
                chunk = stream.stdout.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError(f"short blob for {path}")
                actual.update(chunk)
                remaining -= len(chunk)
            if stream.stdout.read(1) != b"\n" or actual.hexdigest() != digest:
                errors.append(f"{name}: SHA256 mismatch {path}")
        stream.stdin.close()
        if stream.wait() != 0:
            raise ValueError("git cat-file failed")
    return count, errors


def verify(repo, head="HEAD", base=None, manifest=None):
    head = commit(repo, head)
    names = manifests(repo, head)
    errors = []
    changed = None
    if manifest:
        if manifest not in names:
            raise ValueError(f"manifest not tracked at {head}: {manifest}")
        names = {manifest}
    elif base:
        base = commit(repo, base)
        changed = set(git(repo, "diff", "--no-renames", "--name-only", "-z", base, head).decode().split("\0"))
        errors.extend(f"removed manifest {name}" for name in sorted(manifests(repo, base) - names))
    elif git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise ValueError("historical verification needs full Git history")
    total = 0
    for name in sorted(names):
        rev, subset = head, None
        if changed is not None and name not in changed:
            # Changes to archived payloads must not slip past a stale manifest.
            # Shared code outside the archive may legitimately evolve.
            subset = {p for p in changed if p.startswith(name.rsplit("/", 1)[0] + "/")}
            if not subset:
                continue
        if not base and not manifest:
            rev = git(repo, "log", "-1", "--format=%H", head, "--", name).decode().strip()
        count, findings = compare(repo, rev, name, subset)
        total += count
        errors.extend(findings)
    return total, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", default="HEAD")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--base", help="check the proposed changes against this base")
    mode.add_argument("--manifest", help="check one manifest at head, without historical lookup")
    args = parser.parse_args()
    try:
        count, issues = verify(Path.cwd(), args.head, args.base, args.manifest)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(f"{count} entries checked, {len(issues)} issues")
    for issue in issues:
        print(issue, file=sys.stderr)
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
