#!/usr/bin/env python3
"""Freeze/run/verify the synthetic qualification under research_execution.py."""
import argparse, hashlib, json, os, pathlib, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
REPO=HERE.parents[1]
DEFAULT_OUT=REPO.parents[3]/'Genetik-data/research-runs/synthetic-rational-pipeline-qualification-20261130/package-output'
OUT=pathlib.Path(os.environ.get('GENETIK_QUALIFICATION_OUTPUT',DEFAULT_OUT)).resolve()
DATA=OUT/'program'
LEDGER_ROOT=REPO.parents[3]/'Genetik-data/research-runs/synthetic-rational-pipeline-qualification-20261130/process-ledgers'
PROGRAM_ID='synthetic-rational-pipeline-qualification-20261130-v3'

def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def main():
    global OUT, DATA, LEDGER_ROOT
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=pathlib.Path,default=OUT)
    args=parser.parse_args()
    OUT=args.output.resolve()
    DATA=OUT/'program'
    LEDGER_ROOT=OUT/'process-ledgers'
    DATA.mkdir(parents=True,exist_ok=True)
    binary=OUT/'genetik-rational-search-v4'
    py=pathlib.Path(sys.executable).resolve()
    runtime=[HERE/'qualify.py',HERE/'bounded_stage.py',HERE/'pipeline_stage.py',HERE/'run_genetik_search.cpp',HERE/'trace-instrumentation.patch',binary]
    arts=[{'id':f'code-{i}','path':str(p.resolve()),'sha256':sha(p),'role':'pipeline-dependency'} for i,p in enumerate(runtime)]
    protocol={
      'schema':1,'kind':'bounded_program','protocol_id':PROGRAM_ID,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
      'program_budget':{'program_id':PROGRAM_ID,'ledger_dir':str((LEDGER_ROOT/PROGRAM_ID).resolve()),'max_lifetime_invocations':1,'max_lifetime_cpu_seconds':40,'max_lifetime_wall_seconds':70},
      'limits':{'max_invocations':1,'max_address_space_bytes':536870912,'max_stdin_bytes':1048576,'max_output_bytes':8388608,'max_file_bytes':16777216,'max_total_cpu_seconds':40,'max_total_wall_seconds':70,'max_cpu_seconds':20,'max_wall_seconds':60},
      'command':{'executable':str(py),'sha256':sha(py),'version':sys.version.split()[0],
        'args':[str(HERE/'qualify.py')],
        'environment':{'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','PYTHONHASHSEED':'0','PYTHONDONTWRITEBYTECODE':'1','GENETIK_RATIONAL_BENCHMARK':str(binary),'GENETIK_TRACE_SEARCH':'1','GENETIK_QUALIFICATION_OUTPUT':str(OUT)},
        'runtime_files':[{'path':str(p.resolve()),'sha256':sha(p)} for p in runtime]},
      'pipeline_descriptor':None,'artifacts':arts,
      'runs':[{'run_id':'synthetic-qualification','phase_id':'campaign','stdin_artifact':None,'max_cpu_seconds':20,'max_wall_seconds':60,'max_supervisor_cpu_seconds':8}],
      'phase_plan':[{'phase_id':name,'run_ids':['synthetic-qualification'] if name=='campaign' else []} for name in ('preflight','campaign','verification','scoring','aggregation','recovery')]
    }
    protocol_path=DATA/'protocol.json'; protocol_path.write_text(json.dumps(protocol,sort_keys=True,separators=(',',':'))+'\n')
    frozen=DATA/'frozen-v3'
    env={**os.environ,'GENETIK_RESEARCH_PROCESS_LEDGER_ROOT':str(LEDGER_ROOT)}
    cli=REPO/'scripts/research_execution.py'
    def run(args):
        result=subprocess.run([sys.executable,str(cli),*args],cwd=REPO,env=env,text=True,capture_output=True)
        if result.returncode: raise RuntimeError(result.stderr or result.stdout)
        return result.stdout
    frozen_json=run(['freeze-program','--protocol',str(protocol_path),'--destination',str(frozen)])
    run_json=run(['run-program','--protocol-dir',str(frozen),'--run-id','synthetic-qualification'])
    verify_json=run(['verify-program','--protocol-dir',str(frozen)])
    result={'freeze_output':frozen_json.strip(),'run_output':run_json.strip(),'verify_output':verify_json.strip(),
            'protocol_sha256':sha(frozen/'program.json'),'status':'passed'}
    (DATA/'package-receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__': main()
