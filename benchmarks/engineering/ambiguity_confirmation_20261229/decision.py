"""Prespecified paired endpoints. No held-out diagnostics enter training."""

import math

from dataset import check


def exact(w, l):
    n = w + l
    return min(1.0, sum(math.comb(n, k) for k in range(min(w, l) + 1)) * 2 / (2**n))


def holm(pair):
    i, j = sorted(range(2), key=pair.__getitem__)
    out = [0.0, 0.0]
    out[i] = min(1.0, 2 * pair[i])
    out[j] = max(pair[j], out[i])
    return out


def sections(result):
    return {
        f"{panel}_{kind}": [v for v in result if v["panel"] == panel and v["kind"] == kind]
        for kind in ("continuous", "grid", "adjacent")
        for panel in ("familiar", "transfer")
    }


def summarize_panel(result, stats):
    blocks = sections(result)
    complete = len(result) == 256
    check(
        (complete and [len(b) for b in blocks.values()] == [64, 64, 32, 32, 32, 32])
        or (len(result) == 8 and sum(map(len, blocks.values())) == 8),
        "strata",
    )
    summary = {k: stats(group) for k, group in blocks.items()}
    for kind in ["continuous", "grid", "adjacent"]:
        summary[kind] = stats([v for v in result if v["kind"] == kind])
    summary["all"] = stats(result)
    criteria = {}
    for arm in "UGH":
        pairs = [
            summary[key][arm]["proof_vs_o"][:2]
            for key in ("familiar_continuous", "transfer_continuous")
        ]
        raw = [exact(*pair) for pair in pairs]
        adjusted = holm(raw)
        net = [w - l for w, l in pairs]
        losses = {
            m: [
                v["case"]
                for v in result
                if v["arms"] and v["arms"]["O"][m] and not v["arms"][arm][m]
            ]
            for m in ["proof", "strict"]
        }
        wrong = summary["all"][arm]["wrong_changes"]
        criteria[arm] = {
            "primary": arm == "G",
            "net": net,
            "p": raw,
            "holm_within_policy": adjusted,
            "lost": losses,
            "unverified": wrong,
            "outcome_criteria": complete
            and min(net) >= 6
            and sum(net) >= 16
            and max(adjusted) < 0.05
            and not any(losses.values())
            and not wrong,
        }
    summary["criteria"] = criteria
    summary["different_guards"] = [
        r["case"] for r in result if r["arms"] and r["arms"]["G"] != r["arms"]["H"]
    ]
    near = [r for r in result if r["kind"] == "adjacent"]
    summary["near_grid"] = {
        "n": len(near),
        "collisions": [r["case"] for r in near if r["control"]["bits"][0] == 128],
        "selected": {a: [r["case"] for r in near if a in r["control"]["selected"]] for a in "OUGH"},
    }
    return summary
