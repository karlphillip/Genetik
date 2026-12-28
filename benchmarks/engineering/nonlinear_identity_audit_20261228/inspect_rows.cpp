// Only the checked reference generator, truncated before the benchmark CLI.
#include "archived_law.hpp"
#include <bit>
#include <string_view>

static_assert(std::numeric_limits<double>::is_iec559 && sizeof(double)==8);

static bool differs(double x, double y) {
    return std::bit_cast<std::uint64_t>(x) != std::bit_cast<std::uint64_t>(y);
}

static double regrouped(const Law& law, const Point& x) {
    // Only the three simple product arguments change. All literals are identical.
    const double ij=x[law.i]*x[law.j];
    if (law.form==1) return law.a*std::exp(law.b*ij)+law.c*std::sin(law.d*x[law.k]);
    if (law.form==2) return law.a*std::sin(law.b*ij)+law.c*std::exp(law.d*x[law.k]);
    if (law.form==3) return law.a*std::cos(law.b*ij)+law.c*std::sin(law.d*x[law.k]);
    throw std::logic_error("unexpected product form");
}

int main() try {
    std::uint64_t id;
    std::string candidate;
    while (std::cin>>id) {
        if (std::cin.get()!='\t' || !std::getline(std::cin,candidate) || candidate.empty())
            throw std::invalid_argument("expected ID and expression");
        const auto law=lawFor(id);
        const auto dims=law.log?2:3;
        const auto fitted=parseExpression(candidate,dims,{},ExpressionLimits{31,8,2});
        const auto original=parseExpression(law.text(),dims,{},ExpressionLimits{31,8,2});
        std::vector<std::pair<std::string,Law>> neighbors;
        for (const char key:std::string_view(law.log?"abc":"abcd")) {
            for (int dir:{-1,1}) {
                auto copy=law;
                auto& v=key=='a'?copy.a:key=='b'?copy.b:key=='c'?copy.c:copy.d;
                v=std::nextafter(v,dir>0?1.:0.);
                neighbors.emplace_back(std::string(1,key)+(dir>0?"+":"-"),copy);
            }
        }
        const bool product=!law.log && law.form>=1 && law.form<=3;
        std::vector<int> changes(neighbors.size());
        int regroup=0, mismatch=0, reference=0;
        std::ostringstream training;
        training<<std::setprecision(17);
        split(law.log,id+0x10000,128,false,[&](const Point& point) {
            const double y=law.value(point);
            for(double x:point) training<<x<<'\t';
            training<<y<<'\n';
            const auto v=fitted.evaluate(point);
            const auto t=original.evaluate(point);
            if(!v.valid() || !t.valid() || !std::isfinite(v.value()) || !std::isfinite(t.value()))
                throw std::runtime_error("invalid prediction");
            reference+=differs(t.value(),y);
            mismatch+=differs(v.value(),y);
            if(product) regroup+=differs(regrouped(law,point),y);
            for(std::size_t k=0;k<neighbors.size();++k)
                changes[k]+=differs(neighbors[k].second.value(point),y);
        });
        std::cout<<id<<'\t'<<law.text()<<'\t'<<reference<<'\t'<<mismatch<<'\t'
                 <<(product?regroup:-1);
        for(std::size_t k=0;k<changes.size();++k)
            std::cout<<'\t'<<neighbors[k].first<<':'<<changes[k];
        std::cout<<'\n'<<training.str();
        for (std::size_t k=0;k<changes.size();++k) {
            if (changes[k]!=0) continue;
            const auto& [key,neighbor]=neighbors[k];
            const auto text=neighbor.text();
            const auto other=parseExpression(text,dims,{},ExpressionLimits{31,8,2});
            split(law.log,id+0x10000,128,false,[&](const Point& point) {
                const auto y=other.evaluate(point);
                if (!y.valid() || differs(y.value(),law.value(point)))
                    throw std::runtime_error("independent neighbor parse mismatch");
            });
            std::cout<<key<<'\t'<<text<<'\n';
        }
    }
    if(!std::cin.eof()) throw std::invalid_argument("malformed input");
} catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 2;
}
