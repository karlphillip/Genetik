"""Reconstruct H from archived D incumbents, without recomputing evolution."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import time

from replay import inputs, table, bounded, check, cpu


def run(root, binaries, out):
    hashes = inputs(root)
    scores = table(root / 'results/public-120-scores.tsv')
    # Only training-stage selections are passed into the driver.
    primary = {r['seed']: r['expression'] for r in scores if r['arm']=='D' and
               r['status']=='success' and r['stage']=='primary'}
    check(set(primary) == set(hashes), 'missing D primary')
    start = time.monotonic()
    with (out / 'shadow.jsonl').open('x') as f:
        for seed, digest in sorted(hashes.items()):
            check(cpu()+time.process_time()<53 and time.monotonic()-start<108, 'shadow budget')
            train = subprocess.check_output([binaries/'fixtures','train',seed], timeout=2)
            check(hashlib.sha256(train).hexdigest()==digest, 'training bytes')
            data = (primary[seed]+'\n').encode()+train
            t = cpu()
            raw = subprocess.check_output([binaries/'dictionary','shadow'],input=data,
                                          preexec_fn=bounded, timeout=9)
            cost = cpu()-t
            check(cost<=6, 'over cap')
            print(json.dumps(dict(seed=seed,input_sha=digest,process_cpu=cost,
                                  output=raw.decode().splitlines())), file=f)
    print('shadow including fixture regeneration',time.process_time()+cpu(),time.monotonic()-start)


if __name__ == '__main__':
    run(*map(Path,sys.argv[1:]))
