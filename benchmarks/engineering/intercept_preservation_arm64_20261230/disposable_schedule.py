#!/usr/bin/env python3
"""Deterministic 18-case, nonscheduled qualification panel."""
import importlib.util
import itertools
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
def make(fixture_path):
    s=importlib.util.spec_from_file_location("fixture", fixture_path)
    m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
    orders=["".join(p) for p in itertools.permutations("NSU")]
    result=[]
    for i,(case,family,grid) in enumerate(m.schedule(test=True)):
        result.append({"case":case,"family":family,"grid":grid,
                       "draw":m.seed_for(case,"smoke")%840,"order":orders[i%len(orders)]})
    return result

if __name__ == "__main__":
    import sys
    print(json.dumps(make(Path(sys.argv[1])),indent=2,sort_keys=True))
