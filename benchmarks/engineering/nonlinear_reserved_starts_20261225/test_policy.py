from collections import Counter
import csv
import json
import math
from pathlib import Path
import unittest
from decision import reserve_needed, select
from fresh import schedule
from prepare import edit

BASE=Path(__file__).parent


class PolicyTests(unittest.TestCase):
    def test_exact_gate(self):
        self.assertFalse(reserve_needed(1e-12))
        self.assertTrue(reserve_needed(math.nextafter(1e-12,math.inf)))
        self.assertEqual(select(1e-12, 0), 'primary')
        self.assertEqual(select(1.0,1.0), 'primary')
        self.assertEqual(select(1.0,0.9), 'reserve')
        self.assertEqual(select(1.0,2.0), 'primary')

    def test_absence(self):
        self.assertEqual(select(None,None),'missing')
        self.assertEqual(select(None,1.),'reserve')
        self.assertEqual(select(1.,None),'primary')

    def test_bad_values(self):
        for v in (float('nan'),float('inf'),-1.):
            self.assertRaises(ValueError,select,v,0)
            self.assertRaises(ValueError,select,1.,v)

    def test_strict_stage(self):
        for v in ('aa','aabbccaa'):
            self.assertRaises(ValueError,edit,v,'bb' if v=='aa' else 'aa','x')

    def test_schedule(self):
        records=list(schedule())
        self.assertEqual(len(records),120)
        self.assertEqual(len({s for seed,*_ in records for s in
                               (seed,seed+0x10000,seed+0x20000,seed+0x30000)}),480)
        with (BASE/'schedule.tsv').open() as f:
            self.assertEqual(list(csv.reader(f,delimiter='\t'))[1:],
                             [list(map(str,r)) for r in records])
        for family,n in enumerate((24,96)):
            rows=[r for r in records if r[1]==family]
            self.assertEqual(len(rows),n)
            self.assertEqual(Counter(r[3] for r in rows),{i:n//3 for i in range(3)})
            self.assertEqual(sorted(Counter(r[4:] for r in rows).values()),[n//6]*6)

    def test_archived_decisions(self):
        summary=json.loads((BASE/'results/summary.json').read_text())
        self.assertEqual(summary['D+P']['hits_24'],69)
        self.assertEqual(summary['D+R']['hits_24'],64)
        self.assertEqual(summary['D+P']['over_six'],['31418012'])
        with (BASE/'results/losses.tsv').open() as f:
            records=list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual([r['winning_A_fit'] for r in records],list('2212'))
        self.assertEqual([int(r['identical_start_occurrences_in_P']) for r in records],[0,20,20,8])


if __name__=='__main__':
    unittest.main()
