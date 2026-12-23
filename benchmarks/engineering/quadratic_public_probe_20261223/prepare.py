"""Build a benchmark-local variant from the exact published standalone header."""
import hashlib
import sys
from pathlib import Path

src, dst = map(Path, sys.argv[1:])
raw = src.read_bytes()
if hashlib.sha256(raw).hexdigest() != "8f459525a8eff379e8cd3eb7791b8181ebc1adc5ebaba15961f3b8b7fe391c61":
    raise ValueError("unexpected quadratic_fitter.hpp")
s = raw.decode()


def replace(old, new):
    global s
    if s.count(old) != 1:
        raise ValueError(old)
    s = s.replace(old, new)


# A subtree cannot be deeper than its eventual parent. Keep original limits
# throughout, including in Expression::withConstant after factorization.
replace("    auto constructionLimits = limits;\n"
        "    constructionLimits.maxDepth = std::max(limits.maxDepth, limits.maxNodes);",
        "    const auto& constructionLimits = limits;")
replace("        scaffold = detail::build(features, selected, modelCoefficients, dimensions, limits);",
        "        try { scaffold = detail::build(features, selected, modelCoefficients, dimensions, limits); }\n"
        "        catch (const std::length_error&) { scaffold.reset(); }")

# Native RegressionProblem validates and copies all input rows at construction.
# Limit this experiment to its unweighted MSE objective and a <=64-column basis.
replace("#include <vector>", "#include <vector>\n#include <typeinfo>")
s = s[:s.index("inline bool finiteTraining")] + s[s.index("} // namespace detail"):]
replace("if (!detail::finiteTraining(problem) || !config.maximumWorkUnits ||",
        "if (!dimensions || problem.trainingRows().empty() || typeid(problem) != typeid(RegressionProblem) ||\n"
        "        problem.objective().loss != RegressionLoss::MeanSquaredError || !config.maximumWorkUnits ||")
replace("if (std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Add)",
        "if (limits.maxAbsConstant < 1.0 ||\n"
        "        std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Add)")
replace("dimensions > config.maximumDimensions)", "dimensions > config.maximumDimensions || dimensions > 9)")
replace("    const auto features = detail::basis(dimensions);\n", "")
replace("    const std::size_t columns = features.size() + 1;\n    result.featureCount = features.size();",
        "    const std::size_t columns = 1 + dimensions + dimensions * (dimensions + 1) / 2;\n"
        "    result.featureCount = columns - 1;")
replace("    std::uint64_t featureUnitsPerRow =",
        "    const auto features = detail::basis(dimensions);\n    std::uint64_t featureUnitsPerRow =")

# Keep the existing work-unit schedule. Record charges already made on
# declines, including a partial reservation before scaling.
a = s.index("    double responseScale =")
b = s.index("    std::vector<std::vector<double>> design", a)
s = s[:a] + s[a:b].replace("result.decline =", "result.workUnits = work; result.decline =") + s[b:]
with dst.open("x", encoding="utf-8") as out:
    out.write(s)
