import os, subprocess
import unittest
from pathlib import Path
from canonical import form

HERE=Path(__file__).resolve().parent
BIN=Path(os.environ.get('GENETIK_FIXTURES','/tmp/nonlinear-id-build/fixtures'))

class FrozenSchedule(unittest.TestCase):
    def test_schedule_is_balanced_and_seeded(self):
        rows=[]
        for i in range(240):
            f=subprocess.check_output([BIN,'meta',str(i),'-'],text=True).strip().split('\t')
            self.assertEqual(int(f[0]),i); self.assertEqual(len(f),8)
            rows.append(f)
        self.assertEqual(len({r[4] for r in rows}),240)
        self.assertEqual(len({r[5] for r in rows}),240)
        self.assertEqual(len({r[6] for r in rows}),240)
        for family in range(6):
            subset=rows[family*40:(family+1)*40]
            self.assertEqual(len(subset),40)
            for regime in range(5): self.assertEqual(sum(r[2]==subset[regime*8][2] for r in subset),8)
        self.assertEqual(sum(r[2]=='dyadic' for r in rows),48)
        self.assertEqual(sum(r[2]=='simple_fraction' for r in rows),48)

    def test_wrong_laws_are_not_identity(self):
        controls=[
            ('0.5*sin(x0)','0.5000000000000001*sin(x0)'),
            ('0.5*sin(x0)+0.25*cos(x1)','0.5*sin(x0)'),
            ('0.5*sin(x0*x1)','0.5*sin(x0+x1)'),
            ('log(x0+1.1)','log(x0+1.1000000000000003)'),
        ]
        for target,candidate in controls: self.assertNotEqual(form(target),form(candidate))

    def test_fit_tsv_field_boundary(self):
        line='accepted\t2415\t2\t44\t0\t0\t70\t((x0 + 1))'
        fields=line.split('\t',7)
        self.assertEqual(len(fields),8)
        self.assertEqual(list(map(int,fields[1:7])),[2415,2,44,0,0,70])
        self.assertEqual(fields[7],'((x0 + 1))')

    def test_parse_rejection_has_fixed_score_schema(self):
        rows=subprocess.check_output([BIN,'train','2','-'],text=True)
        p=subprocess.run([BIN,'score','-','unsupported_division(x0)'],input=rows,
                         text=True,capture_output=True,check=True)
        self.assertEqual(len(p.stdout.strip().split('\t')),5)

if __name__=='__main__': unittest.main()
