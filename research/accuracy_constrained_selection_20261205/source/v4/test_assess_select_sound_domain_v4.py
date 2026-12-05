#!/usr/bin/env python3
"""Regression tests for exact source-divisor domain classification."""
from fractions import Fraction
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assess_select_v4 as assessor


def test_exact_cancellation_hole_and_positive_control():
    h = Fraction(1, 2**54)
    h_text = format(float(h), ".60f").rstrip("0")
    one_minus_h_text = format(1 - h, ".60f").rstrip("0")
    divisor = f"(((x+1)+(({one_minus_h_text})-1))+({h_text}))"

    _, _, bad_divisors = assessor.parse_equation(f"(1/{divisor})")
    bad = assessor.divisor_domain(bad_divisors, f"(1/{divisor})")
    assert bad["status"] == "invalid"
    assert bad["divisors"][0]["status"] == "invalid_zero"
    assert bad["divisors"][0]["roots"] == [-1.0]
    assert bad["divisors"][0]["source_divisor"] in divisor

    positive = f"(1/({divisor}+({h_text})))"
    _, _, good_divisors = assessor.parse_equation(positive)
    good = assessor.divisor_domain(good_divisors, positive)
    assert good["status"] == "valid_proven"
    assert good["divisors"][0]["minimum_absolute_lower_bound"] == float(h)

    # Cancellation must not erase the hole in the original divisor tree.
    _, _, cancelled_divisors = assessor.parse_equation("(1/((x-1)/(x-1)))")
    cancelled = assessor.divisor_domain(cancelled_divisors, "(1/((x-1)/(x-1)))")
    assert cancelled["status"] == "invalid"
    assert any(d["status"] == "invalid_zero" and d["source_divisor"] == "x-1"
               for d in cancelled["divisors"])


def test_rounded_ast_equal_but_exact_literals_differ():
    equation = "1 / ((1.0 * 1.0000000000000001) - (1.0000000000000001 * 1.0))"
    _, _, divisors = assessor.parse_equation(equation)
    result = assessor.divisor_domain(divisors, equation)
    assert result["status"] == "invalid"
    assert result["divisors"][0]["status"] == "invalid_zero"
    assert result["divisors"][0]["source_divisor"] == "(1.0 * 1.0000000000000001) - (1.0000000000000001 * 1.0)"
    left, right = divisors[0][0].left, divisors[0][0].right
    assert assessor.exact_source_signature(left, equation) != assessor.exact_source_signature(right, equation)


if __name__ == "__main__":
    test_exact_cancellation_hole_and_positive_control()
    test_rounded_ast_equal_but_exact_literals_differ()
    print("source-divisor exact-proof and literal-identity regressions passed")
