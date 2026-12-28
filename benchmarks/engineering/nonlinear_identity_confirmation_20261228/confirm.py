"""Bounded local synthetic benchmark. Only 'train' dispatches scheduled fits."""
import argparse
import json
from pathlib import Path
import platform
import sys
import time

from analyze import analyze
from runner import child_cpu, encode, freeze, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['train', 'score', 'verify'])
    parser.add_argument('binary', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    binary, root = args.binary.resolve(strict=True), args.output.resolve()
    start = time.monotonic()
    if args.stage == 'train':
        freeze(binary, root)
    else:
        summary = analyze(binary, root, check=args.stage == 'verify')
        print(json.dumps({key: summary[key] for key in ('decision', 'primary_R_vs', 'gates')}))
    record = dict(stage=args.stage, platform=platform.machine(),
                  python=sys.version.split()[0], libc=platform.libc_ver(),
                  process_cpu=time.process_time(), children_cpu=child_cpu(),
                  elapsed=time.monotonic()-start)
    if args.stage != 'verify':
        save(root/(args.stage+'.json'), encode(record))
    print(json.dumps(record))


if __name__ == '__main__':
    main()
