#!/usr/bin/env python3
"""Offline exact call-argument shape audit; constants ignored, variables/operators retained."""
import ast, collections, json, pathlib
from analyze_support import parse_calls, read_trace
root=pathlib.Path(__file__).resolve().parent/'results'
rows=[]
for path in sorted(root.glob('*-trace.txt')):
 d=read_trace(path); target_calls=parse_calls(d['target'])
 def exact_flags(expr):
  found=parse_calls(expr)
  return [any(op==wo and key==wk for op,key,_ in found) for wo,wk,_ in target_calls]
 initial=[exact_flags(x['text']) for x in d['initial']]
 props=[exact_flags(x['text']) for x in d['proposals']]
 members={g:[exact_flags(x['text']) for x in ms] for g,ms in d['members'].items()}
 propfirst=[next((p['gen'] for p,h in zip(d['proposals'],props) if h[i]),None) for i in range(len(target_calls))]
 validfirst=[]
 for i in range(len(target_calls)):
  hit=None
  for g,ms in d['members'].items():
   if any(m['state']==1 and exact_flags(m['text'])[i] for m in ms):hit=g;break
  validfirst.append(hit)
 tree_gens=[g for g,fl in members.items() if any(all(flags) and member['state']==1 for member,flags in zip(d['members'][g],fl))]
 pool_gens=[g for g,fl in members.items() if all(any(f[i] for f in fl) for i in range(len(target_calls)))]
 rows.append({'workload':d['workload'],'seed':d['seed'],'target_calls':[{'op':op,'argument_shape':key} for op,key,_ in target_calls], 'raw_initial_component_hits':[sum(f[i] for f in initial) for i in range(len(target_calls))],'raw_initial_tree_all':sum(all(f) for f in initial),'proposals_component_hits':[sum(f[i] for f in props) for i in range(len(target_calls))],'first_proposal_generation':propfirst,'valid_member_first_generation':validfirst,'committed_population_exact_component_tree_generations':tree_gens,'committed_population_exact_components_pooled_generations':pool_gens,'final_expression_component_flags':exact_flags(d['final_expression']),'final_expression':d['final_expression']})
(root/'exact_component_analysis.json').write_text(json.dumps(rows,indent=2)+'\n')
print('workload seed exact-target-subcall raw counts / proposal counts first proposal / valid / pooled-gen / same-tree-gen / final')
for r in rows:print(r['workload'],r['seed'],[x['op'] for x in r['target_calls']],r['raw_initial_component_hits'],r['proposals_component_hits'],r['first_proposal_generation'],r['valid_member_first_generation'],r['committed_population_exact_components_pooled_generations'],r['committed_population_exact_component_tree_generations'],r['final_expression_component_flags'])
