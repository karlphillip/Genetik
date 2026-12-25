// Reduced domain check plus the archived 2026129513 pair. No fit or search.
#include <ExpressionParsing.hpp>

#include <array>
#include <iostream>

int main() {
    const auto parse = [](const char* text) {
        return parseExpression(text, 3, ExpressionParseLimits{}, ExpressionLimits{31, 8, 2.0});
    };
    const auto target = parse("0.77056355150161271*exp(0.7238057828782769*x0*x1)"
                              " + 0.63718266469475204*sin(0.87866651043631006*x2)");
    const auto selected = parse("(((-6.1003027321399081e-11) + (0.63718266469357254 * "
                                "sin((x2 * 0.87866651043813881)))) + (0.77056355156275202 * "
                                "exp((((-1.4476115656453814) * x0) / ((-2.0) / x1)))))");
    const auto denominator = parse("(-2.0) / x1");
    for (double zero : {0.0, -0.0}) {
        const std::array<double, 3> point{0.0, zero, 0.0};
        const auto expected = target.evaluate(point);
        if (!expected.valid() || expected.value() != 0.77056355150161271 ||
            selected.evaluate(point).valid() || denominator.evaluate(point).valid()) {
            return 1;
        }
    }
    const std::array<double, 3> regular{0.0, 0.5, 0.0};
    if (!selected.evaluate(regular).valid() || !target.evaluate(regular).valid()) {
        return 2;
    }
    std::cout << "2026129513 target valid and candidate invalid at both signed zeros\n";
}
