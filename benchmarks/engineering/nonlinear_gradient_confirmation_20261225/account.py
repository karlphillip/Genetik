"""Run one numerical stage and append parent-observed process-tree accounting."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ledger',type=Path,required=True)
    p.add_argument('--label',required=True)
    p.add_argument('command',nargs=argparse.REMAINDER)
    a=p.parse_args()
    command=a.command[1:] if a.command and a.command[0]=='--' else a.command
    if not command: raise SystemExit('missing command')
    before_wall=time.monotonic()
    child=subprocess.Popen(command)
    pid,status,usage=os.wait4(child.pid,0)
    code=os.waitstatus_to_exitcode(status)
    child.returncode=code
    wall=time.monotonic()-before_wall
    cpu=usage.ru_utime+usage.ru_stime
    record=dict(label=a.label,argv=command,returncode=code,process_tree_cpu_s=cpu,
                elapsed_s=wall,accounting='wait4 child rusage, including waited descendants')
    a.ledger.parent.mkdir(parents=True,exist_ok=True)
    with a.ledger.open('a') as stream: stream.write(json.dumps(record,allow_nan=False)+'\n')
    print(json.dumps(record,sort_keys=True),file=sys.stderr)
    raise SystemExit(code)


if __name__=='__main__': main()
