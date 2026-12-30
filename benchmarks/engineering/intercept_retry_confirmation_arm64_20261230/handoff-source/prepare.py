"""Stage the pinned worker and adapt the panel dimensions. Does not launch any fits."""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

from retry_schedule import HERE, PANEL

DIGEST = "e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62"
PREVIOUS = "a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d"
PRIOR = "85929b1462a06215cb1f2e31bd644da81e1d594d458a26636c550ca73e524b42"
FILES = [
    "build.sh",
    "rescue.hpp",
    "selector_test.cpp",
    "worker.patch",
    "instrument.py",
    "algebra.py",
    "witness.py",
    "run_training.py",
    "score.py",
    "analyze.py",
    "contracts.py",
    "audit_results.py",
    "tests.py",
    "verify_binary64.py",
    "disposable_schedule.py",
]
EDITS = {
    "build.sh": [
        ('repo=$(git -C "$d" rev-parse', "repo=$(git rev-parse"),
        ('git -C "$d" show', 'git -C "$repo" show', 2),
    ],
    "run_training.py": [
        (PREVIOUS, DIGEST),
        ("18 if args.disposable else 256", "18 if args.disposable else 768"),
        ("TRAIN_CPU_LIMIT = 600.0", "TRAIN_CPU_LIMIT = 900.0"),
        ("TRAIN_ELAPSED_LIMIT = 900.0", "TRAIN_ELAPSED_LIMIT = 1350.0"),
        ("len(prior) != 769", "len(prior) != 1025"),
        ("expected 769 prior", "expected 1025 prior"),
    ],
    "score.py": [
        (PREVIOUS, DIGEST),
        ("POST_CPU_LIMIT = 180.0", "POST_CPU_LIMIT = 360.0"),
        ("POST_ELAPSED_LIMIT = 360.0", "POST_ELAPSED_LIMIT = 540.0"),
        ("ANALYSIS_CPU_RESERVE = 60.0", "ANALYSIS_CPU_RESERVE = 150.0"),
        ("ANALYSIS_ELAPSED_RESERVE = 60.0", "ANALYSIS_ELAPSED_RESERVE = 210.0"),
    ],
    "analyze.py": [
        ("18 if args.disposable else 256", "18 if args.disposable else 768"),
        ("seed=139900", "seed=140900"),
    ],
    "audit_results.py": [
        (PREVIOUS, DIGEST),
        ("== 768", "== 2304", 2),
        ("== 256", "== 768", 4),
        ("== 1024", "== 3072"),
        ("{family: 32 for", "{family: 96 for"),
        ("(24 if grid else 8)", "(72 if grid else 24)"),
    ],
}


def prepare(stage):
    subprocess.run(
        [sys.executable, "-B", HERE / "retry_schedule.py", stage], check=True
    )
    for name, expected in {
        "schedule.json": DIGEST,
        "prior_training_hashes.txt": PRIOR,
        "exclusions.json": "aa80dbbdf7051366a8a074d4475c2ed3c9612ad2dbcc9407cd387665c28ec212",
    }.items():
        if hashlib.sha256((stage / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"{name} digest mismatch")
    for name in FILES:
        source = subprocess.check_output(
            ["git", "cat-file", "blob", PANEL + name], cwd=HERE
        ).decode()
        for old, new, *number in EDITS.get(name, []):
            if source.count(old) != (number[0] if number else 1):
                raise ValueError(f"unexpected {name} field {old!r}")
            source = source.replace(old, new)
        if name == "analyze.py":
            # Remove the exploratory decision block. Keep all descriptive statistics.
            i = source.index('        "decision": {')
            j = source.index('        "training_measurement"', i)
            source = (
                source[:i]
                + '        "decision": "See decision.py output",\n'
                + source[j:]
            )
        (stage / name).write_text(source)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", type=Path)
    prepare(cli.parse_args().stage.resolve())
