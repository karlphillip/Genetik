#include "quadratic_fitter.hpp"
#include <ExpressionParsing.hpp>

#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <map>
#include <random>
#include <future>

namespace alloc_probe {
std::atomic<std::size_t> live{0}, peak{0};
struct alignas(std::max_align_t) Header { std::size_t size; };
void observe(std::size_t value) {
    auto old = peak.load(std::memory_order_relaxed);
    while (old < value && !peak.compare_exchange_weak(old, value, std::memory_order_relaxed)) {}
}
void* allocate(std::size_t n) {
    if (n > std::numeric_limits<std::size_t>::max() - sizeof(Header)) throw std::bad_alloc();
    auto* p = static_cast<Header*>(std::malloc(n + sizeof(Header)));
    if (!p) throw std::bad_alloc();
    p->size = n;
    const auto now = live.fetch_add(n, std::memory_order_relaxed) + n; observe(now);
    return static_cast<void*>(p + 1);
}
void release(void* ptr) noexcept {
    if (!ptr) return;
    auto* p = static_cast<Header*>(ptr) - 1;
    live.fetch_sub(p->size, std::memory_order_relaxed); std::free(p);
}
}
#ifndef QF_DISABLE_ALLOC_COUNTER
void* operator new(std::size_t n) { return alloc_probe::allocate(n); }
void* operator new[](std::size_t n) { return alloc_probe::allocate(n); }
void* operator new(std::size_t n, const std::nothrow_t&) noexcept { try { return alloc_probe::allocate(n); } catch (...) { return nullptr; } }
void* operator new[](std::size_t n, const std::nothrow_t&) noexcept { try { return alloc_probe::allocate(n); } catch (...) { return nullptr; } }
void operator delete(void* p) noexcept { alloc_probe::release(p); }
void operator delete[](void* p) noexcept { alloc_probe::release(p); }
void operator delete(void* p, std::size_t) noexcept { alloc_probe::release(p); }
void operator delete[](void* p, std::size_t) noexcept { alloc_probe::release(p); }
void operator delete(void* p, const std::nothrow_t&) noexcept { alloc_probe::release(p); }
void operator delete[](void* p, const std::nothrow_t&) noexcept { alloc_probe::release(p); }
#endif

using namespace genetik_quadratic_probe;

namespace {
ExpressionGrammar grammar() {
    ExpressionGrammar g; g.operators = {ExpressionKind::Add, ExpressionKind::Multiply}; return g;
}
RegressionProblem makeProblem(std::size_t d, std::size_t n, std::uint64_t seed,
                              const std::vector<std::vector<unsigned>>& powers,
                              const std::vector<double>& coefficients, double scale = 1,
                              bool noisy = false, double domain = 1) {
    std::mt19937_64 rng(seed); std::uniform_real_distribution<double> u(-domain, domain);
    std::normal_distribution<double> noise(0, 1);
    std::vector<RegressionRow> rows; rows.reserve(n);
    for (std::size_t r = 0; r < n; ++r) {
        std::vector<double> x(d); for (auto& v : x) v = u(rng);
        double y = coefficients[0];
        for (std::size_t j = 0; j < powers.size(); ++j) {
            double term = 1;
            for (std::size_t v = 0; v < d; ++v)
                for (unsigned p = 0; p < powers[j][v]; ++p) term *= x[v];
            y += coefficients[j + 1] * term;
        }
        if (noisy) y += noise(rng) * 0.01 * scale;
        rows.push_back({std::move(x), y * scale});
    }
    return RegressionProblem(rows, {31, 6, 2});
}
std::vector<std::vector<unsigned>> targetPowers(std::size_t d, std::uint64_t seed) {
    // Six active terms, five quadratic and one linear, give a 33-node direct
    // signed-unit scaffold. The first pair always shares a variable, but
    // subsequent choices and coefficients vary independently by dataset.
    std::mt19937_64 rng(seed); std::vector<std::vector<unsigned>> out;
    std::vector<unsigned> linear(d); linear[seed % d] = 1; out.push_back(linear);
    std::vector<std::vector<unsigned>> pool;
    for (std::size_t i = 0; i < d; ++i)
        for (std::size_t j = i; j < d; ++j) {
            std::vector<unsigned> p(d); ++p[i]; ++p[j]; pool.push_back(std::move(p));
        }
    // Force one shared-factor pair, then draw four more without replacement.
    auto first = std::vector<unsigned>(d); first[0] = 2;
    auto second = std::vector<unsigned>(d); second[0] = 1; second[1] = 1;
    out.push_back(first); out.push_back(second);
    std::shuffle(pool.begin(), pool.end(), rng);
    for (const auto& p : pool) {
        if (out.size() == 6) break;
        if (p == first || p == second) continue;
        out.push_back(p);
    }
    return out;
}
std::vector<double> coefficients(std::uint64_t seed, std::size_t n) {
    std::mt19937_64 rng(seed ^ 0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> u(-0.9, 0.9);
    std::vector<double> c(n + 1); c[0] = u(rng);
    for (std::size_t i = 1; i < c.size(); ++i) c[i] = u(rng);
    for (auto& v : c) if (std::abs(v) < 0.2) v = std::copysign(0.2, v == 0 ? 1 : v);
    return c;
}
double mse(const Expression& expression, std::size_t d, std::size_t n, std::uint64_t seed,
           const std::vector<std::vector<unsigned>>& powers, const std::vector<double>& c,
           double scale = 1, double domain = 1) {
    std::mt19937_64 rng(seed); std::uniform_real_distribution<double> u(-domain, domain);
    long double sum = 0;
    for (std::size_t r = 0; r < n; ++r) {
        std::vector<double> x(d); for (auto& v : x) v = u(rng);
        double y = c[0];
        for (std::size_t j = 0; j < powers.size(); ++j) {
            double term = 1;
            for (std::size_t v = 0; v < d; ++v)
                for (unsigned p = 0; p < powers[j][v]; ++p) term *= x[v];
            y += c[j + 1] * term;
        }
        y *= scale;
        const auto predicted = expression.evaluate(x);
        if (!predicted.valid() || !std::isfinite(predicted.value())) return INFINITY;
        const long double e = static_cast<long double>(predicted.value()) - y; sum += e * e;
    }
    return static_cast<double>(sum / n);
}
void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
using Poly = std::map<std::vector<unsigned>, double>;
Poly polynomialMap(const Expression& expression) {
    std::vector<Poly> stack;
    for (const auto& node : expression.nodes()) {
        if (node.kind() == ExpressionKind::Constant) {
            stack.push_back({{std::vector<unsigned>(expression.variableCount(),0),node.constantValue()}});
        } else if (node.kind() == ExpressionKind::Variable) {
            std::vector<unsigned> p(expression.variableCount(),0); ++p[node.variableIndex()];
            stack.push_back({{std::move(p),1.0}});
        } else {
            if (node.kind()!=ExpressionKind::Add && node.kind()!=ExpressionKind::Multiply)
                throw std::runtime_error("unexpected nonpolynomial operator in identity control");
            auto rhs=std::move(stack.back());stack.pop_back();auto lhs=std::move(stack.back());stack.pop_back();Poly out;
            if(node.kind()==ExpressionKind::Add){out=std::move(lhs);for(const auto&[p,c]:rhs)out[p]+=c;}
            else for(const auto&[a,x]:lhs)for(const auto&[b,y]:rhs){auto p=a;for(std::size_t i=0;i<p.size();++i)p[i]+=b[i];out[p]+=x*y;}
            for(auto it=out.begin();it!=out.end();)if(it->second==0.0)it=out.erase(it);else++it;
            stack.push_back(std::move(out));
        }
    }
    return stack.at(0);
}

void freshCases() {
    auto g = grammar(); Config cfg;
    std::size_t success = 0, factored = 0;
    double maxTraining = 0, maxInterpolation = 0, maxWide = 0;
    std::cout << std::unitbuf << "case\tdimensions\tstatus\tfactored\tnodes\tdepth\tfeatures\tretained\tsupport_match\tcoefficient_max_error\texact_identity\twork\tworkspace_est\tpeak_alloc\ttrain_norm_sse\ttrain_mse\tinterpolation_mse\twider_mse\tcpu_seconds\texpression\n";
    for (std::size_t i = 0; i < 100; ++i) {
        const std::size_t d = 3 + i % 4;
        const auto p = targetPowers(d, 90'000 + i);
        auto c = coefficients(120'000 + i, p.size()); c[0] = 0.0;
        const auto problem = makeProblem(d, 384, 120'000 + i, p, c);
        const auto baseline = alloc_probe::live.load(); alloc_probe::peak.store(baseline);
        const auto start = std::chrono::steady_clock::now();
        const auto fitted = fit(problem, g, cfg);
        const auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        const auto peakBytes = alloc_probe::peak.load() >= baseline ? alloc_probe::peak.load() - baseline : 0;
        if (!fitted.expression) { std::cerr << "FAILCASE " << i << " status=" << declineName(fitted.decline) << " norm=" << fitted.normalizedTrainingSse << " model=" << fitted.detail << " work=" << fitted.workUnits << "\n"; throw std::runtime_error(std::string("fresh expanded fit declined: ") + declineName(fitted.decline)); }
        ++success; factored += fitted.factored;
        std::vector<std::size_t> expectedSupport, actualSupport=fitted.retainedFeatureIndices;
        const auto fullBasis=detail::basis(d);
        for(const auto& wanted:p){const auto it=std::find_if(fullBasis.begin(),fullBasis.end(),[&](const auto& m){return m.powers==wanted;});
            expect(it!=fullBasis.end(),"test target feature absent from full basis");expectedSupport.push_back(static_cast<std::size_t>(it-fullBasis.begin()));}
        std::sort(expectedSupport.begin(),expectedSupport.end());std::sort(actualSupport.begin(),actualSupport.end());
        const bool supportMatch=expectedSupport==actualSupport;
        Poly expectedPoly;for(std::size_t j=0;j<p.size();++j)expectedPoly[p[j]]+=c[j+1];
        const auto actualPoly=polynomialMap(*fitted.expression);
        double coefficientError=0;
        for(const auto&[power,value]:expectedPoly){const auto it=actualPoly.find(power);coefficientError=std::max(coefficientError,std::abs(value-(it==actualPoly.end()?0.0:it->second)));}
        const bool exactIdentity=actualPoly==expectedPoly;
        expect(supportMatch,"training support ranking lost one planted component");
        expect(coefficientError<1e-10,"coefficient refit did not recover planted coefficients");
        const auto train = mse(*fitted.expression, d, 384, 120'000 + i, p, c);
        const auto interp = mse(*fitted.expression, d, 384, 520'000 + i, p, c);
        const auto wide = mse(*fitted.expression, d, 384, 920'000 + i, p, c, 1, 2.0);
        maxTraining = std::max(maxTraining, train); maxInterpolation = std::max(maxInterpolation, interp); maxWide = std::max(maxWide, wide);
        std::cout << i << '\t' << d << '\t' << declineName(fitted.decline) << '\t' << fitted.factored << '\t'
                  << fitted.nodes << '\t' << fitted.depth << '\t' << fitted.featureCount << '\t'
                  << fitted.retainedFeatures << '\t' << supportMatch << '\t' << coefficientError << '\t' << exactIdentity
                  << '\t' << fitted.workUnits << '\t' << fitted.estimatedWorkspaceBytes
                  << '\t' << peakBytes << '\t' << std::setprecision(17) << fitted.normalizedTrainingSse << '\t'
                  << train << '\t' << interp << '\t' << wide << '\t' << elapsed << '\t'
                  << fitted.expression->toString() << '\n';
        expect(fitted.nodes <= 31 && fitted.depth <= 6, "expression limit exceeded");
        expect(fitted.workUnits <= cfg.maximumWorkUnits, "work cap exceeded");
        expect(peakBytes <= cfg.maximumWorkspaceBytes + 1024 * 1024, "peak allocation materially exceeds estimate allowance");
    }
    expect(success == 100 && factored == 100, "expanded factor cases were not all fitted by one shared pair");
    expect(maxTraining < 1e-20 && maxInterpolation < 1e-20 && maxWide < 1e-18,
           "held-out exact polynomial accuracy failed");
}

void declineAndScaleCases() {
    auto g = grammar(); Config cfg;
    const std::vector<std::vector<unsigned>> p{{1,0,0},{2,0,0},{0,1,1},{0,0,2}};
    const auto c = coefficients(771, p.size());
    for (const auto scale : {std::ldexp(1.0, -20), 1.0, 16.0}) {
        const auto problem = makeProblem(3, 256, 771, p, c, scale);
        const auto result = fit(problem, g, cfg);
        if (scale == 16.0) expect(result.decline == Decline::CoefficientBound, "coefficient-bound scale must abstain");
        else expect(result.expression.has_value(), "valid output rescaling should remain accepted");
    }
    const std::vector<std::vector<unsigned>> lin{{1,0,0}};
    const auto zero = makeProblem(3, 100, 774, lin, {0,0}, 0.0);
    expect(fit(zero,g,cfg).decline == Decline::UnstableScore, "zero response must abstain");
    auto work = cfg; work.maximumWorkUnits = 100;
expect(fit(makeProblem(3,128,775,p,c),g,work).decline == Decline::ResourceLimit, "work cap must be enforced");
    auto memory = cfg; memory.maximumWorkspaceBytes = 1024;
expect(fit(makeProblem(3,128,776,p,c),g,memory).decline == Decline::ResourceLimit, "workspace cap must be enforced");
    auto grammarWithoutMultiply = g; grammarWithoutMultiply.operators = {ExpressionKind::Add};
expect(fit(makeProblem(3,128,777,p,c),grammarWithoutMultiply,cfg).decline == Decline::GrammarOrExpressionLimit,
           "disallowed multiplication must abstain");
    std::vector<std::vector<unsigned>> tooManyP(1, std::vector<unsigned>(9)); tooManyP[0][0]=1;
    const auto tooMany = makeProblem(9,256,778,tooManyP,{0,0.3});
expect(fit(tooMany,g,cfg).decline == Decline::FeatureLimit, "dimension ceiling must be explicit");

    // Repeated rows are rank deficient; a narrowly sampled but otherwise full
    // rank exact case should be accepted after scale-aware column normalization.
    std::vector<RegressionRow> repeated(64, {{0.25, -0.5}, 0.75});
expect(fit(RegressionProblem(repeated,{31,6,2}),g,cfg).decline == Decline::RankDeficient,
           "repeated rows must be classified rank deficient");
    const std::vector<std::vector<unsigned>> narrowP{{1,0},{0,1},{2,0},{1,1},{0,2}};
    const std::vector<double> narrowC{0.1,0.3,-0.4,0.25,0.6,-0.2};
    const auto narrow=makeProblem(2,192,780,narrowP,narrowC,1, false, 1e-5);
    const auto narrowResult=fit(narrow,g,cfg);
    expect(!narrowResult.expression && (narrowResult.decline==Decline::IllConditioned || narrowResult.decline==Decline::RankDeficient),
           "narrow-domain ill-conditioned quadratic should abstain explicitly");
    std::mt19937_64 colRng(781); std::uniform_real_distribution<double> colU(-1,1), jitter(-1e-14,1e-14);
    std::vector<RegressionRow> collinear;
    for (int i=0;i<256;++i) { const auto x=colU(colRng); const auto y=x+jitter(colRng);
        collinear.push_back({{x,y},0.3*x+0.4*y+0.2*x*x}); }
    const auto colResult=fit(RegressionProblem(collinear,{31,6,2}),g,cfg);
    expect(!colResult.expression || colResult.decline==Decline::IllConditioned,
           "near-collinear data must abstain under pivot safeguard");
    const auto noisy=makeProblem(3,256,782,p,c,1,true,1.0);
    expect(!fit(noisy,g,cfg).expression, "independent noise must fail the strict normalized residual gate");
    const std::vector<std::vector<unsigned>> p4{{1,0,0,0},{2,0,0,0},{0,1,1,0},{0,0,0,2}};
    const auto c4=coefficients(783,p4.size());
    const auto underdetermined=makeProblem(4,8,783,p4,c4);
expect(fit(underdetermined,g,cfg).decline==Decline::FeatureLimit,
           "underdetermined basis must decline before solving");

    // A six-term support with disjoint variable components cannot be reduced
    // by one shared factor; the bounded fitter must decline, not exceed nodes.
    std::vector<std::vector<unsigned>> disjoint{{1,0,0,0,0,0}};
    for (std::size_t v=1; v<6; ++v) { std::vector<unsigned> q(6); q[v]=2; disjoint.push_back(q); }
    std::vector<double> disjointC{0,0.21,0.31,-0.41,0.51,-0.61,0.71};
    const auto noPair=makeProblem(6,512,784,disjoint,disjointC);
    const auto noPairFit=fit(noPair,g,cfg);
    expect(!noPairFit.expression || noPairFit.nodes<=31, "no-factor control must abstain or remain within limits");

    // A denser structure needs more than one node-saving factor. It may return
    // a simpler approximation only if it still passes the stringent scale-aware
    // training gate; otherwise it must explicitly decline.
    std::vector<std::vector<unsigned>> dense;
    for (std::size_t i=0;i<3;++i) for(std::size_t j=i;j<3;++j) { std::vector<unsigned> q(3); ++q[i]; ++q[j]; dense.push_back(q); }
    dense.insert(dense.begin(), {{1,0,0},{0,1,0},{0,0,1}});
    std::vector<double> denseC(dense.size()+1,0.0); for(std::size_t i=1;i<denseC.size();++i)denseC[i]=0.3+0.02*i;
    const auto denseFit=fit(makeProblem(3,384,785,dense,denseC),g,cfg);
    expect(!denseFit.expression || denseFit.nodes<=31, "dense-model output must stay legal");

    std::mt19937_64 rng(991); std::uniform_real_distribution<double> u(-3,3);
    std::vector<RegressionRow> rows;
    for (int i=0;i<512;++i) { const auto x=u(rng), y=u(rng); rows.push_back({{x,y}, std::sin(x*y)+0.4*x-0.2*y}); }
    const auto nonlinear = RegressionProblem(rows,{31,6,2});
    expect(!fit(nonlinear,g,cfg).expression, "nonpolynomial control must not pass normalized residual gate");
}

void exactIdentityControl() {
    const std::vector<std::vector<unsigned>> powers{{2,0,0},{1,0,0},{1,0,1},{0,2,0},{0,0,2},{0,1,1}};
    const std::vector<double> c{0,1,-1,1,-1,-1,1};
    std::vector<RegressionRow> rows;
    for(int x=-2;x<=2;++x)for(int y=-2;y<=2;++y)for(int z=-2;z<=2;++z){
        const std::vector<double> v{double(x),double(y),double(z)};double target=0;
        for(std::size_t j=0;j<powers.size();++j){double term=1;for(std::size_t k=0;k<3;++k)for(unsigned q=0;q<powers[j][k];++q)term*=v[k];target+=c[j+1]*term;}
        rows.push_back({v,target});
    }
    const auto result=fit(RegressionProblem(rows,{31,6,2}),grammar());
    expect(result.expression.has_value() && result.factored && result.nodes==31 && result.depth<=6,
           "integer-grid shared-factor control should be constructed");
    Poly expected;
    for(std::size_t j=0;j<powers.size();++j)expected[powers[j]]+=c[j+1];
    const auto actual=polynomialMap(*result.expression);
    expect(actual==expected, "integer-grid output must be an exact real polynomial identity");
    std::cout << "# exact_real_polynomial_identity=1 nodes=" << result.nodes << " depth=" << result.depth
              << " normalized_training_sse=" << std::setprecision(17) << result.normalizedTrainingSse << '\n';
}

void deterministicAndOracleFit() {
    auto g=grammar(); Config cfg; const std::vector<std::vector<unsigned>> powers{{1,0,0},{2,0,0},{1,1,0},{1,0,1},{0,1,1},{0,0,2}}; auto c=coefficients(456,powers.size()); c[0]=0.0;
    const auto p=makeProblem(3,256,456,powers,c);
    const auto one=fit(p,g,cfg), two=fit(p,g,cfg);
    if (!one.expression || !two.expression || !one.expression->sameRepresentation(*two.expression)) { std::cerr << "one=" << (one.expression ? one.expression->toString() : "none") << "\ntwo=" << (two.expression ? two.expression->toString() : "none") << "\n"; throw std::runtime_error("determinism failed"); }
    expect(one.workUnits==two.workUnits && one.factored==two.factored, "deterministic accounting failed");
    std::vector<std::future<Result>> concurrent;
    for (int i=0;i<4;++i) concurrent.push_back(std::async(std::launch::async,[&]{return fit(p,g,cfg);}));
    for(auto& pending:concurrent){const auto parallel=pending.get();expect(parallel.expression&&parallel.expression->sameRepresentation(*one.expression),"concurrent standalone fit differs");}
    // Compare the standalone QR refit against the public constant fitter on a
    // known legal support. This is a coefficient-optimization control only;
    // the oracle expression is never fed to an evolutionary search.
    auto scaffold = parseExpression("x0*(1+x0)+((x0*x1+x0*x2)+(x1*x2+x2*x2))",3,{}, {31,6,2});
    std::vector<RegressionRow> smallRows(p.trainingRows().begin(), p.trainingRows().begin()+64);
    auto shared = RegressionProblem::create(smallRows, p.limits());
    auto training = TrainingObjective(shared, 64);
    ConstantFitConfig fc; fc.lower=-2; fc.upper=2; fc.maxLossAttempts=32; fc.method=ConstantFitMethod::LevenbergMarquardt;
    fc.levenbergMarquardt.maxIterations=2; fc.levenbergMarquardt.maxObjectiveEvaluations=6; fc.levenbergMarquardt.maxJacobianEvaluations=3;
const auto ordinary=fitConstants(scaffold,training,fc);
    expect(one.expression->nodeCount() <= 31 && ordinary.loss.state()==FitnessState::Valid, "coefficient control failed");
    std::cout << "# deterministic_expression=" << one.expression->toString()
              << "\n# standalone_work=" << one.workUnits << " public_fit_loss=" << ordinary.loss.score()
              << " public_fit_attempts=" << ordinary.lossAttempts << '\n';
}
}

int main() {
    try { freshCases(); declineAndScaleCases(); exactIdentityControl(); deterministicAndOracleFit(); std::cerr << "standalone quadratic tests passed\n"; }
    catch (const std::exception& e) { std::cerr << "FAIL: " << e.what() << '\n'; return 1; }
}
