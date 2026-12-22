"""Optional high-precision randomized sanity check (requires mpmath)."""
import random
import mpmath as mp

from witness import I, Q, Unknown, exp, log, sqrt, trig

mp.mp.dps = 160


def exact_float(x):
    n, d = x.as_integer_ratio()
    return mp.mpf(n) / d


def inside(interval, value, label):
    lo, hi = mp.mpf(interval.lo) / Q, mp.mpf(interval.hi) / Q
    if not lo <= value <= hi:
        raise AssertionError((label, mp.nstr(value, 40), mp.nstr(lo, 40), mp.nstr(hi, 40)))


def main():
    rng = random.Random(301122)
    checks = skipped = 0
    for _ in range(500):
        x, y = rng.uniform(-20, 20), rng.uniform(-20, 20)
        a, b = I.literal(x), I.literal(y)
        X, Y = exact_float(x), exact_float(y)
        for result, exact, name in ((a + b, X + Y, "add"), (a - b, X - Y, "sub"),
                                    (a * b, X * Y, "mul")):
            inside(result, exact, name)
            checks += 1
        if y:
            inside(a / b, X / Y, "div")
            checks += 1
    for _ in range(1000):
        x = rng.uniform(-700, 700)
        try:
            inside(exp(I.literal(x)), mp.exp(exact_float(x)), "exp")
            checks += 1
        except Unknown:
            skipped += 1
        x = rng.uniform(-1e6, 1e6)
        inside(trig(I.literal(x), False), mp.sin(exact_float(x)), "sin")
        inside(trig(I.literal(x), True), mp.cos(exact_float(x)), "cos")
        checks += 2
        x = 10 ** rng.uniform(-50, 300)
        inside(log(I.literal(x)), mp.log(exact_float(x)), "log")
        inside(sqrt(I.literal(x)), mp.sqrt(exact_float(x)), "sqrt")
        checks += 2
    print(f"{checks} randomized enclosures contained 160-digit references; {skipped} safe unresolved cases")


if __name__ == "__main__":
    main()
