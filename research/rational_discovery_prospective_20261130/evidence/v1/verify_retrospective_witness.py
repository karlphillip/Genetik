#!/usr/bin/env python3
"""Independently verify the A/96103 real-coefficient tree witness offline."""
import ast
import base64
import csv
import hashlib
import json
import re
import zlib
from pathlib import Path

import sympy as sp

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "frozen/runs/campaign-task_A-96103-ordinary_lm/outputs/candidate_outputs.json"
raw_run = RUN.read_bytes()
winner = json.loads(raw_run)[0]
trace = zlib.decompress(base64.b64decode(winner["trace_compressed_b64"])).decode()

# Pull the original generation-zero initialized tree and its corresponding fit record
# directly from the preserved trace bytes, rather than from an edited report.
init_lines = [line[len("TRACE_EVENT init "):] for line in trace.splitlines()
              if line.startswith("TRACE_EVENT init ")]
tree = next(s for s in init_lines if "(((-3.3845445049335865) + x0)" in s
            and "5.8895605771711104" in s)
fit0 = next(line for line in trace.splitlines()
            if line.startswith("TRACE_PREP generation=0 origin=0 before=" + tree + " after="))
fit1 = next(line for line in trace.splitlines()
            if line.startswith("TRACE_PREP generation=1 origin=2 before=" + tree + " after="))
assert "stop=minimum_step calls=1 improved=0" in fit0
assert "stop=minimum_step calls=1 improved=0" in fit1

# Parse the original tree and bind constants by their literal occurrence order.
py_tree = ast.parse(tree.replace("x0", "x"), mode="eval").body
symbols = {"x"}

def shape(node):
    if isinstance(node, ast.Name):
        return "x" if node.id == "x" else "unexpected-name"
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return "C"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        if isinstance(node.operand, ast.Constant):
            return "C"
        return ("neg", shape(node.operand))
    if isinstance(node, ast.BinOp):
        op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}.get(type(node.op))
        assert op is not None
        return (op, shape(node.left), shape(node.right))
    raise AssertionError(f"unexpected syntax node: {ast.dump(node)}")

expected_shape = ("-", "x", ("/", ("*", ("+", "C", "x"),
                  ("+", ("*", ("*", "C", "C"), "C"), "x")),
                  ("*", ("-", ("*", "C", "C"), "x"), "C")))
assert shape(py_tree) == expected_shape

constants = []
def collect_constants(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        constants.append(node)
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        if isinstance(node.operand, ast.Constant):
            constants.append(node)
        else:
            collect_constants(node.operand)
    elif isinstance(node, ast.BinOp):
        collect_constants(node.left)
        collect_constants(node.right)
collect_constants(py_tree)
assert len(constants) == 7

x = sp.Symbol("x")
sqrt3 = sp.sqrt(3)
witness = [3 - 2*sqrt3, 3 + 2*sqrt3, sp.Integer(1), sp.Integer(1),
           sp.Integer(1), sp.Integer(-4), sp.Integer(-1)]
assert all(sp.simplify(v.subs(x, x)) == v for v in witness)
assert sp.simplify(witness[0] + witness[1] - 6) == 0
assert sp.simplify(witness[0] * witness[1] + 3) == 0
# Since 1 < sqrt(3) < 2, the first two witnesses lie strictly within [-1, 7].
assert sp.simplify(witness[0] > -1) is sp.true and sp.simplify(witness[0] < 3) is sp.true
assert sp.simplify(witness[1] > 3) is sp.true and sp.simplify(witness[1] < 7) is sp.true
assert all(sp.simplify(v >= -8) is sp.true and sp.simplify(v <= 8) is sp.true
           for v in witness)

replacements = {}
for node, value in zip(constants, witness):
    replacements[id(node)] = value

def symbolic(node):
    if id(node) in replacements:
        return replacements[id(node)]
    if isinstance(node, ast.Name):
        return x
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -symbolic(node.operand)
    if isinstance(node, ast.BinOp):
        a, b = symbolic(node.left), symbolic(node.right)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
    raise AssertionError(ast.dump(node))

expr = sp.cancel(symbolic(py_tree))
target = (3 - 2*x) / (4 + x)
assert sp.cancel(expr - target) == 0

# Check each source-level divisor on the closed domain. The tree has one division.
divisions = []
def collect_divisions(node):
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Div): divisions.append(node.right)
        collect_divisions(node.left)
        collect_divisions(node.right)
collect_divisions(py_tree)
assert len(divisions) == 1
denom = sp.Poly(sp.expand(symbolic(divisions[0])), x)
assert denom.degree() == 1
at_minus_one = denom.eval(-1)
at_plus_one = denom.eval(1)
assert at_minus_one == 3 and at_plus_one == 5
assert at_minus_one > 0 and at_plus_one > 0

# Verify saved fit metadata and compute the unchanged pre-fit tree's training MSE
# with binary64 evaluation only (no optimization/refitting).
assert winner["equation"] != tree
assert "training_mse" in winner
rows = list(csv.DictReader((ROOT / "inputs/task_A-training.csv").open(newline="")))
compiled = compile(tree.replace("x0", "x"), "<frozen-tree>", "eval")
mse = sum((eval(compiled, {"__builtins__": {}}, {"x": float(r["x"])} ) - float(r["y"]))**2
          for r in rows) / len(rows)
fit_loss = float(re.search(r"loss=([0-9.]+)", fit0).group(1))
assert f"{mse:.6f}" == f"{fit_loss:.6f}"
assert fit0.split(" after=", 1)[0].split(" before=", 1)[1] == tree
assert fit0.split(" after=", 1)[1].split(" loss=", 1)[0] == tree
assert fit1.split(" after=", 1)[0].split(" before=", 1)[1] == tree
assert fit1.split(" after=", 1)[1].split(" loss=", 1)[0] == tree

result = {
    "classification": "retrospective real-coefficient witness",
    "task": "A", "seed": 96103, "observed_generation": 0,
    "pre_fit_tree": tree,
    "pre_fit_tree_sha256": hashlib.sha256(tree.encode()).hexdigest(),
    "source_candidate_output_sha256": hashlib.sha256(raw_run).hexdigest(),
    "source_trace_sha256": hashlib.sha256(trace.encode()).hexdigest(),
    "literal_occurrences_in_order": ["a", "b", "c", "d", "e", "f", "g"],
    "coefficient_witness": {
        "a": "3 - 2*sqrt(3)", "b": "3 + 2*sqrt(3)", "c": "1",
        "d": "1", "e": "1", "f": "-4", "g": "-1"},
    "coefficient_bounds": "all seven occurrences are within [-8,8]",
    "identity": "exactly (3 - 2*x)/(4 + x)",
    "original_divisor_count": 1,
    "original_divisor_after_witness": "4 + x; endpoint values 3 and 5, hence positive on [-1,1]",
    "generation_zero_fit_stop": "minimum_step", "generation_zero_loss_attempts": 1,
    "generation_zero_improved": False, "generation_zero_expression_unchanged": True,
    "generation_zero_training_mse_trace_rounded": fit_loss,
    "generation_zero_training_mse_binary64_recomputed": mse,
    "generation_one_matching_snapshot": True,
    "frozen_binary64_winner": winner["equation"],
    "frozen_binary64_winner_heldout_normalized_rmse": 0.05328961592603893,
    "frozen_assessor_historical_witnessed_topology_count": 0,
    "interpretation": "Frozen assessor did not establish this witness; the exact retrospective check establishes that this generation-zero topology could express the target within bounds. The frozen binary64 fitted winner and its held-out score are unchanged."
}
out = ROOT / "retrospective-witness-A-96103.json"
out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps({"status": "valid", "result": str(out),
                  "mse": mse, "tree_sha256": result["pre_fit_tree_sha256"]}, sort_keys=True))
