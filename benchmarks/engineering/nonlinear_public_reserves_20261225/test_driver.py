"""One fixed interface fixture. No experiment IDs or benchmark-law generator."""
from pathlib import Path
import math
import subprocess
import sys

binary=Path(sys.argv[1]).resolve()


def run(arm, text):
    job=subprocess.run([binary,arm,'117'],input=text,text=True,capture_output=True,timeout=45,check=True)
    records={}
    for line in job.stdout.splitlines():
        key,*fields=line.split('\t')
        records.setdefault(key,[]).append(fields)
    if records['RESULT'][0][2]=='none' or not math.isfinite(float(records['RESULT'][0][3])):
        raise ValueError('missing result')
    return records


def check():
    fixture=''.join(f'{(i%8-4)/8}\t{((i//8)%8-4)/8}\t{(i%8+i//8%8-8)/8+(i%3)*.001}\n'
                    for i in range(128))
    records={a:run(a,fixture) for a in 'FDPR'}
    for a in 'DPR':
        for name in ('SEARCH','ENGINE'):
            if records[a][name]!=records['F'][name]:
                raise ValueError((a,name))
        if records[a]['PROTECTED']!=records['D']['PROTECTED']:
            raise ValueError((a,'protected drift'))
        for stage in ('primary','reserve'):
            fits=[row for row in records[a].get('FIT',[]) if row[0]==stage]
            if len(fits)>2 or any(not 1<=int(row[5])<=128 for row in fits):
                raise ValueError((a,'fit budget'))
        if records[a]['PROTECTED'][0][0]!='1':
            raise ValueError('fixture no longer exercises trigger')
        if a!='D' and not any(row[0]=='reserve' for row in records[a]['PAIR']):
            raise ValueError('no reserve fitting')
    for bad in ['0 0 1\n','nan 0 1\n'*128,'0 1 1\n'*127+'1 1 1 1\n']:
        if subprocess.run([binary,'P','117'],input=bad,text=True,capture_output=True).returncode!=2:
            raise ValueError('malformed training input accepted')
    print('fixed interface checks passed')


if __name__=='__main__':
    check()
