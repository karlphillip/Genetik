#!/usr/bin/env python3
"""Generate only the recent engineering and two new synthetic task splits."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
TARGETS = {
    "mixed_interaction": ("sin(x0*x1) + 0.4*x0 - 0.2*x1", 202612190001,
                          lambda x: np.sin(x[:, 0] * x[:, 1]) + .4*x[:, 0] - .2*x[:, 1]),
    "nested_composition": ("cos(x0 + 0.6*x1) * sin(x1 - x0) + 0.2", 202612190002,
                           lambda x: np.cos(x[:, 0] + .6*x[:, 1]) * np.sin(x[:, 1] - x[:, 0]) + .2),
    "log_radical": ("log(x0 + 2) + 0.4*sqrt(x1^2 + 0.25)", 202612190003,
                    lambda x: np.log(x[:, 0] + 2) + .4*np.sqrt(x[:, 1]**2 + .25)),
    "nonlinear_product": ("sin(0.7*x0) * exp(0.2*x1) + 0.15", 202612190004,
                          lambda x: np.sin(.7*x[:, 0]) * np.exp(.2*x[:, 1]) + .15),
    "exponential_cosine": ("exp(-0.4*x0) * cos(x1) + 0.1*x0", 202612190005,
                           lambda x: np.exp(-.4*x[:, 0]) * np.cos(x[:, 1]) + .1*x[:, 0]),
    "new_softplus_radical": ("log(1 + exp(0.7*x0 - 0.3*x1)) + sqrt(0.2 + (x0-x1)^2)", 202612190006,
                             lambda x: np.log1p(np.exp(.7*x[:, 0] - .3*x[:, 1])) +
                                       np.sqrt(.2 + (x[:, 0] - x[:, 1])**2)),
    "new_rational_trig_interaction": ("(x0^2 - 0.2*x1)/(1 + 0.3*x0^2) + cos(0.8*x0*x1)", 202612190007,
                                      lambda x: (x[:, 0]**2 - .2*x[:, 1]) /
                                                (1 + .3*x[:, 0]**2) + np.cos(.8*x[:, 0]*x[:, 1])),
}


def write(path: Path, x: np.ndarray, y: np.ndarray) -> str:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow([*(f"x{i}" for i in range(x.shape[1])), "y"])
        for row, value in zip(x, y):
            writer.writerow([*(format(float(v), ".17g") for v in row), format(float(value), ".17g")])
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    INPUTS.mkdir(parents=True, exist_ok=True)
    manifest = {"generator": "source/generate_data.py", "numpy": np.__version__,
                "bit_generator": "PCG64", "domain": [-1.0, 1.0],
                "training_rows": 128, "heldout_rows": 512, "noise": 0.0,
                "workloads": []}
    for name, (equation, seed, target) in TARGETS.items():
        train_rng = np.random.Generator(np.random.PCG64(seed))
        test_rng = np.random.Generator(np.random.PCG64(seed ^ 0x9E3779B97F4A7C15))
        x_train = train_rng.uniform(-1.0, 1.0, size=(128, 2))
        x_test = test_rng.uniform(-1.0, 1.0, size=(512, 2))
        assert not set(map(tuple, x_train)).intersection(map(tuple, x_test))
        train = INPUTS / f"{name}-training.csv"
        test = INPUTS / f"{name}-heldout.csv"
        train_hash = write(train, x_train, target(x_train))
        test_hash = write(test, x_test, target(x_test))
        manifest["workloads"].append({"name": name, "equation": equation, "seed": seed,
                                      "dimensions": 2, "training_sha256": train_hash,
                                      "heldout_sha256": test_hash,
                                      "train_test_disjoint": True})
    (INPUTS / "generated-manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"workloads": len(TARGETS), "numpy": np.__version__, "status": "generated"}))


if __name__ == "__main__":
    main()
