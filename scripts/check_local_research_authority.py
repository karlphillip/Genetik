#!/usr/bin/env python3
"""Read-only health check for the installed local authority socket."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
from pathlib import Path


SOCKET = Path("/run/genetik-research-authority.sock")


def main() -> int:
    for unit in ("genetik-research-authority.socket",):
        result = subprocess.run(["/usr/bin/systemctl", "is-active", "--quiet", unit],
                                stdin=subprocess.DEVNULL, check=False)
        if result.returncode:
            print(f"inactive: {unit}", file=sys.stderr)
            return 1
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(10)
            connection.connect(str(SOCKET))
            connection.sendall(b'{"schema":0}\n')
            response = bytearray()
            while len(response) <= 64 * 1024:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                response.extend(chunk)
                if b"\n" in chunk:
                    break
        value = json.loads(bytes(response).split(b"\n", 1)[0])
        if value.get("status") != "refused":
            print("health probe was not refused as an invalid request", file=sys.stderr)
            return 1
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"authority socket health probe failed: {error}", file=sys.stderr)
        return 1
    print("authority socket is active and rejects the invalid non-authorizing probe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
