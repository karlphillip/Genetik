"""Run with the pinned coefficient-tolerance source directory as argument."""
import sys
import unittest
from pathlib import Path

import reconcile as audit
import stage


class Audit(unittest.TestCase):
    def test_strict_argument(self):
        self.assertEqual(audit.term('exp(0.5*x1*x0)'), 'exp')
        self.assertEqual(audit.term('sin(-x2)'), 'sin')
        for s in ['exp(x0*x1+1)', 'exp(x0/(1/x1))', 'exp(0*x0*x1)', 'sin(x0-x2)']:
            self.assertEqual(audit.term(s), '')

    def test_positive_domain(self):
        self.assertEqual(audit.term('log(x0+1.5)'), 'log')
        self.assertEqual(audit.term('sqrt(2*x1+1)'), 'sqrt')
        self.assertEqual(audit.term('log(x0-0.1)'), '')
        self.assertEqual(audit.term('log(1.0+x1)'), '')

    def test_slot_order(self):
        self.assertEqual(audit.node_count('exp((-1.3)*x0*x1)'), 6)
        self.assertEqual(audit.node_count('sin(x2)'), 2)

    def test_edit_once(self):
        self.assertEqual(stage.edit('abc', 'b', 'd'), 'adc')
        for original in ('aaa','xyz'):
            self.assertRaises(ValueError,stage.edit,original,'a','b')

    def test_archived_partitions(self):
        records = audit.read(Path(__file__).parent/'results'/'stages.tsv')
        self.assertEqual(len(records), 72)
        ids = lambda k: {int(r['seed']) for r in records if int(r[k])}
        exponential = {int(r['seed']) for r in records if r['family']=='exp_product3'}
        self.assertEqual(exponential - ids('product_proposals'),
                         {31418002,31418010,31418012,31418017,31418022,31418025,31418029})
        self.assertEqual(exponential & ids('product_proposals'), exponential & ids('exp_generations'))
        self.assertEqual(exponential & ids('exp_generations'), exponential & ids('usable_slots'))
        self.assertEqual(ids('usable_slots') - ids('matching_starts'),
                         {31417018,31418013,31418015,31418021,31418023})
        self.assertEqual(ids('matching_starts'), ids('matching_winning_start'))
        self.assertEqual(ids('matching_starts'), ids('qualified'))
        self.assertEqual(ids('raw_hit') - ids('qualified'), {31418013,31418021})


if __name__ == '__main__':
    audit.helpers(Path(sys.argv.pop(1)))
    unittest.main()
