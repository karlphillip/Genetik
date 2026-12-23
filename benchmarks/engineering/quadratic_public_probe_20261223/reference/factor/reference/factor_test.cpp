#include "factor.hpp"
#include <iostream>

int main() {
    // All coefficients are signed units, so integer points permit exact evaluation checks.
    const std::vector<std::vector<unsigned>> basis{
        {2,0,0}, {1,0,0}, {1,0,1}, {0,2,0}, {0,0,2}, {0,1,1}};
    const std::vector<double> coefficients{0, 1, -1, 1, -1, -1, 1};
    const std::vector<std::pair<double, std::size_t>> ranked{
        {6,0}, {5,1}, {4,2}, {3,3}, {2,4}, {1,5}};
    auto make = [&](std::size_t n, std::size_t depth) {
        return quadratic_probe::tryPair(basis, coefficients, ranked, false, 3, {n, depth, 2});
    };
    const auto model = make(31, 6);
    if (!model || model->nodeCount() != 31 || model->depth() > 6 ||
        make(33, 6) || make(30, 6) || make(31, 4))
        return 1;
    for (double x = -2; x <= 2; ++x)
        for (double y = -2; y <= 2; ++y)
            for (double z = -2; z <= 2; ++z) {
                const std::vector<double> point{x,y,z};
                auto v = model->evaluate(point);
                if (!v.valid() || v.value() != x*x - x + x*z - y*y - z*z + y*z)
                    return 2;
            }
    const auto independent = quadratic_probe::tryPair({{2,0},{0,2}}, {0,1,1},
                                                        {{2,0},{1,1}}, false, 2, {9,6,2});
    if (independent)
        return 3;
    const auto withBias = quadratic_probe::tryPair({{2,0},{1,1}}, {-1,1,-1},
                                                   {{2,0},{1,1}}, true, 2, {11,6,2});
    const std::vector<double> point{2, 1};
    if (!withBias || withBias->nodeCount() != 11 || withBias->evaluate(point).value() != 1)
        return 4;
    std::cout << "factor tests passed\n";
}
