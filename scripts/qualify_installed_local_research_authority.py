#!/usr/bin/env python3
"""Kernel-level disposable identity/cgroup checks for a local installation.

This command intentionally does not create a research policy or run a program.
It qualifies systemd identity separation, cgroup accounting, elapsed stopping,
and descendant cleanup. The Python fixture suite separately covers policy and
ledger state transitions; neither substitutes for the other.
"""

from __future__ import annotations

import json
import os
import pwd
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


SYSTEMD_RUN = "/usr/bin/systemd-run"
SYSTEMCTL = "/usr/bin/systemctl"
CGROUP_ROOT = Path("/sys/fs/cgroup")


def run(argv: list[str], *, timeout: float = 10, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=timeout, check=False)
    if check and result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {argv[0]}: {result.stderr.strip()}")
    return result


def show(unit: str, property_name: str) -> str:
    return run([SYSTEMCTL, "show", "--property=" + property_name, "--value", unit]).stdout.strip()


def cgroup_pids(control_group: str) -> list[int]:
    directory = CGROUP_ROOT / control_group.lstrip("/")
    if not directory.exists():
        return []
    found: list[int] = []
    for item in [directory, *directory.rglob("*")]:
        if item.is_dir():
            try:
                found.extend(int(pid) for pid in (item / "cgroup.procs").read_text().split())
            except FileNotFoundError:
                continue
    return sorted(set(found))


def main() -> int:
    if os.geteuid() != 0:
        print("run as root after installation; this command creates and removes disposable systemd units",
              file=sys.stderr)
        return 2
    if not Path("/sys/fs/cgroup/cgroup.controllers").is_file() or "cpu" not in Path(
            "/sys/fs/cgroup/cgroup.controllers").read_text().split():
        print("unified cgroup CPU accounting is unavailable", file=sys.stderr)
        return 1
    worker = pwd.getpwnam("genetik-worker")
    nonce = uuid.uuid4().hex[:12]
    base = "genetik-authority-qualification-" + nonce
    temp = Path(tempfile.mkdtemp(prefix="genetik-authority-qualify-", dir="/run"))
    probe = temp / "probe.py"
    info_path = temp / "probe.json"
    child_path = temp / "child.pid"
    probe.write_text(
        "import json,os,subprocess,sys,time\n"
        "info=json.loads(sys.argv[1])\n"
        "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(20)'],start_new_session=True)\n"
        "open(info['child'],'w').write(str(child.pid))\n"
        "open(info['identity'],'w').write(json.dumps({'uid':os.getuid(),'gid':os.getgid(),'cgroup':open('/proc/self/cgroup').read()}))\n"
        "time.sleep(20)\n")
    identity_path = temp / "identity.json"
    probe_args = json.dumps({"child": str(child_path), "identity": str(identity_path)})
    os.chown(temp, worker.pw_uid, worker.pw_gid)
    temp.chmod(0o700)
    unit = base + ".service"
    started = False
    try:
        props = ["--property=CPUAccounting=yes", "--property=CPUQuota=50%",
                 "--property=KillMode=control-group", "--property=RuntimeMaxSec=3s",
                 "--property=TimeoutStopSec=1s", "--property=SendSIGKILL=yes",
                 "--property=NoNewPrivileges=yes", "--property=ProtectSystem=strict",
                 "--property=ProtectHome=yes", "--property=PrivateNetwork=yes",
                 "--property=ReadWritePaths=" + str(temp), "--property=TasksMax=32"]
        run([SYSTEMD_RUN, "--system", "--no-block", "--unit=" + unit, "--uid=genetik-worker",
             *props, "/usr/bin/python3", "-B", str(probe), probe_args])
        started = True
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not identity_path.exists():
            time.sleep(0.02)
        if not identity_path.is_file() or not child_path.is_file():
            raise RuntimeError("worker fixture did not create its identity and descendant records")
        identity = json.loads(identity_path.read_bytes())
        if identity["uid"] != worker.pw_uid or identity["gid"] != worker.pw_gid:
            raise RuntimeError("worker process did not run under the dedicated worker identity")
        control_group = show(unit, "ControlGroup")
        if not control_group.startswith("/"):
            raise RuntimeError("systemd did not expose a worker cgroup")
        child_pid = int(child_path.read_text())
        run([SYSTEMCTL, "stop", unit])
        started = False
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and (Path(f"/proc/{child_pid}").exists()
                                                or cgroup_pids(control_group)):
            time.sleep(0.02)
        if Path(f"/proc/{child_pid}").exists() or cgroup_pids(control_group):
            raise RuntimeError("systemd did not clean up every worker descendant")
        unit_cpu_ns = int(show(unit, "CPUUsageNSec") or "0")
        if unit_cpu_ns <= 0:
            raise RuntimeError("systemd worker cgroup CPU accounting did not record usage")

        timeout_unit = base + "-timeout.service"
        result = run([SYSTEMD_RUN, "--system", "--wait", "--unit=" + timeout_unit,
                      "--uid=genetik-worker", "--property=RuntimeMaxSec=0.3s",
                      "--property=KillMode=control-group", "--property=TimeoutStopSec=1s",
                      "--property=SendSIGKILL=yes", "/usr/bin/sleep", "10"],
                     timeout=5, check=False)
        state = show(timeout_unit, "ActiveState")
        if result.returncode == 0 or state not in {"failed", "inactive"}:
            raise RuntimeError("systemd elapsed limit did not terminate the disposable worker")
        print(json.dumps({"status": "passed", "worker_uid": worker.pw_uid,
                          "worker_gid": worker.pw_gid, "worker_cgroup": control_group,
                          "worker_cpu_usage_ns": unit_cpu_ns,
                          "descendants_cleaned": True, "elapsed_limit": "passed",
                          "scientific_invocations": 0}, sort_keys=True))
        return 0
    finally:
        if started:
            subprocess.run([SYSTEMCTL, "stop", unit], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=3, check=False)
        shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"installed authority qualification failed: {type(error).__name__}: {error}",
              file=sys.stderr)
        raise SystemExit(1)
