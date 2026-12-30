"""Prospective case IDs and ordering only. No law or sample generation."""

import hashlib
import itertools
import json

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


def digest(label):
    return hashlib.sha256(f"conditional-profile-v1/{label}".encode()).digest()


def draw(case):
    # Rejection sampling for 840 equiprobable draws assuming uniform hash words.
    j = 0
    while True:
        n = int.from_bytes(digest(f"control/{case}/{j}")[:4], "big")
        if n < (2**32 // 840) * 840:
            return n % 840
        j += 1


def schedule():
    # Use the same grid/continuous mix and assessment regions as the source.
    records = [
        {"case": 139900000 + family * 100 + i, "family": name, "grid": i % 4 != 3}
        for family, name in enumerate(FAMILIES)
        for i in range(32)
    ]
    records.sort(key=lambda r: digest(f"order/{r['case']}"))
    arms = ["".join(p) for p in itertools.permutations("NSU")]
    for j, record in enumerate(records):
        record.update(draw=draw(record["case"]), order=arms[j % len(arms)])
    return records


if __name__ == "__main__":
    print(json.dumps(schedule(), indent=2, sort_keys=True))
