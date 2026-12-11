#!/usr/bin/env python3
"""Focused regressions for the supplemental symbolic assessor repair."""
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

import reassess_trace_laws as r

BASE = pathlib.Path(__file__).resolve().parents[1]
DEPS = BASE / "evidence/runtime/pinned-python-deps.tar.gz"


def historical_failure_repro():
    code = r'''import signal,sys
sys.path[:0]=[sys.argv[1]+'/python-deps',sys.argv[1]+'/source']
import assessment_stage as a
class Stop(BaseException): pass
def stop(s,f): raise Stop()
signal.signal(signal.SIGPROF,stop)
for e in ('1/x0','1/x1','1/x2'):
 signal.setitimer(signal.ITIMER_PROF,.2)
 try: a.exact_one('feynman_I_13_12',e)
 except BaseException: pass
 finally: signal.setitimer(signal.ITIMER_PROF,0)
signal.setitimer(signal.ITIMER_PROF,.2)
try:
 a.exact_one('feynman_I_13_12','5.5906831021579961')
 print('unexpected-success')
except BaseException as q:
 print(type(q).__name__+'-after-interrupted-import')
finally: signal.setitimer(signal.ITIMER_PROF,0)
'''
    reproduced = []
    with tempfile.TemporaryDirectory(prefix="test-old-cold-import-") as temp:
        package = pathlib.Path(temp) / "package"
        (package / "source").mkdir(parents=True)
        shutil.copy2(BASE / "evidence/runtime/assessment_stage.py", package / "source/assessment_stage.py")
        shutil.copy2(BASE / "evidence/runtime/study.json", package / "study.json")
        shutil.copy2(BASE / "evidence/runtime/assessment_plan.json", package / "assessment_plan.json")
        with tarfile.open(DEPS, "r:gz") as archive:
            archive.extractall(package, filter="data")
        # SIGPROF can interrupt different import frames on a loaded host. Run
        # fresh interpreters until the archived RecursionError is observed;
        # other partial-import exceptions are retained as corroborating output.
        for _ in range(12):
            result = subprocess.run([sys.executable, "-B", "-c", code, str(package)],
                                    capture_output=True, text=True, timeout=15)
            assert result.returncode == 0, result.stderr
            reproduced.append(result.stdout.strip())
            if "RecursionError-after-interrupted-import" in result.stdout:
                break
        assert any("RecursionError-after-interrupted-import" in row for row in reproduced), reproduced
    (BASE / "evidence/assessment/supplemental-reanalysis-r01/TEST-RESULT.txt").write_text(
        "Historical cold-import timeout reproduction; each row is a fresh Python process.\n"
        "Interrupted imports and subsequent constant outcomes:\n" + "\n".join(reproduced) +
        "\nPASS: at least one fresh process reproduced RecursionError for the archived constant.\n",
        encoding="utf-8")


def main():
    historical_failure_repro()
    with tempfile.TemporaryDirectory(prefix="test-reassess-") as temp:
        assessor = r.load_assessor(DEPS, pathlib.Path(temp))
        import mpmath
        checks = [
            ("feynman_I_13_12", r.TARGETS["feynman_I_13_12"], "proved"),
            ("feynman_I_12_11", r.TARGETS["feynman_I_12_11"], "proved"),
            ("feynman_I_13_12", "5.5906831021579961", "disproved"),
            ("feynman_I_13_12", "x4*x0*x1*(1/x3-1/x2)+(1/(x0-3)-1/(x0-3))", "unresolved"),
        ]
        for task, expression, expected in checks:
            start = time.process_time()
            alarm = min(.5, 5.0)
            import signal
            signal.signal(signal.SIGPROF, r.alarm)
            signal.setitimer(signal.ITIMER_PROF, alarm)
            try:
                result = r.check_one(task, expression, assessor, mpmath.iv)
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            assert result["classification"] == expected, (expression, result)
            if expected == "proved":
                assert result["source_divisor_status"] == "valid"
            if expression == "5.5906831021579961":
                assert result["counterexample"]["difference_interval"]
            if "x0-3" in expression:
                assert result["source_divisor_status"] == "uncertain"
        print("PASS: cold-import timeout corruption reproduced; preloaded assessor proves both laws, disproves archived constant, and refuses invalid-divisor proof")


if __name__ == "__main__":
    main()
