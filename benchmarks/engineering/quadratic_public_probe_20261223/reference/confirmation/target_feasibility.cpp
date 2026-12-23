#include <iomanip>
#define main saved_confirmation_probe_main
#include "compact_api_probe_confirmation.cpp"
#undef main
int main(){
 std::cout<<"workload\tdimensions\twide_nodes\twide_depth\tconfigured_legal\terror\ttarget\\n";
 for(std::size_t wi=0;wi<std::size(specs);++wi){
  const auto& spec=specs[wi]; const auto law=makeLaw(wi,1100000000ULL+wi*99991);
  const auto broad=parseExpression(law.targetText,spec.dimensions,{},ExpressionLimits{1023,64,2});
  bool legal=true;std::string error;try{(void)parseExpression(law.targetText,spec.dimensions,{},ExpressionLimits{31,6,2});}
  catch(const std::exception&e){legal=false;error=e.what();}
  std::cout<<spec.name<<'\t'<<spec.dimensions<<'\t'<<broad.nodeCount()<<'\t'<<broad.depth()<<'\t'<<(legal?"true":"false")<<'\t'<<error<<'\t'<<law.targetText<<'\n';
 }
}
