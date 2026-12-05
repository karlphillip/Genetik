#!/usr/bin/env python3
"""Additive offline freeze/score/aggregate after the pinned freeze-stage import error."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import assess_select_v2 as assess_select
sys.modules['assess_select']=assess_select
_structural=assess_select.structural_assessment
_cache={}
def _cached_structure(equation,task,reference):
    key=(equation,task,reference)
    if key not in _cache:_cache[key]=_structural(equation,task,reference)
    return _cache[key]
assess_select.structural_assessment=_cached_structure
import bounded_dispatch
bounded_dispatch.select=assess_select.select
bounded_dispatch.score=assess_select.score
bounded_dispatch.rows=assess_select.rows
bounded_dispatch.parse_equation=assess_select.parse_equation
bounded_dispatch.divisor_domain=assess_select.divisor_domain
if __name__=='__main__': bounded_dispatch.main()
