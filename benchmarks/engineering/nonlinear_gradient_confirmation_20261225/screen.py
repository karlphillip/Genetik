"""Fresh screen orchestration for a caller with an explicit numerical allocation."""
import argparse
import csv
import json
import math
import resource
import subprocess
import time
from collections import Counter
from pathlib import Path

from prepare import plan


def usage():
    t = resource.getrusage(resource.RUSAGE_CHILDREN)
    return t.ru_stime + t.ru_utime


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


class Monitor:
    """One serial run. Restrict each native child before it starts."""
    def __init__(self, dest, cpu, elapsed):
        self.start = time.monotonic()
        self.c0 = time.process_time() + usage()
        self.cpu = cpu
        self.elapsed = elapsed
        self.dest = dest
        dest.mkdir(parents=True, exist_ok=False)

    def totals(self):
        return dict(cpu_s=time.process_time()+usage()-self.c0, wall_s=time.monotonic()-self.start)

    def __call__(self, argv, path, cpu_cap, wall_cap):
        spent = self.totals()
        if spent['cpu_s']+cpu_cap+3 > self.cpu or spent['wall_s']+wall_cap+3 > self.elapsed:
            raise RuntimeError('screen reserve reached before '+path.name)

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_cap, cpu_cap))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        before, started = usage(), time.monotonic()
        with path.open('xb') as out, path.with_suffix('.stderr').open('xb') as err:
            try:
                rc = subprocess.run(argv, cwd=path.parent, preexec_fn=limits, stdout=out,
                                    stderr=err, timeout=wall_cap, check=False).returncode
            except subprocess.TimeoutExpired:
                rc = 124
        cpu = usage()-before
        record = dict(output=str(path.relative_to(self.dest)), returncode=rc, cpu_s=cpu,
                      elapsed_s=time.monotonic()-started, cumulative=self.totals())
        with (self.dest/'process.jsonl').open('a') as log:
            print(json.dumps(record, allow_nan=False), file=log)
        require(rc == 0, record)
        return cpu


def trial(binaries, dest, entry, execute):
    seed, family, workload, _, *order = entry
    work = dest/str(seed)
    work.mkdir()
    trace = work/'trace.tsv'
    t = execute([binaries/'trace_driver', str(workload), 'A', '6', str(seed), 'trace'],
                trace, 12, 45)
    with trace.open() as stream:
        fields = [line.split('\t', 2) for line in stream if line.startswith('PROPOSAL\t')]
    require(Counter(int(x[1]) for x in fields) == {i: 46 for i in range(1, 21)}, 'trace coverage')
    pairdir = work/'pairs'
    p = execute([binaries/'fresh_pair_screen', str(family), str(seed), trace, pairdir],
                work/'pair.stdout', 12, 45)
    slots = pairdir/'full'/f'pair-slots-{seed}.tsv'
    records = read(slots)
    require(len(records) == 160 and {(int(r['seed']), int(r['generation']), int(r['rank']))
            for r in records} == {(seed, i, j) for i in range(1, 21) for j in range(1, 9)},
            'full slot grid')
    # fixed-primary requires a valid caps file, but does not stop by this field.
    ids, caps = work/'seed.tsv', work/'caps.tsv'
    ids.write_text(f'{seed}\n')
    caps.write_text(f'{seed}\t6\n')
    starts = None
    for arm in order:
        area = work/arm
        area.mkdir()
        stdout = area/'stdout.tsv'
        cpu = execute([binaries/arm, slots, ids, caps, 'fixed-primary'], stdout, 6, 30)
        choices = [r for r in read(stdout) if r['arm'] == 'SdivScale']
        if not choices and not any(r['status'] == 'ok' for r in records):
            continue  # retain unfilled outputs as misses
        require(len(choices) == 1 and int(choices[0]['seed']) == seed, 'winner')
        fits = read(area/'fit-history.tsv')
        require(1 <= len(fits) <= 2 and all(r['arm'] == 'SdivScale' and int(r['seed']) == seed
                and 0 < int(r['loss_attempts']) <= 128 for r in fits), 'fit history')
        current = [(r['generation'], r['rank'], float(r['start_mse'])) for r in fits]
        require(starts is None or starts == current, 'changed start or order')
        starts = current
        (area/'cpu.json').write_text(json.dumps(dict(trace=t, dual_screen=p, child=cpu,
                                                    conservative_total=t+p+cpu), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binaries', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--cpu', type=float, required=True)
    parser.add_argument('--wall', type=float, required=True)
    args = parser.parse_args()
    require(all(math.isfinite(x) and x > 0 for x in (args.cpu, args.wall)), 'finite positive ceilings')
    dest = args.dest.resolve()
    measure = Monitor(dest, args.cpu, args.wall)
    try:
        for entry in plan():
            trial(args.binaries.resolve(), dest, entry, measure)
    finally:
        (dest/'screen-totals.json').write_text(json.dumps(measure.totals(), allow_nan=False))


if __name__ == '__main__':
    main()
