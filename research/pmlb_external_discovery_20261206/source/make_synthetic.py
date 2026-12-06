#!/usr/bin/env python3
"""Create a five-input synthetic adapter-qualification dataset."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'research/pmlb_external_discovery_20261206/inputs/synthetic-five-input.csv'
with OUT.open('w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow([f'x{i}' for i in range(5)] + ['y'])
    for i in range(96):
        x = [math.sin((i + 1) * (j + 1) * 0.173) for j in range(5)]
        writer.writerow([*map(repr, x), repr(1.0 + 2.0 * x[0])])
print(OUT)
