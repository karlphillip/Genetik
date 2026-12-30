"""Cross-check instrumented code over saved training inputs only."""

import gzip
import json
import subprocess
import sys
from pathlib import Path

from panel import check_source, packet, require

_, panel, src, binary, results = sys.argv
folder = Path(src).resolve()
check_source(panel, folder)
body, ids = packet(folder)
reference = Path(results) / panel / "native" / "out.jsonl.gz"
test = subprocess.run(
    [binary], input=body, capture_output=False, stdout=subprocess.PIPE, timeout=180, check=True
)
raw = gzip.decompress(reference.read_bytes())
for case, left, right in zip(ids, raw.splitlines(), test.stdout.splitlines(), strict=True):
    a, b = json.loads(left), json.loads(right)
    del a["cpu"], b["cpu"]
    require(a == b, ("instrumented difference", case))
print(panel, len(ids), "instrumented traces match")
