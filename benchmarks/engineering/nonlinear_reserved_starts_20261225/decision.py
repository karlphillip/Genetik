"""Deployment-independent replay rule. Only training MSE and availability enter."""
import math

TRIGGER = 1e-12


def check_loss(value):
    if value is not None and not (math.isfinite(value) and value >= 0):
        raise ValueError("invalid training MSE")


def reserve_needed(primary):
    check_loss(primary)
    return primary is None or primary > TRIGGER


def select(primary, reserve):
    check_loss(reserve)
    if reserve_needed(primary) and reserve is not None and (primary is None or reserve < primary):
        return "reserve"
    return "primary" if primary is not None else "missing"
