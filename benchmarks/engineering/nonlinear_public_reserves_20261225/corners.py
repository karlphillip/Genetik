"""Re-evaluate every archived winner on the previous axes and all joint corners."""
import argparse
import csv
import subprocess
from pathlib import Path
from audit import rows, require


def probe(results, executable):
    manifest=rows(results/'raw/fresh-120/selected-corrected.tsv',
        '691dada86398aa292501d242a5693f0f19f4d8d95b4a4257238de85e63248525')
    print("seed\tarm\taxis_valid\tjoint_corners_valid")
    for dim,name in [(2,'log_radical'),(3,'exp_product3')]:
        items=[(m['seed'],arm,m[arm.lower()+'_expression']) for m in manifest
               if m['family']==name for arm in 'DPR']
        require(len(items)==(72 if dim==2 else 288),'family count')
        process=subprocess.run([executable,'probe',str(dim)],input=''.join(e+'\n' for _,_,e in items),
                               text=True,capture_output=True,check=True)
        for (seed,arm,_),record in zip(items,process.stdout.splitlines(),strict=True):
            axes,corners=record.split('\t')
            require(axes=='1' and corners in ('0','1'),seed)
            if corners=='0':
                print(seed,arm,axes,corners,sep='\t')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('results',type=Path)
    cli.add_argument('executable',type=Path)
    probe(**vars(cli.parse_args()))
