#!/usr/bin/env python3
"""Offline regression and evidence-integrity checks for correction-v1."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
OLD_SOURCE = HERE / "source/offline_assess.py"
OLD_OUTPUT = HERE / "outputs/offline-assessment.json"
assert hashlib.sha256(OLD_SOURCE.read_bytes()).hexdigest() == "2f2588b460efe21e32720f178d9fe2ac67f4c3db7dbc237fab1800a35cc90093"
assert hashlib.sha256(OLD_OUTPUT.read_bytes()).hexdigest() == "5a3fe8d4646535b35c4ce364e5f47f21b93b566ffaca5fe84674ae0b942e45ce"
subprocess.run([sys.executable, str(OUT / "assess_source_divisors.py")], check=True, stdout=subprocess.DEVNULL)
result = json.loads((OUT / "assessment.json").read_text())
assert result["historical_assessor_source_sha256"] == "2f2588b460efe21e32720f178d9fe2ac67f4c3db7dbc237fab1800a35cc90093"
assert result["historical_output_sha256"] == "5a3fe8d4646535b35c4ce364e5f47f21b93b566ffaca5fe84674ae0b942e45ce"
for saved in result["saved_witnesses"]:
    assert saved["all_witness_coefficients_in_bounds"] and saved["fixed_literals_match_exact_starting_binary64"] and saved["identity_with_target"]
    assert saved["source_divisors"] == [{"division_ordinal": 0, "substituted_source_divisor": "x + 4", "minimum_absolute_value_on_closed_minus1_to_1": "3", "no_zero_on_closed_interval": True}]
reg = result["cancellation_regressions"]
assert reg["reject_domain_zero"]["accepted"] is False and reg["reject_domain_zero"]["minimum_absolute_value_on_closed_minus1_to_1"] == "0"
assert reg["accept_domain_safe"]["accepted"] is True and reg["accept_domain_safe"]["minimum_absolute_value_on_closed_minus1_to_1"] == "1"
print("corrected source-divisor assessment valid: 2 saved witnesses and 2 cancellation regressions")
