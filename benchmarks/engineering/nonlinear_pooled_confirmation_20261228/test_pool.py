import unittest
from unittest.mock import patch

from analyze import adjust, unperturbed
from canonical import form
from runner import run_arm


class Pool(unittest.TestCase):
    def simulate(self, scores):
        calls = []
        def score(expr):
            calls.append(expr)
            return dict(l2=scores[expr], status='residual' if expr == 'reject' else 'admitted')

        def propose(expr, policy):
            self.assertEqual(expr, 'base')
            yield 1e-14, 'reject'
            yield 1e-12, policy

        with patch('runner.proposals', propose):
            result = run_arm('base', 'U', score)
        self.assertEqual(calls, ['base', 'reject', 'simple', 'reject', 'decimal'])
        return result['source']

    def test_strict_order(self):
        for a, r, d, winner in [(1., 1., 1., 'A'), (2., 1., 1., 'R'), (2., 1., .5, 'D'),
                                 (2., 1., .9999999999999999, 'D'), (.1, 1., 2., 'A')]:
            self.assertEqual(self.simulate(dict(base=a, simple=r, decimal=d, reject=0.)), winner)

    def test_refusal(self):
        self.assertEqual(run_arm(None, 'U', lambda _: self.fail())['source'], '-')

    def test_grid_check(self):
        x = '0.5*sin(0.6250000001*x1*x2)+0.75*exp(0.625*x0)'
        self.assertEqual(unperturbed(x, 4), form(x.replace('0.6250000001', '0.625')))
        for literal in ('0.625', '0.62500000001', '0.612345678'):
            with self.assertRaises(ValueError):
                unperturbed(x.replace('0.6250000001', literal), 4)

    def test_holm(self):
        tests = {a: dict(exact_p=v) for a, v in zip('ARD', (.021, .002, .02))}
        adjust(tests)
        self.assertEqual([tests[a]['holm_p'] for a in 'ARD'], [.04, .006, .04])
