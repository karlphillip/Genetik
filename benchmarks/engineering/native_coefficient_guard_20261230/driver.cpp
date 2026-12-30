#include "Guard.hpp"
#include <ExpressionParsing.hpp>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <stdexcept>
using namespace probe;

const char* name(Status s) {
    switch (s) {
    case Status::keep:
        return "keep";
    case Status::miss:
        return "miss";
    case Status::ambiguous:
        return "ambiguous";
    case Status::matched:
        return "matched";
    case Status::veto:
        return "veto";
    case Status::limit:
        return "limit";
    case Status::unsupported:
        return "unsupported";
    case Status::numeric:
        return "numeric";
    case Status::cancelled:
        return "cancelled";
    default:
        throw std::runtime_error("missing decision");
    }
}
template <class T> void array(const T& a, unsigned n) {
    std::cout << '[';
    for (unsigned i = 0; i < n; ++i) {
        if (i)
            std::cout << ',';
        std::cout << a[i];
    }
    std::cout << ']';
}
void emit(const Result& r, const Expression& original, double cpu) {
    auto& winner = r.selected(original);
    auto& unguarded = r.proposed ? *r.proposed : original;
    for (const auto* e : {&winner, &unguarded})
        if (!e->sameRepresentation(parseExpression(e->toString(), 3, {}, envelope)))
            throw std::runtime_error("round trip");
    std::cout << R"({"cpu":)" << cpu << R"(,"exact":)" << r.exact << R"(,"U":[)"
              << std::quoted(unguarded.toString()) << ',' << std::quoted(name(r.u)) << R"(],"G":[)"
              << std::quoted(winner.toString()) << ',' << std::quoted(name(r.g))
              << R"(],"layouts":)" << r.layouts << R"(,"pruned":)" << r.pruned
              << R"(,"validation":)" << r.validationRows << R"(,"checks":)" << r.guardChecks
              << R"(,"trials":)" << r.guardTrials << R"(,"collisions":)";
    array(r.collisions, r.collisions.size());
    unsigned n = r.literals - r.pruned;
    for (unsigned j = 0; j < 2; ++j) {
        auto& m = r.modes[j];
        std::cout << (j ? R"(,"tied":{)" : R"(,"ind":{)") << R"("candidates":)" << m.candidates
                  << R"(,"checks":)" << m.checks << R"(,"rows":)" << m.rows << R"(,"iterations":)"
                  << m.iterations << R"(,"center":)";
        array(m.center, m.iterations ? n : 0);
        std::cout << R"(,"hits":[)";
        for (unsigned i = 0; i < m.hits.size(); ++i) {
            auto& h = m.hits[i];
            if (i)
                std::cout << ',';
            std::cout << '[' << h.order << ',';
            array(h.p, n);
            std::cout << ']';
        }
        std::cout << "]}";
    }
    std::cout << "}\n";
}
int main() try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << std::setprecision(17);
    std::string source;
    while (std::getline(std::cin, source)) {
        if (source.empty() || source.size() > 2048)
            throw std::runtime_error("expression size");
        auto original = parseExpression(source, 3, {}, envelope);
        Rows rows;
        for (auto& row : rows)
            for (auto& x : row)
                if (!(std::cin >> x) || !std::isfinite(x))
                    throw std::runtime_error("training input");
        std::string tail;
        if (!std::getline(std::cin, tail) || !tail.empty())
            throw std::runtime_error("record");
        auto before = std::clock();
        auto r = reconstruct(original, rows);
        double time = double(std::clock() - before) / CLOCKS_PER_SEC;
        emit(r, original, time);
    }
    if (!std::cin.eof() || !std::cout)
        throw std::runtime_error("stream");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
