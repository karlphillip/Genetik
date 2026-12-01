#!/usr/bin/env python3
"""Corrected retrospective witness check preserving source-level divisors."""
import ast
import hashlib
import json
from pathlib import Path

import sympy as sp

HERE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
X = sp.Symbol("x")
TARGET = (3 - 2 * X) / (4 + X)
OLD = json.loads((HERE / "outputs/offline-assessment.json").read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_tree(text):
    return ast.parse(text.replace("x0", "x"), mode="eval").body


def tree_symbols(node, occurrences, divisors):
    """Assign constants once in whole-tree order; retain divisor AST nodes."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        idx = len(occurrences)
        occurrences.append((idx, -float(node.operand.value)))
        return sp.Symbol(f"k{idx}")
    if isinstance(node, ast.Constant) and isinstance(node.value, (float, int)):
        idx = len(occurrences)
        occurrences.append((idx, float(node.value)))
        return sp.Symbol(f"k{idx}")
    if isinstance(node, ast.Name) and node.id == "x":
        return X
    if isinstance(node, ast.BinOp):
        left = tree_symbols(node.left, occurrences, divisors)
        right = tree_symbols(node.right, occurrences, divisors)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            divisors.append((len(divisors), node.right))
            return left / right
    raise ValueError(f"unsupported tree node: {ast.dump(node)}")


def exact_assignment(start_values, witness, variables):
    names = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6}
    supplied = {names[k]: sp.sympify(v, locals={"sqrt": sp.sqrt}) for k, v in witness["coefficients"].items()}
    assert set(supplied) == set(range(7))
    # Signed literal tokens are enumerated by occurrence, independently of AST node ids.
    by_occurrence = {i: value for i, value in supplied.items()}
    sub = {variables[i]: by_occurrence[i] for i in range(7)}
    assert all(sp.ask(sp.Q.real(v)) is True for v in by_occurrence.values())
    assert all(sp.ask(sp.Q.nonnegative(v + 8)) is True and sp.ask(sp.Q.nonnegative(8 - v)) is True for v in by_occurrence.values())
    return sub, by_occurrence


def no_root_on_closed_interval(expr):
    num, den = sp.fraction(sp.together(expr))
    num = sp.Poly(num, X, extension=True)
    den = sp.Poly(den, X, extension=True)
    return num.count_roots(-1, 1) == 0 and den.count_roots(-1, 1) == 0


def minimum_absolute(expr):
    """Exact candidate set for min |rational polynomial| on [-1,1]."""
    expr = sp.cancel(expr)
    candidates = [-1, 1]
    numerator = sp.together(expr).as_numer_denom()[0]
    candidates.extend(root for root in sp.solve(numerator, X) if root.is_real is True and sp.N(root) >= -1 and sp.N(root) <= 1)
    deriv = sp.diff(expr, X)
    for root in sp.solve(sp.together(deriv).as_numer_denom()[0], X):
        if root.is_real is True and sp.N(root) >= -1 and sp.N(root) <= 1:
            candidates.append(root)
    values = [sp.simplify(sp.Abs(expr.subs(X, c))) for c in candidates]
    return min(values, key=lambda value: float(sp.N(value, 30)))


def assess_saved_witness(result):
    # Both runs share the frozen generation-zero input equation.
    raw = json.loads((HERE / "frozen-program/runs" / result["run_id"] / "stdout.bin").read_text())
    tree = parse_tree(raw["input_equation"])
    occurrences, divs = [], []
    full = tree_symbols(tree, occurrences, divs)
    assert len(occurrences) == 7
    variables = [sp.Symbol(f"k{i}") for i in range(7)]
    witness = result["selected_coordinates_can_represent_target_with_other_literals_fixed"]["witness"]
    substitution, coefficients = exact_assignment(raw["starting_literals"], witness, variables)
    node_to_ordinal = {node: i for i, node in enumerate(raw["literal_indices"])}
    selected_ordinals = {node_to_ordinal[node] for node in result["adjustable_literal_node_indices"]}
    if result["arm"] == "always_rank_aware_lm":
        for i in set(range(7)) - selected_ordinals:
            fixed_binary64 = sp.Rational(float(raw["starting_literals"][i]))
            assert sp.simplify(coefficients[i] - fixed_binary64) == 0, (i, coefficients[i], fixed_binary64)
    assert sp.cancel(full.subs(substitution) - TARGET) == 0
    divisor_records = []
    for divisor_number, divisor_node in divs:
        # Rebuild using an AST-node-to-global-symbol map derived from the full tree.
        mapping = {}
        count = [0]

        def bind(n):
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant):
                mapping[id(n)] = variables[count[0]]; count[0] += 1
            elif isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                mapping[id(n)] = variables[count[0]]; count[0] += 1
            elif isinstance(n, ast.BinOp): bind(n.left); bind(n.right)
            elif isinstance(n, ast.UnaryOp): bind(n.operand)
        bind(tree)

        def rebuild(n):
            if id(n) in mapping: return mapping[id(n)]
            if isinstance(n, ast.Name) and n.id == "x": return X
            if isinstance(n, ast.BinOp):
                a, b = rebuild(n.left), rebuild(n.right)
                if isinstance(n.op, ast.Add): return a+b
                if isinstance(n.op, ast.Sub): return a-b
                if isinstance(n.op, ast.Mult): return a*b
                if isinstance(n.op, ast.Div): return a/b
            raise ValueError(ast.dump(n))

        source_divisor = sp.cancel(rebuild(divisor_node).subs(substitution))
        minimum = minimum_absolute(source_divisor)
        valid = no_root_on_closed_interval(source_divisor)
        divisor_records.append({"division_ordinal": divisor_number, "substituted_source_divisor": str(source_divisor), "minimum_absolute_value_on_closed_minus1_to_1": str(minimum), "no_zero_on_closed_interval": valid})
        assert valid
    return {"arm": result["arm"], "witness_coefficients": witness["coefficients"], "bounds": [-8, 8], "all_witness_coefficients_in_bounds": True, "fixed_literals_match_exact_starting_binary64": True, "identity_with_target": True, "source_divisors": divisor_records}


def regression(start_a, start_b, witness_a, witness_b, expected):
    # (x-a)/(x-b), with source-level divisor x-b retained after cancellation.
    start = {"a": sp.Rational(float(start_a)), "b": sp.Rational(float(start_b))}
    witness = {"a": sp.Integer(witness_a), "b": sp.Integer(witness_b)}
    original_divisor = X - sp.Symbol("b")
    substituted = sp.cancel(original_divisor.subs(witness))
    accepted = no_root_on_closed_interval(substituted)
    assert accepted is expected
    assert sp.cancel(((X-sp.Symbol("a"))/(X-sp.Symbol("b"))).subs(witness) - 1) == 0
    return {"tree": "(x-a)/(x-b)", "starting_literals": {"a": str(start["a"]), "b": str(start["b"])}, "proposed_witness": {"a": str(witness["a"]), "b": str(witness["b"])}, "reduced_expression": "1 wherever defined", "substituted_source_divisor": str(substituted), "minimum_absolute_value_on_closed_minus1_to_1": str(minimum_absolute(substituted)), "accepted": accepted}


def main():
    assessed = [assess_saved_witness(x) for x in OLD["results"]]
    rejected = regression(2, 2, 0, 0, False)
    accepted = regression(0, 0, 2, 2, True)
    result = {
        "method": "Substitute the complete exact witness, including exact rational encodings of fixed binary64 literals, into every original source-level divisor before interval analysis. Reject if any original divisor has a zero on closed [-1,1], even if algebraic cancellation removes it from the simplified expression.",
        "source_sha256": sha(Path(__file__)),
        "historical_assessor_source_sha256": OLD["assessor_source_sha256"],
        "historical_output_sha256": sha(HERE / "outputs/offline-assessment.json"),
        "saved_witnesses": assessed,
        "cancellation_regressions": {"reject_domain_zero": rejected, "accept_domain_safe": accepted},
    }
    (OUT / "assessment.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
