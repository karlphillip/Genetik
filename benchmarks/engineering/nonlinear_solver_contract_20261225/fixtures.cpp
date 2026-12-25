// Separate from the search executable. Generate training input before fitting.
// Evaluate a frozen expression on stdin only after all choices have been made.
#include <ExpressionParsing.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Point=std::vector<double>;

struct Law {
    bool log;
    unsigned i,j,k;
    double a,b,c,d;
    unsigned form=1;
    double value(const Point& x) const {
        if(log) return a*std::log(x[0]+1.1)+b*std::sqrt(x[1]+1.2)+c;
        switch(form) {
            case 2: return a*std::sin(b*x[i]*x[j])+c*std::exp(d*x[k]);
            case 3: return a*std::cos(b*x[i]*x[j])+c*std::sin(d*x[k]);
            case 4: return a*std::exp(b*(x[i]+x[j]))+c*std::sin(d*x[k]);
            case 6: return a*std::cos(b*(x[i]-x[j]))+c*std::exp(d*x[k]);
            case 7: return a*std::exp(b*(x[i]*x[j]+x[k]))+c*std::cos(d*x[i]);
            case 8: return a*std::sin(b*x[i])*std::cos(c*x[j])+d*x[k];
            case 5: return a*std::sin(b*std::cos(x[i]+x[j]))+c*std::exp(d*x[k]);
            case 9: return a*std::sin(b*(x[i]-x[j]))-c*std::cos(d*x[k]);
            case 10: return a*std::exp(b*std::sin(x[i]*x[j]))+c*std::sin(d*x[k]);
            case 11: return a*std::sin(b*x[i]+c*x[j]*x[k])+d;
            default: return a*std::exp(b*x[i]*x[j])+c*std::sin(d*x[k]);
        }
    }
    std::string text() const {
        std::ostringstream s;
        s<<std::setprecision(17);
        if(log) s<<a<<"*log(x0+1.1)+"<<b<<"*sqrt(x1+1.2)+"<<c;
        else if(form==9) s<<a<<"*sin("<<b<<"*(x"<<i<<"-x"<<j<<"))-"<<c<<"*cos("<<d<<"*x"<<k<<")";
        else if(form==10) s<<a<<"*exp("<<b<<"*sin(x"<<i<<"*x"<<j<<"))+"<<c<<"*sin("<<d<<"*x"<<k<<")";
        else if(form==11) s<<a<<"*sin("<<b<<"*x"<<i<<"+"<<c<<"*x"<<j<<"*x"<<k<<")+"<<d;
        else if(form==2) s<<a<<"*sin("<<b<<"*x"<<i<<"*x"<<j<<")+"<<c<<"*exp("<<d<<"*x"<<k<<")";
        else if(form==3) s<<a<<"*cos("<<b<<"*x"<<i<<"*x"<<j<<")+"<<c<<"*sin("<<d<<"*x"<<k<<")";
        else if(form==4) s<<a<<"*exp("<<b<<"*(x"<<i<<"+x"<<j<<"))+"<<c<<"*sin("<<d<<"*x"<<k<<")";
        else if(form==6) s<<a<<"*cos("<<b<<"*(x"<<i<<"-x"<<j<<"))+"<<c<<"*exp("<<d<<"*x"<<k<<")";
        else if(form==7) s<<a<<"*exp("<<b<<"*(x"<<i<<"*x"<<j<<"+x"<<k<<"))+"<<c<<"*cos("<<d<<"*x"<<i<<")";
        else if(form==8) s<<a<<"*sin("<<b<<"*x"<<i<<")*cos("<<c<<"*x"<<j<<")+"<<d<<"*x"<<k;
        else if(form==5) s<<a<<"*sin("<<b<<"*cos(x"<<i<<"+x"<<j<<"))+"<<c<<"*exp("<<d<<"*x"<<k<<")";
        else s<<a<<"*exp("<<b<<"*x"<<i<<"*x"<<j<<")+"<<c<<"*sin("<<d<<"*x"<<k<<")";
        return s.str();
    }
};

Law lawFor(std::uint64_t seed) {
    // Disposable end-to-end qualification fixture, deliberately outside the
    // frozen 120-ID schedule. Never used by a scheduled measurement.
    if(seed==117) return {false,0,1,2,0.73,-0.41,0.18,0.62};
    // Separate ranges for the prospective screen and disposable self-checks.
    if((seed>=82160000 && seed<82160144) || (seed>=150 && seed<162)) {
        const unsigned n=seed<162?0:unsigned(seed-82160000)%12;
        const unsigned form=seed<162?unsigned(seed-150):unsigned(seed-82160000)/12;
        const unsigned k=(n/3+n%3)%3;
        std::mt19937_64 g(seed^0x9e3779b97f4a7c15ULL);
        std::uniform_real_distribution<double> u(.3,.9);
        return {form==0,std::min((k+1)%3,(k+2)%3),std::max((k+1)%3,(k+2)%3),k,
                u(g),u(g),u(g),u(g),form};
    }
    if((seed>=71850000 && seed<71850162) || (seed>=130 && seed<139)) {
        const unsigned n=seed<139?0:unsigned(seed-71850000)%18;
        const unsigned form=seed<139?unsigned(seed-130):unsigned(seed-71850000)/18;
        const unsigned k=(n/3+n%3)%3;
        std::mt19937_64 g(seed^0x9e3779b97f4a7c15ULL);
        std::uniform_real_distribution<double> u(.3,.9);
        return {form==0,std::min((k+1)%3,(k+2)%3),std::max((k+1)%3,(k+2)%3),k,
                u(g),u(g),u(g),u(g),form};
    }
    if((seed>=61740000 && seed<61740108) || (seed>=120 && seed<126)) {
        const unsigned n=seed<126?0:unsigned(seed-61740000)%18;
        const unsigned form=seed<126?unsigned(seed-120):unsigned(seed-61740000)/18;
        const unsigned k=(n/3+n%3)%3;
        std::mt19937_64 g(seed^0x9e3779b97f4a7c15ULL);
        std::uniform_real_distribution<double> u(.3,.9);
        return {form==0,std::min((k+1)%3,(k+2)%3),std::max((k+1)%3,(k+2)%3),k,
                u(g),u(g),u(g),u(g),form};
    }
    const bool log=seed>=52617001 && seed<=52617024;
    if(!log && !(seed>=52618001 && seed<=52618096)) throw std::invalid_argument("unscheduled ID");
    std::mt19937_64 g(seed^0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> u(.3,.9);
    const unsigned k=log?2:((seed-52618001)/3+(seed-52618001)%3)%3;
    return {log,std::min((k+1)%3,(k+2)%3),std::max((k+1)%3,(k+2)%3),k,u(g),u(g),u(g),u(g)};
}

template<class Consume>
void split(bool log,std::uint64_t dataSeed,unsigned count,bool wide,Consume consume) {
    const auto lo=log?(wide?.02:.15):(wide?-1.44:-.8);
    const auto hi=log?(wide?2.5:1.6):(wide?1.44:.8);
    std::mt19937_64 rng(dataSeed);
    std::uniform_real_distribution<double> draw(lo,hi);
    for(unsigned n=0;n<count;++n) {
        Point p(log?2:3);
        bool outside;
        do {
            outside=false;
            for(auto& x:p) {
                x=draw(rng);
                if(dataSeed%3==1) {
                    const double first=draw(rng);
                    x=.5*(first+draw(rng));
                } else if(dataSeed%3==2) {
                    std::normal_distribution<double> normal((lo+hi)/2,(hi-lo)/5);
                    x=std::clamp(normal(rng),lo,hi);
                }
                outside=outside || x<(log?.15:-.8) || x>(log?1.6:.8);
            }
        } while(wide&&!outside);
        consume(p);
    }
}

std::pair<bool,bool> boundary(const Expression& e,bool log) {
    const auto dims=log?2U:3U;
    const auto lo=log?.02:-1.44,hi=log?2.5:1.44;
    auto valid=[&](const Point& p){
        auto v=e.evaluate(p);
        return v.valid() && std::isfinite(v.value());
    };
    Point mid(dims,(lo+hi)/2);
    bool axis=valid(mid),corners=true;
    for(unsigned i=0;i<dims;++i){
        for(auto x:{lo,hi}) {
            auto p=mid;
            p[i]=x;
            axis&=valid(p);
        }
        if(!log){
            auto p=mid;
            p[i]=.5;
            axis&=valid(p);
        }
    }
    if(!log) for(double z:{0.0,-0.0}) axis&=valid({0,z,0});
    for(unsigned mask=0;mask<(1U<<dims);++mask){
        auto p=mid;
        for(unsigned j=0;j<dims;++j) p[j]=(mask>>j)&1U ? hi:lo;
        corners&=valid(p);
    }
    return {axis,corners};
}

int main(int argc,char** argv) try {
    if(argc!=3) throw std::invalid_argument("fixtures train|score ID or fixtures probe DIM");
    const std::string mode=argv[1];
    const auto seed=std::stoull(argv[2]);
    std::cout<<std::setprecision(17);
    if(mode=="train") {
        auto law=lawFor(seed);
        split(law.log,seed+0x10000,128,false,[&](const Point& p){
            for(double x:p) std::cout<<x<<'\t';
            std::cout<<law.value(p)<<'\n';
        });
        return 0;
    }
    if(mode!="score" && !(mode=="probe" && (seed==2||seed==3)))
        throw std::invalid_argument("invalid mode/dimensions");
    const bool log=mode=="probe"?seed==2:lawFor(seed).log;
    std::string line;
    while(std::getline(std::cin,line)){
        const auto e=parseExpression(line,log?2:3,{},ExpressionLimits{31,8,2});
        const auto [axis,corners]=boundary(e,log);
        std::cout<<axis<<'\t'<<corners;
        if(mode=="score"){
            const auto law=lawFor(seed);
            for(unsigned s=1;s<=3;++s){
                long double sum=0;
                const auto n=s==1?128:256;
                split(log,seed+0x10000*s,n,s==3,[&](const Point& p){
                    const auto v=e.evaluate(p);
                    if(!v.valid()||!std::isfinite(v.value())) {
                        sum=std::numeric_limits<long double>::infinity();
                        return;
                    }
                    const long double diff=static_cast<long double>(v.value())-law.value(p);
                    sum+=diff*diff;
                });
                std::cout<<'\t'<<static_cast<double>(sum/n);
            }
            std::cout<<'\t'<<law.text();
        }
        std::cout<<'\n';
    }
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
