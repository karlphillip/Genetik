import math
import random
import subprocess
import sys
import unittest
from pathlib import Path

import mpmath as mp

from dataset import text
from polish import (
    classes,
    compact,
    evaluator,
    forms,
    linearize,
    neighbors,
    parse,
    pick,
    remove_small,
    render,
    same,
    solve,
)

LAW = "0.78*sin(0.7*x0*x1)*cos(0.52*x2)+0.4*cos(0.7*x0)"
CAND = "0.78000000000001*(cos(0.52*x2)*sin(0.69999999999999*(x0*x1)))+0.4*cos(0.70000000000001*x0)+1e-12"


def sample(n):
    rng = random.Random(44)
    t, p = parse(LAW)
    f = evaluator(t)
    xs = [[rng.uniform(-1, 1) for _ in range(3)] for _ in range(n)]
    return [(*x, f(x, p)) for x in xs]


class Contracts(unittest.TestCase):
    def test_safety(self):
        for source in ["eval('x')", "sin(x3)", "x1/x0", "1e10*x0", "0.1+0.2+0.3+0.4+0.5+0.6+0.7"]:
            with self.assertRaises((ValueError, SyntaxError)):
                parse(source)

    def test_guard(self):
        self.assertFalse(same(0.0, -0.0))
        x = neighbors(0.5)
        self.assertEqual(len(set(x)), 5)
        self.assertEqual(x[1], math.nextafter(0.5, 0))

    def test_ambiguity(self):
        a = {"p": [0.3], "expr": "a"}
        b = {"p": [0.4], "expr": "b"}
        self.assertEqual(pick([a, b], "old"), ("old", "ambiguous"))
        self.assertEqual(pick([a, a], "old"), ("a", "matched"))
        self.assertEqual(pick([], "old"), ("old", "miss"))

    def test_reverse(self):
        t, p = parse("0.5*sin(0.7*x0)*exp(-0.7*x1)+0.1")
        self.assertEqual(classes(p, True), [[0], [1, 2], [3]])
        f = linearize(t, [(0, 1), (1, 1), (1, -1), (2, 1)])
        with mp.workdps(40):
            q = list(map(mp.mpf, [0.5, 0.7, 0.1]))
            x = [mp.mpf(".6"), mp.mpf("-.21")]
            g = [mp.mpf(0)] * 3
            f(x, q)[1](mp.mpf(1), g)
            for i in range(3):
                exact = mp.diff(lambda z, i=i: f(x, q[:i] + [z] + q[i + 1 :])[0], q[i])
                self.assertLess(abs(g[i] - exact), mp.mpf("1e-35"))

    def test_prune(self):
        root, p = parse(CAND)
        t, q = compact(remove_small(root, p), p)
        self.assertEqual(len(q), len(p) - 1)
        self.assertEqual(forms(t)[0], t)
        self.assertEqual(len(forms(t)), 9)
        self.assertEqual(parse(render(t, q)), (t, q))

    def test_order(self):
        data = sample(128)
        self.assertEqual(solve(LAW, data)["choices"]["U"][1], "keep")
        r = solve(CAND, data)
        self.assertEqual(r["choices"]["U"][1], "matched")
        t, p = parse(r["choices"]["U"][0])
        fn = evaluator(t)
        self.assertTrue(all(same(fn(x, p), x[3]) for x in data))


def native(binary):
    data = sample(667)
    s = solve(CAND, data[:128])["choices"]["U"][0]
    raw = b"2\n" + text(data) + (LAW + "\n" + s + "\n").encode()
    got = subprocess.run([binary], input=raw, check=True, stdout=subprocess.PIPE, timeout=30)
    for line in got.stdout.decode().splitlines():
        if list(map(float, line.split()[2:])) != [128, 0, 256, 0, 256, 0, 27, 0]:
            raise ValueError("native smoke")
    print("native smoke passed")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        native(str(Path(sys.argv[1]).resolve()))
    else:
        unittest.main()
