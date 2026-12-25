import unittest
from analyze_results import expr_complexity, holm, p_sign


class AnalysisContracts(unittest.TestCase):
    def test_exact_paired_sign_test(self):
        self.assertEqual(p_sign(20, 0), 2 / (2 ** 20))
        self.assertEqual(p_sign(0, 0), 1.0)

    def test_holm_adjustment(self):
        got = holm([("a", 0.000001), ("b", 0.0002)])
        self.assertAlmostEqual(got["a"], 0.000002)
        self.assertAlmostEqual(got["b"], 0.0002)

    def test_serialized_expression_size(self):
        self.assertEqual(expr_complexity("a + 2.0 * sin(x0)"), (6, 4))


if __name__ == "__main__":
    unittest.main()
