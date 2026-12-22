import unittest
from fractions import Fraction

from witness import I, ONE, ZERO, Q, check, exp, log, sqrt, trig


def run_case(expr, target="x0", box=None):
    return check({"id": "fixture", "box": box or [[0.1, 1.8]],
                  "expression": expr, "target": target})


class Tests(unittest.TestCase):
    def test_strict_separation(self):
        r = run_case("0.4*x0+x0*x1-0.2*x1", "0.4*x0+sin(x0*x1)-0.2*x1", [[-.8, .8]] * 2)
        self.assertEqual(r["status"], "disproved")
        a, b = [tuple(map(int, r[k])) for k in ("candidate_bounds", "target_bounds")]
        self.assertTrue(a[1] < b[0] or b[1] < a[0])

    def test_identity_never_positive(self):
        for expr, target in [("x0", "x0"), ("(x0+x0)*0.2", "x0*0.4"),
                             ("sqrt(x0*x0)", "x0"),
                             ("-log(1/(1+x0))", "log(1+x0)"),
                             ("exp(log(x0))", "x0"),
                             ("cos(x0)*cos(x0)+sin(x0)*sin(x0)", "1")]:
            with self.subTest(expr=expr):
                self.assertEqual(run_case(expr, target)["status"], "unresolved")

    def test_roundoff_and_literal_semantics(self):
        self.assertEqual(run_case("x0+1e-40")["status"], "disproved")
        self.assertEqual(run_case("x0+1e-200")["status"], "unresolved")
        self.assertEqual(run_case("x0*0.20000000000000001", "x0*0.2")["status"], "unresolved")

    def test_invalid_or_unsupported(self):
        for expr in ["1/(x0-x0)", "sqrt(-x0)", "log(-x0)", "tan(x0)", "x1",
                     "x0.__class__", "sin(x0,1)", "foo()", "exp(1e308)",
                     "1e500", "1 ** x0", "x0+"]:
            with self.subTest(expr=expr):
                self.assertEqual(run_case(expr)["status"], "unresolved")
        self.assertEqual(check({"id": "missing", "target": "x0"})["status"], "unresolved")
        self.assertEqual(check(None)["status"], "unresolved")

    def test_signed_corners_outward(self):
        for i in range(-5, 6):
            for j in range(-5, 6):
                a, b = Fraction(i, 3), Fraction(j, 7)
                x, y = I.rational(i, 3), I.rational(j, 7)
                cases = [(a + b, x + y), (a - b, x - y), (a * b, x * y)]
                if j:
                    cases.append((a / b, x / y))
                for value, interval in cases:
                    self.assertLessEqual(interval.lo, value * Q)
                    self.assertLessEqual(value * Q, interval.hi)

    def test_special_values_contain_known_results(self):
        for interval, value in [(log(ONE), 0), (sqrt(ONE), 1), (exp(ZERO), 1),
                                (trig(ZERO, False), 0), (trig(ZERO, True), 1)]:
            self.assertTrue(interval.lo <= value * Q <= interval.hi)


if __name__ == "__main__":
    unittest.main()
