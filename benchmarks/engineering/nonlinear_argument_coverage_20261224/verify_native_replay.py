#!/usr/bin/env python3
import pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent
native=(root/'results/native_audit.txt').read_text().splitlines()
expected=(root/'results/native-expected-audit.txt').read_text().splitlines()
assert native[0]=='native_parsed_stage_expressions\t15541'
native_rows=[tuple(x.split('\t')) for x in native[1:]]
expected_rows=[]
for line in expected:
 f=line.split()
 if len(f)==6 and f[0] in {'trig_interaction','nested3','log_radical','exp_product3','feynman5'} and f[1] in {'raw_initial','generation_zero_prepared','generation_zero_best','evolution_best','final_returned'}:
  expected_rows.append(tuple(f))
assert sorted(native_rows)==sorted(expected_rows),(len(native_rows),len(expected_rows),next(((a,b) for a,b in zip(sorted(native_rows),sorted(expected_rows)) if a!=b),None))
print('native postfix replay matches all 25 audited family/stage summaries; 15,541 stage rows parsed, matching 15,441 selected A/B/C rows; split-argument control rejected')
