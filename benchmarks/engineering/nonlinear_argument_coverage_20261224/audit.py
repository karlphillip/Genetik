"""Offline diagnostic on the pinned nonlinear proposal archive. No expression execution."""
import argparse
import ast
import collections
import functools
import hashlib
import pathlib
import re
import subprocess

REF = "fec7d48342e081314035a360cc64a17eaf7210b6"
PREFIX = "benchmarks/engineering/nonlinear_structure_audit_20261224"
DIGEST = "9cea784a89d060d24ff8d7fce7e6e967889bc8d3b41a71ce0618aac4a1f35f0f"
OPS = {ast.Add: "+", ast.Mult: "*", ast.Sub: "-", ast.Div: "/"}
UNARY = {"sin", "cos", "log", "sqrt", "exp"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(n):
    if isinstance(n, ast.Name) and re.fullmatch("x[0-9]+", n.id):
        return (n.id,)
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        require(isinstance(n.operand, ast.Constant), "nonliteral minus")
        n = n.operand
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return ("c",)
    if isinstance(n, ast.BinOp):
        return OPS[type(n.op)], parse(n.left), parse(n.right)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        require(n.func.id in UNARY and len(n.args) == 1 and not n.keywords, "unknown call")
        return n.func.id, parse(n.args[0])
    raise ValueError(ast.dump(n))


@functools.lru_cache(maxsize=25000)
def tree(s):
    return parse(ast.parse(s, mode="eval").body)


def walk(t, depth=1):
    yield t, depth
    for child in t[1:]:
        yield from walk(child, depth + 1)


@functools.lru_cache(maxsize=50000)
def height(t):
    return 1 + max((height(x) for x in t[1:]), default=0)


@functools.lru_cache(maxsize=50000)
def form(t, mode):
    # These are resemblance keys only. Never transform or evaluate a fitted tree.
    if mode == "ordered":
        return t
    op = t[0]
    children = [form(x, mode) for x in t[1:]]
    if mode == "signed" and op == "-" and children[1] == ("c",):
        op = "+"
    if op in ("+", "*"):
        if mode in ("ac", "signed"):
            children = [z for x in children for z in (x[1:] if x[0] == op else [x])]
        children.sort()
    return (op, *children)


def metrics(expr, call):
    nodes = list(walk(expr))
    hits = {}
    for mode in ("ordered", "swap", "ac", "signed"):
        hits[mode] = any(form(x, mode) == form(call, mode) for x, _ in nodes)
    locations = [(x, d) for x, d in nodes if form(x, "ac") == form(call[1], "ac")]
    hits["arg"] = bool(locations)
    # Adding one unary node increases the deepest path through this site by one.
    hits["wrap"] = len(nodes) < 31 and any(d + height(x) <= 8 for x, d in locations)
    return hits


def sites(t):
    """Eligible arithmetic sites independent of any reference. Keep repeated positions."""
    nodes = list(walk(t))
    if len(nodes) >= 31:
        return []
    choices = []
    for x, depth in nodes:
        if len(x) != 3 or depth + height(x) > 8:
            continue
        kinds = {y[0] for y, _ in walk(x)}
        if not kinds.intersection(UNARY) and any(k.startswith("x") for k in kinds):
            choices.append(x)
    return choices


def adapted_sites(t):
    """Allow a scale or a shift before wrapping. Bare variables now qualify."""
    nodes = list(walk(t))
    choices = []
    if len(nodes) > 28:
        return choices
    for x, depth in nodes:
        if depth + height(x) + 1 > 8:
            continue
        kinds = {y[0] for y, _ in walk(x)}
        if not kinds.intersection(UNARY) and any(k.startswith("x") for k in kinds):
            choices.extend([(op, x, ("c",)) for op in ("+", "*")])
    return choices


def controls():
    def compare(expr, target="sin(0.7*x0*x1)"):
        return metrics(tree(expr), tree(target))
    require(compare("sin(-1*x0*x1)")["ordered"], "ignore literal values")
    m = compare("sin(x1*(x0*0.2))")
    require(m["swap"] and not m["ordered"], "swap")
    m = compare("sin(1.0*(x0*x1))")
    require(m["ac"] and not m["swap"], "association")
    m = compare("log(x0-0.1)", "log(x0+1.1)")
    require(m["signed"] and not m["ac"], "signed shift")
    require(not compare("log(1.0-x0)", "log(x0+1.1)")["signed"], "direction")
    require(not compare("sin(x0)+sin(x1)")["ac"], "split")
    require(not compare("sin(x0+x1)")["ac"], "wrong operation")
    require(not compare("sin(1*x0*x2)")["ac"], "wrong variable")
    require(compare("1*(x1*x0)")["wrap"], "available argument")
    require(not compare("cos("*5 + "1*x0*x1" + ")"*5)["wrap"], "depth")
    require(not sites(tree("1.0+2.0")), "constant-only site")
    require(len(sites(tree("cos(x0*x1)"))) == 1, "arithmetic site")
    require(len(sites(tree("cos(x0)+x1"))) == 0, "nonlinear subtree")
    require(len(adapted_sites(tree("x0"))) == 2, "scale or shift")
    require(not adapted_sites(tree("sin("*6 + "x0" + ")"*6)), "adapter depth")
    require(len(adapted_sites(tree("sin("*5 + "x0" + ")"*5))) == 2, "boundary")
    full = "x0"
    for _ in range(4):
        full = f"({full}+{full})"
    require(not compare(full, "sin(x0)")["wrap"], "nodes")


def read(directory, path):
    if directory:
        return (directory / path).read_bytes()
    return subprocess.check_output(["git", "show", f"{REF}:{PREFIX}/{path}"])


def archive(directory):
    manifest = read(directory, "SHA256SUMS")
    require(hashlib.sha256(manifest).hexdigest() == DIGEST, "wrong input manifest")
    files = {}
    for line in manifest.decode().splitlines():
        digest, name = line.split("  ./")
        if not name.endswith(("-trace.txt", "-control.txt")):
            continue
        data = read(directory, name)
        require(hashlib.sha256(data).hexdigest() == digest, name)
        files[name] = [row.split("\t") for row in data.decode().splitlines()]
    require(len(files) == 18, "file count")
    for path in sorted(files):
        if not path.endswith("-trace.txt"):
            continue
        traced = files[path]
        control = files[path.replace("-trace.txt", "-control.txt")]
        def stable(lines):
            for f in lines:
                if f[0] == "RUN":
                    yield f[:11] + f[14:]
                elif f[0] in ("STAGE", "RNGSTATE"):
                    yield f
        require(list(stable(traced)) == list(stable(control)), path)
        yield traced


def main(directory):
    controls()
    print("workload seed call ordered swap ac signed arg wrap new_direct new_either valid_members_ac initial_ac final_ac")
    totals = collections.Counter()
    summary = []
    examples = []
    for lines in archive(directory):
        by = collections.defaultdict(list)
        for f in lines:
            by[f[0]].append(f)
        run, = by["RUN"]
        require(len(by["RNGSTATE"]) == 1 and len(by["RNGSTATE"][0][1].split()) >= 624, "rng")
        require([(f[1], f[2]) for f in by["GENRESULT"]] ==
                [(str(i), "committed") for i in range(1, 21)], "generations")
        require(len(by["INITIAL"]) == 48, "initial")
        p = by["PROPOSAL"]
        require(len(p) == 920 and {(int(f[1]), int(f[2])) for f in p} ==
                {(1 + i // 46, i) for i in range(920)}, "offspring IDs")
        for f in p:
            t = tree(f[9])
            require((sum(1 for _ in walk(t)), height(t)) == (int(f[7]), int(f[8])), "tree sizes")
        members = by["MEMBER"]
        require(len(members) in (0, 1008), "missing rows")
        calls = [x for x, _ in walk(tree(run[5])) if x[0] in UNARY]
        require(calls and len(set(x[0] for x in calls)) == len(calls), "target")
        totals["offspring"] += len(p)
        totals["member_rows"] += len(members)
        # Score hypothetical unary insertions at every eligible arithmetic site.
        # The target is used only after site enumeration. No model is run or fitted.
        events = collections.Counter()
        expected = 0.0
        unique = set()
        direct, either = collections.Counter(), collections.Counter()
        for f in p:
            expr = tree(f[9])
            options = sites(expr)
            extended = adapted_sites(expr)
            observed = [metrics(expr, call) for call in calls]
            if any(m["swap"] for m in observed):
                examples.append((run[1], run[4], f[1], f[2], f[9]))
            eligible = [call for call, m in zip(calls, observed) if not m["ac"]]
            matching = [(x, c[0]) for x in options for c in eligible
                        if form(x, "ac") == form(c[1], "ac")]
            extra = [(x, c[0]) for x in extended for c in eligible
                     if form(x, "ac") == form(c[1], "ac")]
            direct.update({op for _, op in matching})
            either.update({op for _, op in matching + extra})
            events["either"] += int(bool(matching or extra))
            events["adapted"] += int(bool(extra))
            events["extended_edits"] += len(extended) * len(UNARY)
            events["extended_hits"] += len(extra)
            if options or extended:
                events["expected_either"] += ((len(matching) + len(extra)) /
                                              ((len(options) + len(extended)) * len(UNARY)))
            if matching:
                unique.add(expr)
            require(bool(matching) == any(m["wrap"] and not m["ac"] for m in observed),
                    "site filter disagrees with direct count")
            events["possible"] += int(bool(matching))
            events["eligible"] += int(bool(options))
            events["sites"] += len(options)
            events["hits"] += len(matching)
            if options:
                expected += len(matching) / (len(options) * len(UNARY))
        summary.append((run[1], run[4], events["possible"], len(unique), events["eligible"],
                        events["sites"], events["hits"], round(expected, 4), events["adapted"], events["either"],
                        round(events["expected_either"], 4)))
        totals.update(events)
        totals["distinct_per_run"] += len(unique)
        totals["expected_uniform"] += expected
        for call in calls:
            results = [metrics(tree(f[9]), call) for f in p]
            counts = {k: sum(m[k] for m in results) for k in results[0]}
            valid = sum(metrics(tree(f[5]), call)["ac"] for f in members if f[3] == "1")
            initial = sum(metrics(tree(f[2]), call)["ac"] for f in by["INITIAL"])
            final = int(metrics(tree(run[27]), call)["ac"])
            totals.update(counts)
            print(run[1], run[4], call[0], *counts.values(), direct[call[0]], either[call[0]],
                  valid if members else "NA", initial, final)
    print("workload seed possible distinct_shapes site_bearing sites matching_edits expected adapted either expected_either")
    for row in summary:
        print(*row)
    print("workload seed generation proposal_id swapped_match_expression")
    for row in examples:
        print(*row)
    totals["expected_uniform"] = round(totals["expected_uniform"], 4)
    totals["expected_either"] = round(totals["expected_either"], 4)
    print("totals", dict(totals))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=pathlib.Path, help="Local copy of pinned audit directory")
    main(parser.parse_args().input_dir)
