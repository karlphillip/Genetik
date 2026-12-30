#!/usr/bin/env python3
"""Add a scoring-only binary64 comparison mode to the pinned benchmark worker."""
from pathlib import Path
import sys

p = Path(sys.argv[1])
s = p.read_text()
if 'void comparePredictions()' in s or '"binary64"' in s:
    raise SystemExit('worker already instrumented')
marker = '// Assessment process. Receives only a frozen expression and rows, cannot\n'
code = r'''// Scoring-only mode: compares parsed generating and candidate expressions.
// This mode is never invoked by the training runner.
void comparePredictions() {
    std::string targetText, candidateText;
    require(bool(std::getline(std::cin, targetText)) &&
                bool(std::getline(std::cin, candidateText)), "comparison expressions");
    const auto target = parseExpression(targetText, 3, {}, limits);
    const auto candidate = parseExpression(candidateText, 3, {}, limits);
    std::cout << candidate.nodeCount() << '\t' << candidate.depth();
    double x, y, z, observed;
    for (unsigned count : {128, 256, 256, 27}) {
        double ss = 0;
        unsigned equal = 0, invalid = 0;
        for (unsigned j = 0; j < count; ++j) {
            require(bool(std::cin >> x >> y >> z >> observed), "comparison row");
            const std::array<double, 3> point{x, y, z};
            const auto truth = target.evaluate(point);
            const auto fitted = candidate.evaluate(point);
            if (!truth.valid() || !fitted.valid()) {
                ++invalid;
                ss = std::numeric_limits<double>::infinity();
                continue;
            }
            const double truthValue = truth.value();
            const double fittedValue = fitted.value();
            if (std::memcmp(&truthValue, &fittedValue, sizeof(double)) == 0)
                ++equal;
            const double delta = fittedValue - observed;
            ss += delta * delta;
        }
        std::cout << '\t' << ss / count << '\t' << equal << '\t' << invalid;
    }
    std::string extra;
    require(!(std::cin >> extra), "extra comparison data");
    std::cout << '\n';
}

'''
if marker not in s:
    raise SystemExit('assessment marker not found')
s = s.replace(marker, code + marker, 1)
s = s.replace('#include <cmath>\n', '#include <cmath>\n#include <cstring>\n', 1)
needle = '    if (std::string(argv[1]) == "score") {\n        screen::assess();\n        return 0;\n    }\n'
replacement = needle + '    if (std::string(argv[1]) == "binary64") {\n        screen::comparePredictions();\n        return 0;\n    }\n'
if needle not in s:
    raise SystemExit('main scoring branch not found')
s = s.replace(needle, replacement, 1)
p.write_text(s)
