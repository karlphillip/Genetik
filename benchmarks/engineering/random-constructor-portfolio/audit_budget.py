#!/usr/bin/env python3
"""Recompute the archived benchmark run and CPU totals from raw TSV records."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "prior" / "results"
WORK = ["confirm-fixed-B-original.tsv", "confirm-fixed-C.tsv", "confirm-fixed-D.tsv",
        "new-equations-fixed-C.tsv", "new-equations-fixed-D.tsv",
        "independent-datasets-C-work-mixed.tsv", "independent-datasets-C-work-nested.tsv",
        "independent-datasets-D-work-mixed.tsv", "independent-datasets-D-work-nested.tsv"]
CPU = ["confirm-cpu-C.tsv", "confirm-cpu-D.tsv", "new-equations-cpu-C.tsv",
       "new-equations-cpu-D.tsv", "independent-datasets-C-cpu17-mixed.tsv",
       "independent-datasets-C-cpu17-nested.tsv", "independent-datasets-D-cpu17-mixed.tsv",
       "independent-datasets-D-cpu17-nested.tsv"]

def rows(path):
    header = None
    for line in (ROOT / path).open():
        if line.startswith("COLUMNS_SET\t"):
            header = line.rstrip().split("\t")[1:]
        elif line.startswith("SET\t"):
            fields = line.rstrip().split("\t")
            if header is not None:
                values = fields[1:]
                if len(values) == len(header):
                    yield dict(zip(header, values))
            else:
                # Dataset-pair files use the common public SET record without column headers.
                yield {"total_search_cpu": fields[25], "total_search_elapsed": fields[26],
                       "cpu_cap": fields[27], "cpu_unused": fields[28],
                       "cpu_overshoot": fields[29]}

def main():
    all_rows = []
    for name in WORK + CPU:
        file_rows = list(rows(name))
        all_rows.extend((name, r) for r in file_rows)
    actual = sum(float(r["total_search_cpu"]) for _, r in all_rows)
    capped = [(n, r) for n, r in all_rows if n in CPU]
    cap_sum = sum(float(r["cpu_cap"]) for _, r in capped)
    cpu_used = sum(float(r["total_search_cpu"]) for _, r in capped)
    unused = sum(float(r.get("cpu_unused", 0)) for _, r in capped)
    overshoot = sum(float(r.get("cpu_overshoot", 0)) for _, r in capped)
    print(f"records={len(all_rows)} actual_process_cpu_seconds={actual:.6f} ({actual/60:.3f} CPU-min)")
    print(f"CPU-capped_records={len(capped)} summed_caps_seconds={cap_sum:.6f} used_seconds={cpu_used:.6f} unused_seconds={unused:.6f} overshoot_seconds={overshoot:.6f}")
    print("prior assignment authorization=240 CPU-min (14,400 s)")

if __name__ == "__main__": main()
