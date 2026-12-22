// Offline constructor diagnostic, built at Genetik af87452c.
// Reuse the published synthetic fixtures. Do not invoke the benchmark search.
#include "fixture.hpp"
#include <numeric>
#include <stdexcept>

namespace detail = genetik_constructive_detail;

struct Batch {
    std::vector<Expression> models;
    std::string status;
    std::uint64_t partialWork{};
    std::size_t featureCount{};
};

Batch compact(const RegressionProblem& problem, const ExpressionGrammar& grammar) {
    // All d + d*(d+1)/2 nonconstant monomials of degree <= 2.
    // The existing beam fitter supplies the intercept.
    std::vector<detail::Feature> features;
    auto add = [&](Expression e) {
        detail::Feature f{std::move(e), {}, true, {}};
        for (const auto& row : problem.trainingRows()) {
            auto v = f.expression.evaluate(row.inputs);
            if (!v.valid()) throw std::runtime_error("invalid basis value");
            f.values.push_back(v.value());
        }
        features.push_back(std::move(f));
    };
    const auto d = problem.dimensions();
    for (std::size_t i = 0; i < d; ++i)
        add(parseExpression("x" + std::to_string(i), d, {}, problem.limits()));
    for (std::size_t i = 0; i < d; ++i)
        for (std::size_t j = i; j < d; ++j)
            add(Expression::binary(ExpressionKind::Multiply, features[i].expression,
                                   features[j].expression, problem.limits()));
    std::vector<std::size_t> pool(features.size());
    std::iota(pool.begin(), pool.end(), 0);
    Batch b;
    b.featureCount = features.size();
    b.partialWork = features.size() * problem.sampleCount();
    auto models = detail::constructBeamModels(features, problem, b.partialWork, 4, pool);
    for (auto& m : models) {
        if (detail::expressionAllowedBy(m.expression, grammar, problem.limits()))
            b.models.push_back(std::move(m.expression));
        if (b.models.size()==2) break;
    }
    b.status = b.models.empty() ? "no_valid_candidate" : "ok";
    return b;
}

int main() {
    const ExpressionLimits limits{31,8,2};
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
        ExpressionKind::Multiply, ExpressionKind::Divide, ExpressionKind::Sin,
        ExpressionKind::Cos, ExpressionKind::Exp, ExpressionKind::Log, ExpressionKind::Sqrt};
    grammar.initialMaxDepth=5;
    std::cout << std::setprecision(17);
    std::cout << "workload\tseed\tarm\tstatus\tfeatures\tcount\tconstructor_cpu_s\ttrain\tinterp\textra\ttarget\texpression\n";
    for (auto w : {1,4,6,7}) {
        for (std::uint64_t seed : {2026127201ULL,2026127202ULL,2026127203ULL}) {
            const auto law=makeLaw(w,seed);
            const auto train=rows(w,law,w==7?256:128,seed+0x10000,false);
            const auto problem=RegressionProblem::create(train,limits);
            for (int cap : {0,3,4}) {
                Batch b;
                const auto t=std::clock();
                if (cap==0) b=compact(*problem,grammar);
                else {
                    ConstructiveInitializerConfig cfg;
                    cfg.seed=seed^0x719f4c27ULL;
                    cfg.maximumFeatureNodes=cap;
                    auto built=detail::buildJointCandidates(*problem,grammar,cfg.seed,2,cfg);
                    b.models=std::move(built.batch.expressions);
                    b.status=built.batch.status;
                    b.featureCount=built.stats.valid;
                    if (built.batch.workUnits>cfg.maximumWorkUnits) throw std::runtime_error("work");
                }
                double elapsed=double(std::clock()-t)/CLOCKS_PER_SEC;
                std::cout<<specs[w].name<<'\t'<<seed<<'\t'<<(cap==0?"compact":cap==3?"three":"four")<<'\t'
                         <<b.status<<'\t'<<b.featureCount<<'\t'<<b.models.size()<<'\t'<<elapsed<<'\t';
                if (b.models.empty()) std::cout<<"inf\tinf\tinf\t"<<law.text<<"\t\n";
                else {
                    // Evaluate just the first (training ranked) expression.
                    const auto& e=b.models.front();
                    std::cout<<mse(e,train)<<'\t'<<mse(e,rows(w,law,256,seed+0x20000,false))<<'\t'
                             <<mse(e,rows(w,law,256,seed+0x30000,true))<<'\t'<<law.text<<'\t'<<e.toString()<<'\n';
                }
            }
        }
    }
    return 0;
}
