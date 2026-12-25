"""Small test, restricted to disposable IDs."""
from collections import Counter
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
from panel import execute, score, fresh, verify, families
from replay import evaluate, table, require
from summarize import summary
import json

def test(bins):
    plan=list(fresh())
    require(len({i for i,f,a in plan})==len(plan)==162,'schedule')
    require(all(sorted(a)==sorted('XSHC') for _,_,a in plan),'arms')
    require(Counter(f for _,f,_ in plan)==Counter({s:18 for s in families}),'family sizes')
    for i in range(130,139):
        law=evaluate(bins,str(i),'x0')[-1]
        scores=evaluate(bins,str(i),law)
        require(list(map(float,scores[:5]))==[1,1,0,0,0],'law text '+str(i))
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'smoke'
        # Positive log and radical data, then an omitted three-variable interaction.
        disposable=[('130',families[0],'XSHC'),('137',families[7],'CHSX')]
        execute(bins,out,disposable,(120,260))
        score(bins,out,disposable)
        scores=table(out/'scores.tsv')
        require(summary(out,disposable)['complete'],'summary')
        require(len(scores)==8 and all(r['status']=='success' for r in scores),'smoke')
        paths=[r['steps'] for r in scores if r['arm']=='C']
        print('C stage sequences',paths)
        require('XZIH' in paths and any('H' not in p for p in paths),'both paths')
        data=[json.loads(line) for line in (out/'runs.jsonl').read_text().splitlines()]
        example=next(r for r in data if r['arm']=='C' and r['seed']=='137')
        damaged=copy.deepcopy(example['output'])
        damaged[-1]='FINAL\tC\t137\tX\t0\tx0'
        try:
            verify(damaged,'C','137')
        except ValueError:
            pass
        else:
            raise ValueError('accepted wrong winner')
    for bad in [b'0 0 1\n',b'nan 1 1\n'*128]:
        p=subprocess.run([bins/'expanded','Z'],input=bad,capture_output=True)
        require(p.returncode==2,'bad input')
    print('schedule, fixtures, routes, protected outputs, scoring and negative cases passed')

if __name__=='__main__':
    test(Path(sys.argv[1]))
