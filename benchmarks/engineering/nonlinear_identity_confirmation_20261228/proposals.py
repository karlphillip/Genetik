"""Generate study candidates from the exported expression alone.

This is a numerical model change, not a semantics-preserving rewrite. The
caller must reparse, check limits and evaluate on training data before use.
No model fitting, target access, data access, or score-based selection here.
"""
import ast
import math
from fractions import Fraction
from canonical import form

RADII = (1e-14, 1e-12, 1e-10, 1e-8)


class Snap(ast.NodeTransformer):
    def __init__(self, radius, policy):
        self.radius = radius
        self.policy = policy

    def visit_Constant(self, node):
        x = float(node.value)
        if self.policy == 'offset':
            snapped = 0.
        elif self.policy == 'decimal':
            snapped = round(x, 2)
        elif self.policy == 'simple':
            snapped = float(Fraction(x).limit_denominator(32))
        else:
            raise ValueError('unknown policy')
        if abs(x-snapped) <= self.radius and abs(snapped) <= 2:
            return ast.copy_location(ast.Constant(value=snapped),node)
        return node

    def visit_BinOp(self, node):
        node = self.generic_visit(node)
        # Keep calls and products (including zero times a partial function).
        # Only remove neutral literal offsets. Re-score for signed zero.
        if isinstance(node.op, (ast.Add, ast.Sub)) and zero(node.right):
            return node.left
        if isinstance(node.op, ast.Add) and zero(node.left):
            return node.right
        return node


def zero(node):
    if isinstance(node, ast.UnaryOp):
        return zero(node.operand)
    return isinstance(node,ast.Constant) and node.value == 0


def proposals(expression, policy):
    form(expression)  # Check the supported syntax and bounds before rewriting.
    if policy not in ('simple','offset','decimal'):
        raise ValueError('unsupported policy')
    base = ast.parse(expression, mode='eval')
    seen = {ast.dump(base)}
    for radius in RADII:
        tree = Snap(radius,policy).visit(ast.parse(expression, mode='eval'))
        literal = ast.unparse(tree)
        form(literal)
        key = ast.dump(ast.parse(literal, mode='eval'))
        if key not in seen:
            seen.add(key)
            yield radius, literal
