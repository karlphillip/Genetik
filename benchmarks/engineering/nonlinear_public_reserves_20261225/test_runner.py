"""Non-campaign contracts. No generator calls or scheduled searches."""
import csv
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
import runner
import analysis

HERE=Path(__file__).parent
BIN=Path(sys.argv.pop(1)).resolve()


class Contracts(unittest.TestCase):
    def test_scoring_contract(self):
        rows=[]
        for seed,family,*_ in runner.schedule():
            for a in 'BDPR':
                loss='0' if a=='P' or family=='log_radical' else '1'
                rows.append(dict(seed=seed,arm=a,status='success',stage='primary',cpu='1',
                    axis='1',corners='1',train=loss,interpolation=loss,wide=loss))
        self.assertTrue(analysis.analyze(rows)['numerical_gate'])
        rows[2]['wide']='inf'
        self.assertFalse(analysis.analyze(rows)['numerical_gate'])
        rows[2]['wide']='0'
        rows[2]['corners']='0'
        self.assertFalse(analysis.analyze(rows)['numerical_gate'])
        with self.assertRaises(ValueError):
            analysis.analyze(rows[:-1])
        rows[0]['corners']='1'
        rows[0]['cpu']='6.001'
        with self.assertRaises(ValueError):
            analysis.analyze(rows)

    def test_schedule(self):
        plan=list(runner.schedule())
        with (HERE/'schedule.tsv').open() as f:
            self.assertEqual(list(csv.reader(f,delimiter='\t'))[1:],[list(map(str,r)) for r in plan])
        self.assertEqual(len(plan),120)
        self.assertEqual(len({r[0]+j*65536 for r in plan for j in range(4)}),480)
        self.assertEqual(Counter(r[2] for r in plan),{'-':24,'01':32,'02':32,'12':32})
        for family,n in [('log_radical',24),('exp_product3',96)]:
            group=[r for r in plan if r[1]==family]
            self.assertEqual(Counter(r[4] for r in group),{o:n//24 for o in runner.ORDER})
            self.assertEqual(sorted(Counter(r[3] for r in group).values()),[n//3]*3)

    def test_reject_bad_id(self):
        self.assertNotEqual(subprocess.run([BIN/'fixtures','train','42517001'],capture_output=True).returncode,0)

    def test_corners(self):
        inp='sqrt(1.1 - (x0*x1))\nexp(x0*x1)\n'
        out=subprocess.check_output([BIN/'fixtures','probe','3'],input=inp,text=True)
        self.assertEqual(out,'1\t0\n1\t1\n')

    def test_cli_and_protected_paths(self):
        data=''.join(f'{(i%8-4)/8}\t{((i//8)%8-4)/8}\t{(i%8+i//8%8-8)/8+(i%3)*.001}\n'
                     for i in range(128))
        for a in 'BDPR':
            process=subprocess.run([BIN/'public_probe',a,'117'],input=data,text=True,
                preexec_fn=runner.limit,capture_output=True,timeout=22,check=True)
            rec=[r.split('\t') for r in process.stdout.splitlines()]
            runner.verify(rec,a,117)
            with self.assertRaises(ValueError):
                runner.verify(rec,a,118)
            if a=='B':
                self.assertGreater(int(runner.one(rec,'SEARCH')[4]),0)
            else:
                bad=rec+[['FIT','reserve','1','2','0','0','129','2','1','stop','x0']]
                with self.assertRaises(ValueError):
                    runner.verify(bad,a,117)


if __name__=='__main__':
    unittest.main()
