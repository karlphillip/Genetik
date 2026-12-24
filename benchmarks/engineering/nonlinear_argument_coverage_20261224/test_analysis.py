import unittest
from analyze_support import parse_calls
class ExactComponentTests(unittest.TestCase):
    def test_constant_values_are_parameterized_but_operator_shape_is_preserved(self):
        target=parse_calls('0.4*x0 + sin(0.7*x0*x1)')
        candidate=parse_calls('-2*x0 + sin(-1.25*x0*x1)')
        other=next(x for x in target if x[0]=='sin')
        self.assertIn(other, [x for x in candidate if x[0]=='sin'])
    def test_split_arguments_do_not_count_as_one_interaction(self):
        target=next(x for x in parse_calls('sin(x0*x1)') if x[0]=='sin')
        split=[x for x in parse_calls('sin(x0)+sin(x1)') if x[0]=='sin']
        self.assertFalse(any(x[1]==target[1] for x in split))
    def test_argument_operator_change_is_detected(self):
        target=next(x for x in parse_calls('sin(x0*x1)') if x[0]=='sin')
        self.assertNotEqual(target[1],next(x for x in parse_calls('sin(x0+x1)') if x[0]=='sin')[1])
class RetainedTraceTests(unittest.TestCase):
    def test_paired_searches_preserve_results_and_rng(self):
        import json, pathlib
        root=pathlib.Path(__file__).parent/'results'
        summary=json.loads((root/'pair_summary.json').read_text())
        self.assertEqual(summary['completed_pairs'],9)
        self.assertEqual(summary['search_calls_counted'],20)
        self.assertTrue(all(x['fixed_work_equivalent'] for x in summary['pairs']))
        for p in summary['pairs']:
            stem=f"{p['workload']}-{p['dataset_seed']}"
            control=(root/f'{stem}-control.txt').read_text().splitlines()
            traced=(root/f'{stem}-trace.txt').read_text().splitlines()
            c=next(x for x in control if x.startswith('RUN\t')).split('\t')
            t=next(x for x in traced if x.startswith('RUN\t')).split('\t')
            self.assertTrue(all(a==b for i,(a,b) in enumerate(zip(c,t)) if i not in (12,13)))
            self.assertEqual(next(x for x in control if x.startswith('RNGSTATE\t')),
                             next(x for x in traced if x.startswith('RNGSTATE\t')))
            self.assertEqual([x for x in control if x.startswith('STAGE\t')],
                             [x for x in traced if x.startswith('STAGE\t')])
            self.assertEqual(sum(x.startswith('PROPOSAL\t') for x in traced),920)
            self.assertEqual(sum(x.startswith('GENRESULT\t') for x in traced),20)
    def test_exact_target_call_shapes_are_separately_reported(self):
        import json, pathlib
        rows=json.loads((pathlib.Path(__file__).parent/'results/exact_component_analysis.json').read_text())
        self.assertEqual(len(rows),9)
        self.assertTrue(all(not any(x['proposals_component_hits']) for x in rows))

if __name__ == '__main__':
    unittest.main()
