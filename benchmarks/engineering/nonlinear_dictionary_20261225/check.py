"""Disposable IDs only. Never invoke the prospective panel from this file."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

import fresh
import summarize
from replay import check, table


def test(binaries):
    schedule = list(fresh.schedule())
    check(len(schedule)==len({r[0] for r in schedule})==108,'panel')
    check(all(sorted(r[-1])==sorted('DPHJX') for r in schedule),'arm order')
    for f in fresh.FAMILIES[1:]:
        cells = Counter((r[2],r[3]) for r in schedule if r[1]==f)
        check(len(cells)==9 and set(cells.values())=={2},'pair/mode balance')
    for i in range(120,126):
        cmd = [binaries/'fixtures','score',str(i)]
        law = subprocess.check_output(cmd,text=True,input='x0\n').strip().split('\t')[-1]
        scores = subprocess.check_output(cmd,text=True,input=law+'\n').split('\t')
        check(list(map(float,scores[:5]))==[1,1,0,0,0], 'law text mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        rows=[(117,'exp_product','01',0,'DPHJX')]
        previous=fresh.schedule
        fresh.schedule=lambda: iter(rows)
        try:
            fresh.run(binaries,path/'smoke',180,320)
            fresh.score(binaries,path/'smoke',path/'scores.tsv')
            scores=table(path/'scores.tsv')
            check(len(scores)==5 and all(r['status']=='success' and r['stage']!='none'
                                         for r in scores),'smoke')
            summarize.schedule=fresh.schedule
            check(summarize.report(path/'scores.tsv')['complete'], 'scorecard')
            summarize.schedule=previous
            item=scores[0]
            good=dict(item,axis='1',corners='1',train='1e-24',interpolation='1e-24',wide='1e-24')
            check(summarize.hit(good) and not summarize.hit(dict(good,corners='0'))
                  and not summarize.hit(dict(good,wide='inf')), 'domain and threshold')
            pairs={(i,a):dict(good,wide='0' if a=='H' else '1') for i in range(6) for a in 'HP'}
            check(summarize.paired(pairs,range(6),'H','P')['p']==0.03125,'paired test')
            dest=path/'smoke'/'117'
            h=fresh.records(dest/'H.tsv')
            trigger,protected=fresh.one(h,'PROTECTED')
            check(trigger=='1' and protected!='.', 'trigger fixture')
            training=subprocess.check_output([binaries/'fixtures','train','117'])
            shadow=subprocess.check_output([binaries/'dictionary','shadow'],
                                           input=(protected+'\n').encode()+training)
            lines=[s.split('\t') for s in shadow.decode().splitlines()]
            check(fresh.one(h,'RESULT')[2:]==fresh.one(lines,'RESULT')[2:], 'shadow mismatch')
            check([r for r in h if r[0]=='FIT' and r[1]=='reserve']==
                  [r for r in lines if r[0]=='FIT'], 'reserve mismatch')
            with (dest/'X.tsv').open('ab') as fp:
                fp.write(b'\n')
            try:
                fresh.score(binaries,path/'smoke',path/'bad.tsv')
            except ValueError as exc:
                check('output changed' in str(exc),'wrong failure')
            else:
                raise RuntimeError('altered output accepted')
        finally:
            fresh.schedule=previous
    print('Fixture, frozen schedule, protected path, shadow, budgets and binding passed')


if __name__=='__main__':
    test(Path(sys.argv[1]).resolve())
