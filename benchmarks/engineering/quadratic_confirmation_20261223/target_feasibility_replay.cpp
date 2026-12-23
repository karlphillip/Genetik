#include <fstream>
#include <sstream>
#include <set>
#define main saved_confirmation_probe_main
#include "compact_api_probe_confirmation.cpp"
#undef main
std::vector<std::string> splitFields(const std::string& line){std::vector<std::string>v;std::stringstream s(line);std::string x;while(std::getline(s,x,'\t'))v.push_back(x);return v;}
int main(int argc,char**argv){if(argc!=3)return 2;std::ifstream in(argv[1]);std::ofstream out(argv[2]);if(!in||!out)return 3;std::string line;std::getline(in,line);auto h=splitFields(line);auto ix=[&](const std::string&n){for(size_t i=0;i<h.size();++i)if(h[i]==n)return i;throw std::runtime_error("column");};auto wiI=ix("workload_index"),dsI=ix("dataset_seed"),wI=ix("workload"),tI=ix("target_equation");std::set<std::pair<std::string,std::string>>seen;out<<"workload\tdataset_seed\tdimensions\twide_nodes\twide_depth\tconfigured_legal\terror\ttarget_equation\n";while(std::getline(in,line)){auto f=splitFields(line);auto w=f[wI],ds=f[dsI];if(!seen.emplace(w,ds).second)continue;auto wi=std::stoull(f[wiI]);const auto&sp=specs[wi];auto target=parseExpression(f[tI],sp.dimensions,{},ExpressionLimits{1023,64,2});bool legal=true;std::string error;try{(void)parseExpression(f[tI],sp.dimensions,{},ExpressionLimits{31,6,2});}catch(const std::exception&e){legal=false;error=e.what();}out<<w<<'\t'<<ds<<'\t'<<sp.dimensions<<'\t'<<target.nodeCount()<<'\t'<<target.depth()<<'\t'<<(legal?"true":"false")<<'\t'<<error<<'\t'<<f[tI]<<'\n';}if(seen.size()!=280)throw std::runtime_error("case count");}
