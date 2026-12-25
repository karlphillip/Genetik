import math
import unittest

import analyze
import postprocess


class AnalysisContracts(unittest.TestCase):
    def test_exact_paired_sign_test(self):
        self.assertEqual(analyze.sign_p(0, 0), 1.0)
        self.assertEqual(analyze.sign_p(10, 0), 2 / 1024)
        self.assertEqual(analyze.sign_p(5, 5), 1.0)

    def test_bootstrap_is_paired_and_deterministic(self):
        values = [1, 0, -1, 1]
        self.assertEqual(analyze.paired_bootstrap(values), analyze.paired_bootstrap(values))
        self.assertEqual(analyze.paired_bootstrap([0] * 8), [0.0, 0.0])

    def test_controls_preserve_family_composition_without_fitting(self):
        log_target = '0.5*log(x0 + 1.1) + 0.6*sqrt(x1 + 1.2) + 0.7'
        log_control = postprocess.replace_calls(log_target, {'log': lambda x:x, 'sqrt': lambda x:x})
        self.assertEqual(log_control, '0.5 * (x0 + 1.1) + 0.6 * (x1 + 1.2) + 0.7')
        exp_target = '0.5*exp(0.6*x0*x1) + 0.7*sin(0.8*x2)'
        exp_control = postprocess.replace_calls(exp_target, {'exp': lambda x: __import__('ast').BinOp(
            left=__import__('ast').Constant(1), op=__import__('ast').Add(), right=x)})
        self.assertEqual(exp_control, '0.5 * (1 + 0.6 * x0 * x1) + 0.7 * sin(0.8 * x2)')


if __name__ == '__main__': unittest.main()
