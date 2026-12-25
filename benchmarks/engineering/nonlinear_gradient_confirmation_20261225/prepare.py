"""Generate a balanced schedule and disposable benchmark sources. No trial execution."""
import argparse
import csv
import hashlib
import itertools
from pathlib import Path

ARMS = ('base', 'gradient', 'both')
STARTS = (31417001, 31418001)
N = 36
DIGESTS = {
    'trace_driver.cpp': 'bca75647df242669cd13f0ee0495852b3704eb9186b7f3b72dd1bc386ac634db',
    'assembly_source.cpp': '590155f43afb949f5bad8b8b6141f378f2099de983c72971289872e07a7fbd66',
    'fresh_pair_screen.cpp': '2424889ce382d0be74e92d75f036fdb536ba51b8675a2e47137f631f1cec7d21',
    'centered.hpp': 'a0ad79d6ff614754b50c3d7d2330d2cef6eb5ef7777c6266c56668c2fc4aca0c',
    'assembly_refine.cpp': 'd5b57d2cc5c6c97aa7ac93fe068ed25901ed7850c5e73ede8ac265385c5a37c9',
    'probe_fresh.cpp': '2e068d0e3884e482077e781362ed1bb2e7a1b680db9f68dddcc7e351b7d769af',
    'domain_batch.cpp': 'cc40c9ff0b0fd060cecc81f1094a208fff994237027fb8c9e37824d4eb897d13',
}


def plan():
    orders = list(itertools.permutations(ARMS))
    for i in range(N):
        for family in (i % 2, 1 - i % 2):
            seed = STARTS[family] + i
            order = orders[(i//3 + i//18 + 3*family) % 6]
            yield (seed, family, family+5, (seed+0x10000) % 3, *order)


def schedule(path):
    with path.open('x', newline='') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        writer.writerow(('seed', 'pair_family', 'trace_workload', 'train_mode', 'first', 'second', 'third'))
        writer.writerows(plan())


def change(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'expected one occurrence of {before}')
    return text.replace(before, after)


def prepare(original, replay, dest):
    sources = {}
    for name, digest in DIGESTS.items():
        path = (replay if name == 'domain_batch.cpp' else original)/name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'unexpected bytes in {path}')
        sources[name] = raw.decode('utf-8')
    dest.mkdir(parents=True, exist_ok=False)
    schedule(dest/'schedule.tsv')
    # Replace the two prior confirmation ranges only in the scratch scorer.
    for i, start in enumerate(STARTS):
        old = 2026129401 + 100*i
        sources['assembly_refine.cpp'] = change(
            sources['assembly_refine.cpp'],
            f'(seed >= {old}ULL && seed <= {old+39}ULL)',
            f'(seed >= {start}ULL && seed <= {start+N-1}ULL)')
    sources['domain_batch.cpp'] = change(
        sources['domain_batch.cpp'], 'const bool logarithmic = seed < 2026129500ULL;',
        f'const bool logarithmic = seed >= {STARTS[0]}ULL && seed < {STARTS[0]+N}ULL;\n'
        f'        if (!logarithmic && !(seed >= {STARTS[1]}ULL && seed < {STARTS[1]+N}ULL)) return 3;')
    template = sources.pop('probe_fresh.cpp')
    anchor = '        TrainingObjective objective(problem, cfg.maxLossAttempts);'
    for arm in ARMS:
        overrides = ''
        if arm in ('gradient', 'both'):
            overrides += '        cfg.levenbergMarquardt.gradientTolerance = 1e-14;\n'
        if arm == 'both':
            overrides += '        cfg.levenbergMarquardt.stepTolerance = 1e-15;\n'
        sources[arm+'.cpp'] = change(template, anchor, overrides+anchor)
    for name, data in sources.items():
        (dest/name).write_bytes(data.encode('utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('replay', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    prepare(args.original, args.replay, args.dest)
