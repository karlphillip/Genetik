"""Create a separate diagnostic build. Never edit the original evidence or the driver in place."""
from hashlib import sha256
from pathlib import Path
import sys

source, dest = map(Path, sys.argv[1:])
blob = source.read_bytes()
if sha256(blob).hexdigest() != "ec527cb2caa85fc2c92ec26d51898694805594f32328a0836bf105210a4dd243":
    raise ValueError("unexpected public_compare.cpp")
code = blob.decode()


def edit(old, new):
    global code
    if code.count(old) != 1:
        raise ValueError(old)
    code = code.replace(old, new)


# Current HEAD already selects the right training field. Add an independent
# reporter-only check AFTER the timer and after selection. Never recompute
# acceptance or update the public TrainingObjective here.
edit("        const auto b=interp->measure(e).loss,", """        const auto replay=train->measure(e).loss;
        if (replay.state()!=FitnessState::Valid || !std::isfinite(trainMse) ||
            replay.score()!=trainMse)
            throw std::runtime_error("selected expression and training score disagree");
        const auto b=interp->measure(e).loss,""")
# Keep the inclusive work and CPU measurements distinct from sub-work.
# Emit disjoint work fields. Use -1 for the unavailable F sub-timer.
edit("            proposalUnits=fitted.workUnits-fitted.refitWork;", """            if (fitted.refitWork > fitted.workUnits)
                throw std::runtime_error("refit work exceeds total");
            proposalUnits=fitted.workUnits-fitted.refitWork;""")
edit("            proposalUnits=fitted.workUnits;\n", "")
edit("        refitCpu=proposalCpu;", """        refitCpu=-1.0; // F proposalCpu includes refit, no independent timer.
        if (proposalUnits+refitWork>available)
            throw std::runtime_error("F work allowance exceeded");""")
with dest.open("x", encoding="utf-8") as out:
    out.write(code)
