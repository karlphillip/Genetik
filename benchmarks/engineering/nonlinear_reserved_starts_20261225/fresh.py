"""Generate scratch-only source ranges and schedule. Does not generate any data."""
import argparse
import csv
import itertools
from pathlib import Path
import hashlib
from prepare import edit

FAMILIES = ((42517001,24),(42518001,96))
PINS = {
    'assembly_refine.cpp':'39d472e00d094b4ccffaebdc94f0864d4f5d3e010e10d00bd491207782469d5a',
    'guard.cpp':'c6e9b450320dbb6b363fca5aab45477668fddf499e3d2124fe0d246ac7e715f5',
    'experiment.hpp':'36fb32dd64e2c1d44f493ff35948562437c19f7f96c961a1270e0a9eba910668',
    'domain_batch.cpp':'f5b1d4b4d16c6080be3c52ea1ff71787a3f8631594a244604a6c6b27285394f1'
}


def schedule():
    orders=list(itertools.permutations('DPR'))
    for b in range(24):
        for slot in range(5):
            family=int(slot!=b%5)
            i=4*b + slot - int(slot>b%5) if family else b
            seed=FAMILIES[family][0]+i
            yield seed,family,family+5,(seed+0x10000)%3,*orders[(i+i//6)%6]


def fresh(src,variants,out):
    content={}
    for name,pin in PINS.items():
        data=((src if name=='domain_batch.cpp' else variants)/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError(name)
        content[name]=data.decode()
    for (first,count),old in zip(FAMILIES,(31417001,31418001),strict=True):
        for name,op,offset in [('domain_batch.cpp','<',0),('assembly_refine.cpp','<=',-1)]:
            content[name]=edit(content[name],
                f'seed >= {old}ULL && seed {op} {old+36+offset}ULL',
                f'seed >= {first}ULL && seed {op} {first+count+offset}ULL')
    out.mkdir(parents=True,exist_ok=False)
    for name,data in content.items():
        (out/name).write_text(data)
    with (out/'schedule.tsv').open('x') as stream:
        writer=csv.writer(stream,delimiter='\t',lineterminator='\n')
        writer.writerow(('seed','family','workload','mode','first','second','third'))
        writer.writerows(schedule())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('src','variants','out'):
        cli.add_argument(name,type=Path)
    fresh(**vars(cli.parse_args()))
