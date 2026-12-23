#include "quadratic_fitter.hpp"
#include <iomanip>
#include <iostream>
#include <random>

using namespace genetik_quadratic_probe;
namespace {
ExpressionGrammar grammar(){ExpressionGrammar g;g.operators={ExpressionKind::Add,ExpressionKind::Multiply};return g;}
double score(const RegressionProblem& p,const Expression& e){const auto f=p.measure(e).loss;return f.state()==FitnessState::Valid?f.score():INFINITY;}
void report(const char* name,const std::vector<RegressionRow>& train,
            const std::vector<RegressionRow>& assess,const std::function<double(double)>& target){
    const RegressionProblem p(train,{31,6,2});const auto r=fit(p,grammar());double assessment=INFINITY, harm=INFINITY;std::string expression;
    if(r.expression){long double sum=0;for(const auto& row:assess){const auto v=r.expression->evaluate(row.inputs);if(!v.valid()){sum=INFINITY;break;}const long double d=v.value()-row.target;sum+=d*d;}assessment=double(sum/assess.size());
        expression=r.expression->toString();if(p.dimensions()==1){const auto at2=r.expression->evaluate(std::vector<double>{2.0});if(at2.valid())harm=std::abs(at2.value()-target(2.0));}}
    std::cout<<name<<'\t'<<declineName(r.decline)<<'\t'<<r.workUnits<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'
             <<std::setprecision(17)<<(r.expression?score(p,*r.expression):INFINITY)<<'\t'<<assessment<<'\t'<<harm<<'\t'<<expression<<'\n';
}
}
int main(){
    std::cout<<"control\tstatus\twork\tnodes\tdepth\ttrain_mse\tdisjoint_test_mse\tabs_error_at_2\texpression\n";
    std::vector<RegressionRow> repeated;for(int i=0;i<120;++i){const double x=(i%3)-1.0;repeated.push_back({{x},x*x*x});}
    std::vector<RegressionRow> repeatedTest;for(double x:{-2.,-1.5,1.5,2.})repeatedTest.push_back({{x},x*x*x});
    report("repeated_sites_cubic_alias",repeated,repeatedTest,[](double x){return x*x*x;});
    std::vector<RegressionRow> weak,weakTest;for(int i=0;i<120;++i){const double x=(2.0*i-119)/119;weak.push_back({{x},x+1e-7*x*x*x});}
    for(double x:{-2.,-1.5,1.5,2.})weakTest.push_back({{x},x+1e-7*x*x*x});
    report("small_cubic_perturbation",weak,weakTest,[](double x){return x+1e-7*x*x*x;});
    std::mt19937_64 rng(781);std::uniform_real_distribution<double> u(-1,1), jitter(-1e-14,1e-14);
    std::vector<RegressionRow> corr,corrTest;for(int i=0;i<256;++i){const double x=u(rng),y=x+jitter(rng);corr.push_back({{x,y},.3*x+.4*y+.2*x*x});}
    for(double x:{-.9,-.3,.3,.9})corrTest.push_back({{x,x},{.7*x+.2*x*x}});
    // The test lambda below only uses x0 because the two predictors coalesce on this challenge set.
    report("correlated_predictors",corr,corrTest,[](double x){return .7*x+.2*x*x;});
    std::mt19937_64 outRng(991);std::uniform_real_distribution<double> outU(-1,1);std::vector<RegressionRow> outclass,outTest;
    for(int i=0;i<256;++i){const double x=outU(outRng),y=outU(outRng);outclass.push_back({{x,y},std::sin(x*y)+.4*x-.2*y});}
    for(int i=0;i<512;++i){const double x=1.5*outU(outRng),y=1.5*outU(outRng);outTest.push_back({{x,y},std::sin(x*y)+.4*x-.2*y});}
    report("out_of_basis_sine_interaction",outclass,outTest,[](double x){return .4*x;});
    std::mt19937_64 noiseRng(782);std::normal_distribution<double> noise(0,.01);std::vector<RegressionRow> noisy,noisyTest;
    for(int i=0;i<256;++i){const double x=outU(noiseRng),y=outU(noiseRng);noisy.push_back({{x,y},.2+.3*x-.4*y+.1*x*x+.2*x*y+noise(noiseRng)});}
    for(int i=0;i<256;++i){const double x=outU(noiseRng),y=outU(noiseRng);noisyTest.push_back({{x,y},.2+.3*x-.4*y+.1*x*x+.2*x*y});}
    report("independent_noise",noisy,noisyTest,[](double x){return .2+.3*x+.1*x*x;});
}
