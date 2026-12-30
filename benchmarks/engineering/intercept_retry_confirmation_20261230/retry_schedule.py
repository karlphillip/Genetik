"""Generate only case IDs, draw/order metadata and law digests. No responses or fitting."""

import argparse
import hashlib
import importlib.util
import itertools
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PANEL = "e7c9aa42e4e91b9627d916223ecbe9405a28e67e:benchmarks/engineering/intercept_preservation_arm64_20261230/"
GEN = "96f52b6b03299b4dd7035abe90a74f471785b77e:benchmarks/engineering/guarded_intercept_20261230/"
INPUTS = {
    "fixtures.py": (
        GEN + "fixtures.py",
        "62d8aeebaa5bd1cd23e8284400c5f4ef8eb5aba76f36126c45091ca8c5b0f7cb",
    ),
    "controls.json": (
        GEN + "controls.json",
        "3a2f798ac33ba3b07d5074f23675f519d6c60456415dfad2fbdcd2469b621912",
    ),
    "algebra.py": (
        PANEL + "algebra.py",
        "f764c2d00feb20432003ba4acafc960bf7762bf5bd194b1b8bf76113de29f55b",
    ),
    "audit.json": (
        "75a1887baa50634879120dc8383cfa5177c00b47:benchmarks/engineering/coefficient_ambiguity_20261229/data/keys.json",
        "adf4351e821c1f1911aaf3a8fdc4f7f352d09f0023a52a1231aea622de357c13",
    ),
    "confirmation.json": (
        "46551de34d3826f9142d9febd0e41a01f8c483fa:benchmarks/engineering/ambiguity_confirmation_20261229/data/keys.json",
        "e3b07b7ad4e5e5415a9362dc4f620b18940c5c55fd8bb0d824b5a3f04191c5c0",
    ),
    "scores.jsonl": (
        PANEL + "results/scores.jsonl",
        "e658a4e100b5228aa43f10c51da62401cd973db63195c0405102dada0835a70d",
    ),
}
FAMILIES = (
    "nonlinear_product",
    "biased_product",
    "sine_offset",
    "mixed_argument",
    "sine_cosine_product",
    "cos_contrast",
    "solo",
    "triple_sin",
)


def read_inputs(cache):
    raw = {}
    for name, (obj, expected) in INPUTS.items():
        data = (
            (cache / name).read_bytes()
            if cache
            else subprocess.check_output(["git", "cat-file", "blob", obj], cwd=HERE)
        )
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"source mismatch for {obj}")
        raw[name] = data
    return raw


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def digest(label):
    return hashlib.sha256(
        f"conditional-profile-confirmation-v1/{label}".encode()
    ).digest()


def draw(case):
    for j in itertools.count():
        x = int.from_bytes(digest(f"control/{case}/{j}")[:4], "big")
        if x < (2**32 // 840) * 840:
            return x % 840


def make(raw):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for k in ("fixtures.py", "controls.json", "algebra.py"):
            (tmp / k).write_bytes(raw[k])
        gen = module(tmp / "fixtures.py")
        algebra = module(tmp / "algebra.py")
    prior = json.loads(raw["audit.json"]) + json.loads(raw["confirmation.json"])
    recent = [
        r
        for r in map(json.loads, raw["scores.jsonl"].splitlines())
        if r.get("policy") == "N"
    ]
    ids = {r["case"] for r in prior + recent}
    hashes = {r["sha"][0] for r in prior} | {r["train_sha256"] for r in recent}
    assert len(prior) == 769 and len(recent) == 256 and len(ids) == len(hashes) == 1025
    known = {algebra.canonical(r["target"]) for r in prior + recent}
    seen = set()
    accepted = []
    excluded = []
    # Within each independent family/class stream, take the first distinct laws.
    for family_idx, family in enumerate(FAMILIES):
        for grid, n in [(True, 72), (False, 24)]:
            start = 140900000 + family_idx * 10000 + (0 if grid else 5000)
            left = n
            for case in range(start, start + 5000):
                assert case not in ids and str(case) not in gen.CONTROL
                law = gen.law(case, family, grid)
                key = algebra.canonical(law)
                if key in known or key in seen:
                    excluded.append(
                        {"case": case, "reason": "prior" if key in known else "within"}
                    )
                    continue
                seen.add(key)
                accepted.append({"case": case, "family": family, "grid": grid})
                left -= 1
                if not left:
                    break
            if left:
                raise ValueError(f"insufficient distinct laws for {family} {grid}")
    accepted.sort(key=lambda r: digest(f"order/{r['case']}"))
    arms = ["".join(p) for p in itertools.permutations("NSU")]
    for j, r in enumerate(accepted):
        r.update(draw=draw(r["case"]), order=arms[j % 6])
    assert len(seen) == len(accepted) == 768
    return accepted, excluded, sorted(hashes)


def encoded(rows):
    return (json.dumps(rows, sort_keys=True, indent=2) + "\n").encode()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Required integrity assertions disabled")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--cache", type=Path)
    args = cli.parse_args()
    panel, exclusions, hashes = make(read_inputs(args.cache))
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "schedule.json").write_bytes(encoded(panel))
    (args.out / "exclusions.json").write_bytes(encoded(exclusions))
    (args.out / "prior_training_hashes.txt").write_text("\n".join(hashes) + "\n")
    print(
        hashlib.sha256(encoded(panel)).hexdigest(),
        len(panel),
        len(exclusions),
        len(hashes),
    )
