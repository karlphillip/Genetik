#!/usr/bin/env python3
"""Submit one fixed invocation or protected correction activation request."""

from __future__ import annotations

import json
import argparse
import socket
import sys
from pathlib import Path
from typing import Any


SOCKET_PATH = Path("/run/genetik-research-authority.sock")
MAX_REQUEST_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def submit(request_path: Path, *, socket_path: Path = SOCKET_PATH,
           request_bytes: bytes | None = None) -> dict[str, Any]:
    # ``-`` lets callers deliver a non-sensitive request over stdin when
    # cross-identity temporary-directory traversal is intentionally denied.
    if request_bytes is None:
        request_bytes = (sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
                         if str(request_path) == "-" else request_path.read_bytes())
    if len(request_bytes) > MAX_REQUEST_BYTES:
        raise ValueError("request exceeds the 64 KiB local protocol limit")
    request = json.loads(request_bytes)
    if not isinstance(request, dict):
        raise ValueError("request must be a JSON object")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(3600)
        connection.connect(str(socket_path))
        connection.sendall(_canonical_json(request) + b"\n")
        response = bytearray()
        while len(response) <= MAX_RESPONSE_BYTES:
            chunk = connection.recv(min(65536, MAX_RESPONSE_BYTES + 1 - len(response)))
            if not chunk:
                break
            response.extend(chunk)
            if b"\n" in chunk:
                break
    if len(response) > MAX_RESPONSE_BYTES:
        raise ValueError("authority response exceeded the 1 MiB protocol limit")
    line = bytes(response).split(b"\n", 1)[0]
    result = json.loads(line)
    if not isinstance(result, dict):
        raise ValueError("authority returned a non-object response")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="JSON request file, or - to read the request from stdin")
    parser.add_argument("--socket", type=Path, default=SOCKET_PATH,
                        help="authority socket (normally the installed fixed socket)")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        request_bytes = (sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
                         if str(args.request) == "-" else args.request.read_bytes())
        request = json.loads(request_bytes)
        if not isinstance(request, dict):
            raise ValueError("request must be a JSON object")
        result = submit(args.request, socket_path=args.socket, request_bytes=request_bytes)
    except (OSError, ValueError, json.JSONDecodeError, socket.timeout) as error:
        print(f"local research request failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    successful = (result.get("status") == "correction_activated"
                  if request.get("operation") == "activate-correction"
                  else result.get("outcome") == "completed")
    return 0 if successful else 1


if __name__ == "__main__":
    raise SystemExit(main())
