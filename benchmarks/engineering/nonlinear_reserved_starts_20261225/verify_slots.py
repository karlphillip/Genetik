"""Compare shared and separate pair screening on archived traces. No new searches or LM refits."""
import argparse
import csv
import subprocess
from pathlib import Path


def compare(old, variants, shared, traces, dest):
    dest.mkdir(parents=True,exist_ok=False)
    checks=0
    for seed, family in [('31417018','0'),('31418012','1'),('31418016','1'),('31418032','1')]:
        leaf='pair-slots-'+seed+'.tsv'

        def run(exe, label):
            out=dest/seed/label
            subprocess.run([exe,family,seed,traces/seed/'trace.tsv',out],check=True)
            return out

        original=run(old,'separate-original')
        for mode in ('product','random'):
            augmented=run(variants/mode,'separate-'+mode)
            joint=run(shared/mode,'shared-'+mode)
            for view, reference in [('original',original),('full',augmented)]:
                candidate=(joint/view/leaf).read_bytes()
                if len(candidate.splitlines())!=161 or candidate!=(reference/'full'/leaf).read_bytes():
                    raise ValueError((seed,mode,view))
                checks+=1
            with (joint/'shared-work.tsv').open() as f:
                rows=list(csv.DictReader(f,delimiter='\t'))
            if len(rows)!=20:
                raise ValueError('generation count')
            for n,row in enumerate(rows,1):
                k=int(row['terms'])
                if int(row['generation'])!=n or int(row['projections'])!=k*(k-1)//2:
                    raise ValueError((seed,mode,n,'projection count'))
                if int(row['unique_trials'])>16:
                    raise ValueError('trial count')
    print(f'{checks} byte-identical slot files, {160*checks} slot comparisons')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('old','variants','shared','traces','dest'):
        cli.add_argument(name,type=Path)
    compare(**vars(cli.parse_args()))
