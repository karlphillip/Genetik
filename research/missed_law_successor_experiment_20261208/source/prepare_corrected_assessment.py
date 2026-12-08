#!/usr/bin/env python3
"""Write and validate a unique assessment fixture disjoint from training."""
import argparse
import csv
import hashlib
import math
from pathlib import Path


def row(index):
    # A separate 1009-point lattice avoids the 521-period aliasing in the
    # historical generator while retaining its same deterministic target law.
    x = [(((index * (j + 3) + 19 * j) % 1009) - 504) / 97.0 for j in range(5)]
    y = 0.37 * x[0] - 0.23 * x[1] * x[2] + math.sin(x[3]) + 0.11 * x[4]
    return [*x, y]


def tuples(path):
    with Path(path).open(newline="") as stream:
        return [tuple(record[f"x{i}"] for i in range(5)) for record in csv.DictReader(stream)]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow([*(f"x{i}" for i in range(5)), "y"])
        writer.writerows(row(index) for index in range(256))


def validate(training, old_assessment, corrected_assessment):
    train = tuples(training)
    old = tuples(old_assessment)
    corrected = tuples(corrected_assessment)
    old_overlap = len(set(train) & set(old))
    old_unique = len(set(old))
    if len(train) != 512 or len(set(train)) != 512:
        raise ValueError("training fixture must contain 512 unique input tuples")
    if old_overlap != 247 or old_unique != 256:
        raise ValueError(f"historical assessment regression expected overlap=247 and unique=256; got {old_overlap}/{old_unique}")
    if len(corrected) != 256 or len(set(corrected)) != 256:
        raise ValueError("corrected assessment must contain 256 unique five-input tuples")
    overlap = len(set(train) & set(corrected))
    if overlap:
        raise ValueError(f"corrected assessment overlaps training at {overlap} tuples")
    return {"training_rows": len(train), "training_unique_tuples": len(set(train)),
            "historical_assessment_rows": len(old), "historical_assessment_unique_tuples": old_unique,
            "historical_train_assessment_overlap": old_overlap,
            "corrected_assessment_rows": len(corrected),
            "corrected_assessment_unique_tuples": len(set(corrected)),
            "corrected_train_assessment_overlap": overlap,
            "training_sha256": digest(training), "historical_assessment_sha256": digest(old_assessment),
            "corrected_assessment_sha256": digest(corrected_assessment)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--old-assessment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write(args.output)
    import json
    print(json.dumps(validate(args.training, args.old_assessment, args.output), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
