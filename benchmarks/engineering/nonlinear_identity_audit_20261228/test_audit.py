import math
import unittest
from canonical import form, diagnostic, steps
from proposals import proposals
from fractions import Fraction


class Structure(unittest.TestCase):
    def test_real_regrouping(self):
        self.assertEqual(form('0.5*sin(0.7*x0*x1)+cos(x2)'),
                         form('cos(-x2) - 0.5*sin(-(x1*x0)*0.7)'))

    def test_nested(self):
        self.assertEqual(form('sin(0.5*cos(x0-x1))'),
                         form('sin(cos(x1-x0)*0.5)'))
        self.assertNotEqual(form('exp(x0+x1)'),form('exp(x0)+exp(x1)'))

    def test_split_argument(self):
        self.assertFalse(diagnostic('cos(x0)*x1','cos(x0*x1)')['core_shape'])
        self.assertFalse(diagnostic('sin(x0+x2)','sin(x0+x1)')['core_shape'])
        self.assertNotEqual(form('cos(x0-x1)'),form('cos(x0+x1)'))

    def test_offset(self):
        d = diagnostic('1e-17+sin(x0)','sin(x0)')
        self.assertTrue(d['core_key_equal'] and d['extra_offset'])
        self.assertFalse(d['full_key_equal'])
        self.assertFalse(diagnostic('sin(x0+1e-17)','sin(x0)')['core_shape'])

    def test_next(self):
        neighbor = math.nextafter(0.5, 1.)
        self.assertEqual(steps(Fraction(0.5),Fraction(neighbor)),1)
        d = diagnostic(f'{neighbor}*sin(x0)','0.5*sin(x0)')
        self.assertEqual(d['max_steps'],1)
        self.assertFalse(d['full_key_equal'])

    def test_domain_and_input(self):
        self.assertNotEqual(form('0*log(x0)'), form('0'))
        self.assertNotEqual(form('sqrt(x0)*sqrt(x0)'),form('x0'))
        for expression in ['1/x0', 'x100', 'eval(x1)', 'sin(x0,x1)', 'True', '1e500']:
            with self.assertRaises(ValueError):
                form(expression)

    def test_coefficient_sign(self):
        d = diagnostic('cos(x0-x1)', 'cos(x0+x1)')
        self.assertTrue(d['core_shape'])
        self.assertFalse(d['core_key_equal'])
        self.assertEqual(d['max_abs_error'],2)


class Policy(unittest.TestCase):
    def test_simple(self):
        expr='1e-13 + (0.6250000000000003 * cos(0.500000000000002*(x0*x1)))'
        out=list(proposals(expr,'simple'))
        self.assertLessEqual(len(out),4)
        self.assertEqual(form(out[-1][1]),form('.625*cos(.5*x0*x1)'))
        self.assertNotEqual(form(list(proposals(expr,'offset'))[-1][1]),form(out[-1][1]))
        self.assertNotEqual(form(list(proposals(expr,'decimal'))[-1][1]),form(out[-1][1]))

    def test_preserve_partial_call(self):
        out=list(proposals('1e-13*log(x0)','simple'))
        self.assertIn('log(x0)',out[-1][1])

    def test_no_target(self):
        self.assertEqual(list(proposals('0.48395356687508739*exp(x1)','simple')),[])
        with self.assertRaises(ValueError):
            list(proposals('sin(x1)','unknown'))

    def test_literal_semantics(self):
        # A proposed double approximating 1/3 is a binary64 literal.
        out=list(proposals('0.33333333333334*sin(x1)','simple'))
        self.assertEqual(form(out[0][1]),form('0.3333333333333333*sin(x1)'))
        self.assertNotEqual(Fraction(1/3),Fraction(1,3))


if __name__ == '__main__':
    unittest.main()
