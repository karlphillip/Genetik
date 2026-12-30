import csv, json, math, sys
from collections import defaultdict, Counter
from pathlib import Path
cases=Path(sys.argv[1]); training=Path(sys.argv[2]); output=Path(sys.argv[3])
rows=list(csv.DictReader(cases.open()))
logs=[json.loads(line) for line in training.open()]
validation={r['case']:r for r in logs if r.get('type')=='case_validation'}
def b(r,p,m): return int(r[f'{p}_{m}'])
def pair(rs,left,right,metric):
 w=sum(b(r,left,metric) and not b(r,right,metric) for r in rs)
 l=sum(b(r,right,metric) and not b(r,left,metric) for r in rs)
 t=len(rs)-w-l; n=w+l
 p=1.0 if n==0 else min(1.0,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)
 return dict(wins=w,losses=l,ties=t,net=w-l,exact_two_sided_mcnemar_p=p)
def counts(rs):
 return {p:{'returns':sum(b(r,p,'returned') for r in rs),'strict':sum(b(r,p,'strict') for r in rs),'proofs':sum(b(r,p,'proof') for r in rs)} for p in 'NSU'}
def group(rs):
 x={'cases':len(rs),'counts':counts(rs)}
 for m in ['proof','strict','returned']:
  x['S_vs_N_'+m]=pair(rs,'S','N',m);x['S_vs_U_'+m]=pair(rs,'S','U',m)
 return x
out={'all':group(rows),'grid':group([r for r in rows if r['grid']=='True']),'continuous':group([r for r in rows if r['grid']=='False']),'by_family':{}}
for fam in sorted({r['family'] for r in rows}):
 out['by_family'][fam]={'all':group([r for r in rows if r['family']==fam]),'grid':group([r for r in rows if r['family']==fam and r['grid']=='True']),'continuous':group([r for r in rows if r['family']==fam and r['grid']=='False'])}
root=[r for r in rows if r['nonzero_root_offset']=='True']; zero=[r for r in rows if r['nonzero_root_offset']=='False']
out['root_offset']={'nonzero':group(root),'zero':group(zero)}
same=Counter(); proof_diff=[]; strict_diff=[]
for r in rows:
 v=validation[int(r['case'])]
 a=v['S']['selected_slot_zero_based']; c=v['U']['selected_slot_zero_based']
 same['both_retry'] += int(a>=0 and c>=0)
 same['same_slot'] += int(a>=0 and a==c)
 same['different_slot'] += int(a>=0 and c>=0 and a!=c)
 same['neither_retry'] += int(a<0 and c<0)
 same['S_retry_only'] += int(a>=0 and c<0)
 same['U_retry_only'] += int(a<0 and c>=0)
 if b(r,'S','proof')!=b(r,'U','proof'):
  proof_diff.append({'case':int(r['case']),'family':r['family'],'grid':r['grid']=='True','S_slot':a,'U_slot':c,'S_proof':b(r,'S','proof'),'U_proof':b(r,'U','proof'),'root_offset':r['nonzero_root_offset']=='True'})
 if b(r,'S','strict')!=b(r,'U','strict'):
  strict_diff.append({'case':int(r['case']),'family':r['family'],'grid':r['grid']=='True','S_slot':a,'U_slot':c,'S_strict':b(r,'S','strict'),'U_strict':b(r,'U','strict')})
out['retry_slots']={'counts':dict(same),'proof_discordant_cases':proof_diff,'strict_discordant_cases':strict_diff}
output.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
# key consistency checks against frozen aggregate
assert len(rows)==768 and len(validation)==768
assert out['all']['S_vs_N_proof']['net']==45 and out['all']['S_vs_U_proof']['net']==30
assert out['all']['S_vs_U_proof']['wins']==32 and out['all']['S_vs_U_proof']['losses']==2
assert same['same_slot']==63 and same['different_slot']==150 and same['both_retry']==213
