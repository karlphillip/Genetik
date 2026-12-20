"""Shared, explicit runtime path and framework seed contracts."""
from __future__ import annotations

from pathlib import Path


def configured_path(raw: str, name: str) -> Path:
    """Validate an absolute runtime path without resolving executable links.

    Python virtual environments rely on launching through ``venv/bin/python``;
    resolving that symlink to the system interpreter loses the environment.
    """
    if not isinstance(raw, str) or not raw:
        raise ValueError(f"{name} must be a nonempty path")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ValueError(f"{name} must be absolute")
    if not path.exists():
        raise ValueError(f"{name} does not exist: {path}")
    return path.absolute()


def framework_seed(protocol_seed: int) -> int:
    """Map the protocol's nonnegative 64-bit seed into NumPy's seed domain."""
    if isinstance(protocol_seed, bool) or not isinstance(protocol_seed, int) or protocol_seed < 0:
        raise ValueError("protocol seed must be a nonnegative integer")
    return protocol_seed % (2**32)
