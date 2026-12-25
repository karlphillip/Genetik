"""Generate disposable C++ replay variants from the exact published benchmark."""
import argparse
import hashlib
from pathlib import Path

PROBE = '2e068d0e3884e482077e781362ed1bb2e7a1b680db9f68dddcc7e351b7d769af'
ASSEMBLY = 'd5b57d2cc5c6c97aa7ac93fe068ed25901ed7850c5e73ede8ac265385c5a37c9'
ANCHOR = '        TrainingObjective objective(problem, cfg.maxLossAttempts);\n'
# 2x2 design. Omitted values retain the pinned LM defaults.
ARMS = {'base': {}, 'gradient': {'gradientTolerance': '1e-14'},
        'step': {'stepTolerance': '1e-15'},
        'both': {'gradientTolerance': '1e-14', 'stepTolerance': '1e-15'}}


def read(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'wrong input bytes at {path}')
    return data.decode('utf-8')


def stage(source, output):
    probe = read(source/'probe_fresh.cpp', PROBE)
    read(source/'assembly_refine.cpp', ASSEMBLY)
    if probe.count(ANCHOR) != 1:
        raise ValueError('expected one training objective')
    output.mkdir(parents=True, exist_ok=False)
    for name, changes in ARMS.items():
        insert = ''.join(f'        cfg.levenbergMarquardt.{key} = {value};\n'
                         for key, value in changes.items())
        data = probe.replace(ANCHOR, insert+ANCHOR).encode('utf-8')
        with (output/(name+'.cpp')).open('xb') as stream:
            stream.write(data)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    stage(args.source, args.output)
