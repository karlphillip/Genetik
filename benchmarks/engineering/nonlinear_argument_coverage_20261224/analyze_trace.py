#!/usr/bin/env python3
"""Offline target-signature analysis of the bounded candidate traces."""
import ast, collections, json, math, pathlib, re
import audit
root=pathlib.Path(__file__).resolve().parent/'results'
files=sorted(root.glob('*-trace.txt'))
rows=[]
for path in files:
 lines=path.read_text().splitlines(); run=next(x for x in lines if x.startswith('RUN\t')).split('\t'); workload=run[1]; seed=int(run[4]); req,_=audit.inspect(run[5]); key_path=path.with_name(path.stem+'-keys.tsv'); key_map={(f[0],int(f[1]),int(f[2])):f[3] for f in (x.split('\t') for x in key_path.read_text().splitlines())}; target_key=run[6]; keys_path=path.with_name(path.stem+'-keys.tsv'); key_map={(f[0],int(f[1]),int(f[2])):f[3] for f in (x.split('\t') for x in keys_path.read_text().splitlines())};
 # Signatures are reference syntax and are inspected only in this offline script.
 members=collections.defaultdict(list); proposals=[]; initial=[]; genresult={}
 for line in lines:
  f=line.split('\t')
  if f[0]=='MEMBER':
   members[int(f[1])].append({'idx':int(f[2]),'state':int(f[3]),'score':f[4],'text':'\t'.join(f[5:]),'calls':audit.inspect('\t'.join(f[5:]))[0],'key':key_map.get(('MKEY',int(f[1]),int(f[2])))})
  elif f[0]=='PROPOSAL':
   proposals.append({'gen':int(f[1]),'slot':int(f[2]),'p1':[int(x) for x in f[4].split(',') if x], 'p1n':int(f[3]),'p2':[int(x) for x in f[6].split(',') if x], 'p2n':int(f[5]),'nodes':int(f[7]),'depth':int(f[8]),'text':'\t'.join(f[9:]),'calls':audit.inspect('\t'.join(f[9:]))[0],'key':key_map.get(('PKEY',int(f[1]),int(f[2])))})
  elif f[0]=='INITIAL': initial.append({'idx':int(f[1]),'text':'\t'.join(f[2:]),'calls':audit.inspect('\t'.join(f[2:]))[0]})
  elif f[0]=='GENRESULT': genresult[int(f[1])]=f[2]
 def flags(calls): return audit.matches(req,calls)
 initial_hit=[flags(x['calls']) for x in initial]
 prop_hits=[flags(x['calls']) for x in proposals]
 gen_component={}; gen_tree={}; valid_proposals=invalid_proposals=unmatched=0; invalid_by_gen=collections.Counter();
 member_struct_state={g:collections.defaultdict(collections.Counter) for g in members}
 for g,ms in members.items():
  for m in ms:
   if m['key'] is not None: member_struct_state[g][m['key']][m['state']]+=1
 proposal_groups=collections.defaultdict(list)
 for p in proposals: proposal_groups[(p['gen'],p['key'])].append(p)
 structural_matched=0; structural_missing=0; structural_ambiguous=0; unobserved_proposals=0
 for (g,key),group in proposal_groups.items():
  if g not in members: unobserved_proposals+=len(group);continue
  available=member_struct_state.get(g,{}).get(key,collections.Counter())
  present=available.get(1,0)+available.get(2,0)
  if present>=len(group): structural_matched+=len(group)
  elif present: structural_matched+=present;structural_missing+=len(group)-present
  else: structural_missing+=len(group)
  if available.get(1,0) and available.get(2,0): structural_ambiguous+=len(group)
  elif available.get(1,0)>=len(group): valid_proposals+=len(group)
  elif available.get(2,0)>=len(group): invalid_proposals+=len(group);invalid_by_gen[g]+=len(group)
  else: unmatched+=len(group)
 for g,ms in members.items():
  all_flags=[flags(m['calls']) for m in ms]
  gen_component[g]=[any(f[i] for f in all_flags) for i in range(len(req))]
  gen_tree[g]=any(all(f) for f in all_flags)
 pooled=collections.Counter(); same=collections.Counter();
 for g,ms in members.items():
  for m in ms:
   f=flags(m['calls']); pooled[g]+=0
   for i,x in enumerate(f): pooled[(g,i)]+=x
   same[g]+=all(f)
 # Both-parent matching is only structurally unambiguous when each expression matches one member slot.
 complementary=[]; restored=[]; ambiguous_parent=0
 for p in proposals:
  prior=members.get(p['gen']-1,[])
  if p['p1n']!=1 or p['p2n']!=1: ambiguous_parent+=1;continue
  a,b=p['p1'][0],p['p2'][0]
  if a>=len(prior) or b>=len(prior): ambiguous_parent+=1;continue
  fa,fb=flags(prior[a]['calls']),flags(prior[b]['calls']);fc=flags(p['calls'])
  if any(fa) and any(fb) and not all(fa) and not all(fb) and any(fa[i] and fb[j] for i in range(len(req)) for j in range(len(req)) if i!=j):
   complementary.append(p)
   if all(fc): restored.append(p)
 def first_gen(collection):
  for g in sorted(collection):
   if collection[g]:return g
  return None
 first_proposal=[next((p['gen'] for p,h in zip(proposals,prop_hits) if h[i]),None) for i in range(len(req))]
 first_valid=[]
 for i in range(len(req)):
  first_valid.append(next((p['gen'] for p,h in zip(proposals,prop_hits) if h[i] and (member_struct_state.get(p['gen'],{}).get(p['key'],{}).get(1,0)>0)),None))
 first_member=[first_gen({g:bool(f[i]) for g,f in gen_component.items()}) for i in range(len(req))]
 consecutive=[]
 gs=sorted(gen_component)
 for i in range(len(req)):
  best=cur=0;prev=None
  for g in gs:
   if gen_component[g][i] and (prev is None or g==prev+1):cur+=1
   elif gen_component[g][i]:cur=1
   else:cur=0
   best=max(best,cur);prev=g
  consecutive.append(best)
 member_unique={}
 for g,ms in members.items():
  member_unique[g]=len({key_map.get(('MKEY',g,m['idx'])) for m in ms if key_map.get(('MKEY',g,m['idx'])) is not None})
 best_rows=[]
 for line in lines:
  f=line.split('\t')
  if f[0]=='STAGE' and f[2] in ('generation_zero_best','evolution_best'):
   try: best_rows.append((int(f[4]),float(f[6])))
   except (ValueError,IndexError): pass
 improvements=[];last=float('inf')
 for gen,score in sorted(best_rows):
  if score<last: improvements.append((gen,score));last=score
 rows.append({'workload':workload,'dataset_seed':seed,'required':[{'op':op,'vars':sorted(v)} for op,v in req], 'raw_initial_component_hits':[sum(x[i] for x in initial_hit) for i in range(len(req))], 'raw_initial_trees_all':sum(all(x) for x in initial_hit), 'target_structure_proposals':sum(p['key']==target_key for p in proposals),'target_structure_generations':sorted({p['gen'] for p in proposals if p['key']==target_key}),'proposal_count':len(proposals),'proposal_component_hits':[sum(x[i] for x in prop_hits) for i in range(len(req))], 'first_proposal_generation':first_proposal,'first_valid_proposal_generation':first_valid,'valid_proposals_structure_matched':valid_proposals,'invalid_proposals_structure_matched':invalid_proposals,'status_ambiguous_by_structure':structural_ambiguous,'structurally_matched_proposals':structural_matched,'structurally_unmatched_proposals':structural_missing,'unmatched_status_proposals':unmatched,'unobserved_proposals_without_member_trace':unobserved_proposals,'member_observation_complete':len(members)==21,'member_generations':len(members),'committed_generations':sum(x=='committed' for x in genresult.values()),'uncommitted_generations':sum(x!='committed' for x in genresult.values()),'generation_population_component_presence':{str(g):flags for g,flags in gen_component.items()},'generation_population_tree_all':{str(g):v for g,v in gen_tree.items()},'member_trees_all':[{'generation':g,'count':sum(all(flags(m['calls'])) for m in ms),'valid':sum(all(flags(m['calls'])) and m['state']==1 for m in ms),'invalid':sum(all(flags(m['calls'])) and m['state']==2 for m in ms)} for g,ms in members.items() if any(all(flags(m['calls'])) for m in ms)],'final_train_mse':run[18],'final_interpolation_mse':run[19],'final_extrapolation_mse':run[20],'final_nodes':int(run[23]),'final_depth':int(run[24]),'final_expression':run[27],'first_committed_member_generation':first_member,'max_consecutive_generation_presence':consecutive,'complementary_parents':len(complementary),'children_restore_all_components':len(restored),'ambiguous_parent_links':ambiguous_parent,'proposal_complexity_nodes':{'min':min((p['nodes'] for p in proposals),default=0),'median':sorted(p['nodes'] for p in proposals)[len(proposals)//2] if proposals else 0,'max':max((p['nodes'] for p in proposals),default=0)},'unique_committed_structures_by_generation':member_unique,'unique_committed_structures_min_median_max':[min(member_unique.values()) if member_unique else None,sorted(member_unique.values())[len(member_unique)//2] if member_unique else None,max(member_unique.values()) if member_unique else None],'best_improvement_generations':[x[0] for x in improvements]})
(root/'trace_analysis.json').write_text(json.dumps(rows,indent=2)+'\n')
print('workload seed components required | initial_hits raw_tree_all | proposal_hits first_gen first_valid | valid invalid unmatched | all_tree generations | complementary->restored | generation_count')
for r in rows:
 print(r['workload'],r['dataset_seed'],','.join(x['op']+'('+','.join(map(str,x['vars']))+')' for x in r['required']),'|',r['raw_initial_component_hits'],r['raw_initial_trees_all'],'|',r['proposal_component_hits'],r['first_proposal_generation'],r['first_valid_proposal_generation'],'|',r['valid_proposals_structure_matched'],r['invalid_proposals_structure_matched'],r['structurally_unmatched_proposals'],'|',[(x['generation'],x['count']) for x in r['member_trees_all']],'|',r['complementary_parents'],r['children_restore_all_components'],'|',r['committed_generations'],r['uncommitted_generations'])
