#include <SymbolicRegression.hpp>

using LegacyLMFunction = LMResult (*)(std::span<const double>, std::span<const double>,
                                      std::span<const double>, const LMResidualFunction&,
                                      const LMConfig&, const std::atomic<bool>*,
                                      const std::function<void(std::span<const double>)>&);

int main() {
    LegacyLMFunction function = &levenbergMarquardt;
    (void)function;
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wmissing-field-initializers"
#endif
    SymbolicRegressionResult result{{}, {}, {}, {}, 0, 0, 0, {}, {}, {}, {}, {}, {}, 37};
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic pop
#endif
    return result.initializerWorkUnits == 37 ? 0 : 1;
}
