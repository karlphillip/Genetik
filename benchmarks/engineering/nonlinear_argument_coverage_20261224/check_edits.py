"""Cross-check by rebuilding each hypothetical tree and measuring it from the root."""
import argparse
import collections
import itertools
from pathlib import Path

from audit import UNARY, archive, form, require, tree


def enumerate_edits(t):
    # Yield the full edited expression and the unary call inserted.
    if len(t) == 1:
        variables = t[0].startswith("x")
        pure = True
    else:
        variables = False
        pure = len(t) == 3
        for i in range(1, len(t)):
            for child, call, method in enumerate_edits(t[i]):
                yield t[:i] + (child,) + t[i + 1:], call, method
            variables |= has_variable(t[i])
            pure &= arithmetic(t[i])
    if pure and variables:
        for op in sorted(UNARY):
            if len(t) == 3:
                yield (op, t), (op, t), "direct"
            for binary in ("+", "*"):
                call = (op, (binary, t, ("c",)))
                yield call, call, "adapted"


def has_variable(t):
    return t[0].startswith("x") or any(has_variable(c) for c in t[1:])


def arithmetic(t):
    return len(t) != 2 and all(arithmetic(c) for c in t[1:])


def measure(t):
    n, d = 1, 1
    for x in t[1:]:
        size, depth = measure(x)
        n += size
        d = max(d, depth + 1)
    return n, d


def calls(t):
    if len(t) == 2:
        yield form(t, "ac")
    for x in t[1:]:
        yield from calls(x)


def main(directory):
    expected = Path(__file__).with_name("audit.txt").read_text().splitlines()
    start = next(i for i, line in enumerate(expected) if "site_bearing" in line) + 1
    print("workload seed edits direct_events either_events all_calls_events full_tree_events batches_all_direct batches_all_either")
    for lines, summary in itertools.zip_longest(archive(directory), expected[start:start + 9]):
        run, = [f for f in lines if f[0] == "RUN"]
        target = tree(run[5])
        wanted = set(calls(target))
        total = collections.Counter()
        pools = {m: collections.defaultdict(set) for m in ("direct", "either")}
        for f in lines:
            if f[0] != "PROPOSAL":
                continue
            t = tree(f[9])
            existing = set(calls(t))
            absent = wanted - existing
            require(absent, "original tree already has every call")
            for batch in pools.values():
                batch[f[1]].update(existing)
            hits = set()
            for edited, call, method in enumerate_edits(t):
                n, d = measure(edited)
                if n > 31 or d > 8:
                    continue
                total["edits"] += 1
                if form(call, "ac") not in absent:
                    continue
                hits.update((method, "either"))
                pools["either"][f[1]].add(form(call, "ac"))
                if method == "direct":
                    pools["direct"][f[1]].add(form(call, "ac"))
                if wanted.issubset(calls(edited)):
                    hits.add("all")
                if form(target, "ac") == form(edited, "ac"):
                    hits.add("full")
            total.update(hits)
        a = summary.split()
        require((run[1], run[4], total["direct"], total["either"]) ==
                (a[0], a[1], int(a[2]), int(a[9])), "edit reachability disagrees")
        fields = ("edits", "direct", "either", "all", "full")
        print(run[1], run[4], *(total[k] for k in fields),
              *(sum(wanted <= seen for seen in p.values()) for p in pools.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path)
    main(parser.parse_args().input_dir)
