import ast
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import diagnose as d
import stage_probes as stage

LOG = 'log_radical'
EXP = 'exp_product3'


class Diagnosis(unittest.TestCase):
    def test_scaled_argument_and_reordering(self):
        a = d.shape('0.4*log(2*x0+2.2)+0.3*sqrt(4*x1+4.8)+0.2', LOG)
        b = d.shape('0.2+0.6*sqrt(x1+1.2)+0.4*log(x0+1.1)', LOG)
        for k in ('sqrt_weight', 'log_weight', 'log_shift', 'sqrt_shift'):
            self.assertEqual(a[k], b[k])
        self.assertAlmostEqual(float(a['bias']-b['bias']), .4*math.log(2))

    def test_sine_sign_and_bias(self):
        a = d.shape('0.01+(-0.3)*sin(-0.6*x2)+0.4*exp((x1*x0)*0.7)', EXP)
        b = d.shape('0.4*exp(0.7*x0*x1)+0.3*sin(0.6*x2)', EXP)
        self.assertEqual(float(a.pop('bias')), .01)
        self.assertEqual(b.pop('bias'), 0)
        self.assertEqual(a, b)

    def test_bad_arguments(self):
        for arg in ('x1+1', 'x0+x1', 'x0-0.1', 'x0*x0', 'x0/x0', 'x0/0'):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                d.shape(f'1*log({arg})+1*sqrt(x1+1)', LOG)

    def test_wrong_calls(self):
        for expr in ('1*exp(x0*x1)+1*exp(x2)', '1*exp(x0+x1)+1*sin(x2)',
                     '1*exp(x0*x1)+1*cos(x2)', '1*exp(x0*x1)+1*sin(x2+1)'):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                d.shape(expr, EXP)

    def test_no_cancellation_across_hole(self):
        expr = '0.5*exp((-1.4*x0)/(-2/x1))+0.6*sin(.4*x2)'
        self.assertTrue(d.zero_divisions(expr))
        self.assertFalse(d.zero_divisions('exp((x0*x1)/2)'))
        with self.assertRaises(ValueError):
            d.shape(expr, EXP)

    def test_literal_semantics(self):
        p = d.polynomial(ast.parse('0.1+0.2-0.3', mode='eval').body)
        self.assertEqual(p[()], d.Q(1, 2**55))

    def test_wrong_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'file'
            p.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'digest'):
                d.read_archive(p)

    def test_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root/'out'
            with patch.object(stage, 'read', return_value=stage.ANCHOR):
                stage.stage(root, output)
                with self.assertRaises(FileExistsError):
                    stage.stage(root, output)
            self.assertEqual((output/'base.cpp').read_text(), stage.ANCHOR)
            for name in ('gradient', 'step', 'both'):
                text = (output/(name+'.cpp')).read_text()
                self.assertEqual('gradientTolerance' in text, name != 'step')
                self.assertEqual('stepTolerance' in text, name != 'gradient')
                self.assertEqual(text.count(stage.ANCHOR), 1)


if __name__ == '__main__':
    unittest.main()
