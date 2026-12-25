import csv
import json
import tempfile
import unittest
from pathlib import Path

import run_reserved
import score_reserved
from decision import reserve_needed, select
from fresh import schedule


class RunnerContracts(unittest.TestCase):
    def test_schedule_is_balanced_and_disjoint(self):
        rows = list(schedule())
        self.assertEqual(len(rows), 120)
        seeds = [r[0] for r in rows]
        self.assertEqual(len(set(seeds)), 120)
        self.assertTrue(all(42517001 <= s <= 42517024 or 42518001 <= s <= 42518096 for s in seeds))
        for fam, count in ((0, 24), (1, 96)):
            subset = [r for r in rows if r[1] == fam]
            self.assertEqual(len(subset), count)
            self.assertEqual({r[3] for r in subset}, {0, 1, 2})
            self.assertEqual(sorted(__import__('collections').Counter(r[3] for r in subset).values()),
                             [count // 3] * 3)
            self.assertEqual(sorted(__import__('collections').Counter(r[4:] for r in subset).values()),
                             [count // 6] * 6)

    def test_trace_requires_exact_proposal_coverage_and_returns_only_target(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'trace.tsv'
            lines = [f'PROPOSAL\t{g}\t{j}' for g in range(1, 21) for j in range(46)]
            lines.append('RUN\texp_product3\tA\t6\t42518001\t0.5*exp((0.6*x0)*x1)+0.4*sin(0.7*x2)\tignored-assessment-fields')
            path.write_text('\n'.join(lines) + '\n')
            target = run_reserved.validate_trace(path, 42518001)
            self.assertTrue(target.startswith('0.5*exp('))
            self.assertNotIn('ignored-assessment-fields', target)
            path.write_text('\n'.join(lines[:-2] + lines[-1:]) + '\n')
            self.assertRaises(ValueError, run_reserved.validate_trace, path, 42518001)

    def test_slot_grid_and_status_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'slots.tsv'
            with path.open('w') as f:
                f.write('seed\tgeneration\trank\tleft\tright\tstatus\ttraining_mse\texpression\n')
                for g in range(1, 21):
                    for r in range(1, 9):
                        f.write(f'42518001\t{g}\t{r}\tx0\tx1\tok\t1\t(x0+x1)\n')
            self.assertEqual(len(run_reserved.validate_slots(path, 42518001)), 160)
            with path.open('a') as f:
                f.write('42518001\t1\t1\tx0\tx1\tok\t1\t(x0+x1)\n')
            self.assertRaises(ValueError, run_reserved.validate_slots, path, 42518001)

    def test_only_empty_or_guard_filtered_pool_is_admissible(self):
        self.assertTrue(run_reserved.documented_empty([], ''))
        self.assertTrue(run_reserved.documented_empty([{'status': 'invalid'}], ''))
        valid = [{'status': 'ok'}, {'status': 'ok'}]
        self.assertFalse(run_reserved.documented_empty(valid, 'invalid_start 1 1\n'))
        self.assertTrue(run_reserved.documented_empty(valid, 'invalid_start 1 1\ninvalid_start 2 1\n'))

    def test_decision_is_strictly_training_only_and_ties_keep_d(self):
        self.assertFalse(reserve_needed(1e-12))
        self.assertTrue(reserve_needed(1.0000000000000002e-12))
        self.assertEqual(select(1.0, 1.0), 'primary')
        self.assertEqual(select(2.0, 1.0), 'reserve')
        self.assertEqual(select(None, None), 'missing')

    def test_controls_preserve_intended_negative_equations(self):
        log = score_reserved.controls(1, 'log_radical', '0.5*log((x0+1.1))+0.6*sqrt((x1+1.2))+0.7')
        self.assertEqual([x[0] for x in log], ['wrong_affine', 'wrong_unshifted_affine'])
        self.assertIn('(0.5)*x0', log[1][1])
        log_spaced = score_reserved.controls(1, 'log_radical',
            '0.5*log(x0 + 1.1) + 0.6*sqrt(x1 + 1.2) + 0.7')[0][1]
        self.assertIn('(0.5)', log_spaced)
        exp = score_reserved.controls(2, 'exp_product3', '0.5*exp((0.6*x0)*x1)+0.4*sin(0.7*x2)')
        self.assertEqual(exp[0][0], 'wrong_linearized_exp')
        self.assertIn('*(1+(', exp[0][1])
        self.assertIn('*x0*x1)', exp[0][1])
        exp_spaced = score_reserved.controls(2, 'exp_product3',
            '0.5*exp(0.6*x0*x1) + 0.4*sin(0.7*x2)')[0][1]
        self.assertIn('0.5', exp_spaced)

    def test_failure_is_recorded_and_not_retried(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / 'out'; out.mkdir()
            cwd = root / 'job'; cwd.mkdir()
            bad = root / 'fail.sh'
            bad.write_text('#!/bin/sh\nexit 9\n')
            bad.chmod(0o755)
            meter = run_reserved.Meter(out, 60, 120)
            with self.assertRaises(RuntimeError):
                meter.run([bad], cwd, cwd / 'stdout', cwd / 'stderr', 2, 5, 'failure')
            events = [json.loads(x) for x in meter.ledger.read_text().splitlines()]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]['returncode'], 9)
            self.assertEqual(events[0]['label'], 'failure')


if __name__ == '__main__':
    unittest.main()

class FamilyLabelCorrection(unittest.TestCase):
    def test_family_labels_come_from_integer_schedule_and_preserve_rows(self):
        from correct_family_metadata import correct
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            schedule = root / 'schedule.tsv'
            selection = root / 'selection.tsv'
            out = root / 'corrected.tsv'
            schedule.write_text('seed\tfamily\n42517001\t0\n42518001\t1\n')
            selection.write_text('seed\tfamily\td_expression\n42517001\texp_product3\ta\n42518001\texp_product3\tb\n')
            result = correct(selection, schedule, out)
            self.assertEqual([r['family'] for r in result], ['log_radical', 'exp_product3'])
            self.assertEqual([r['d_expression'] for r in result], ['a', 'b'])
            self.assertIn('42517001\texp_product3\ta', selection.read_text())


class ScorerBindings(unittest.TestCase):
    def test_baseline_and_reserve_scores_bind_to_their_selection_columns(self):
        from score_reserved import selected_training_mse
        row = {"d_training_mse": "0.25", "p_selected_training_mse": "0.125",
               "r_selected_training_mse": "0.5"}
        self.assertEqual(selected_training_mse(row, "D"), 0.25)
        self.assertEqual(selected_training_mse(row, "P"), 0.125)
        self.assertEqual(selected_training_mse(row, "R"), 0.5)
