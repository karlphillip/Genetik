"""Copy the pinned proposal and refit functions into a standalone diagnostic."""
from pathlib import Path
import hashlib
import sys

src, dst = map(Path, sys.argv[1:])
driver = (src / "quadratic_confirmation_driver.cpp").read_bytes()
fixture = (src / "compact_api_probe_confirmation.cpp").read_bytes()
if (hashlib.sha256(driver).hexdigest() != "5bba9fc6dfc74b9043734eb7fec7c95e0020dbdabea8f266d10afd6184f4a66d" or
        hashlib.sha256(fixture).hexdigest() != "1afb9e78062cac71c8c665d69015129dbd8591a9cac15d76e6b8fa68a578557f"):
    raise ValueError("unexpected evidence revision")
source = driver.decode().split("struct Trace {", 1)[0]
marker = "    std::vector<std::size_t> selected;"
if source.count(marker) != 1:
    raise ValueError("unexpected builder")
source = source.replace("struct PolyProposal {", "bool tryFactoring = false;\nstruct PolyProposal {")
source = source.replace(marker, """    if (tryFactoring) {
        auto factored = quadratic_probe::tryPair(basis, coefficients, ranked, hasIntercept,
                                                  dimensions, problem.limits());
        if (factored && genetik_constructive_detail::expressionAllowedBy(*factored, grammar, problem.limits())) {
            out.expression = std::move(factored);
            out.status = "factored";
            return out;
        }
    }
""" + marker)
with dst.open("x") as out:
    out.write('#include "factor.hpp"\n' + source + '\n} // namespace\n#include "probe.cpp"\n')
