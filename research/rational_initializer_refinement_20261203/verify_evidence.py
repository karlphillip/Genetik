#!/usr/bin/env python3
"""Read-only validation of the frozen rational initializer diagnostic."""
import ast, csv, gzip, hashlib, importlib.util, json, math, sys
sys.dont_write_bytecode = True
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok: raise SystemExit('FAIL: '+msg)
def load_assessor():
    spec=importlib.util.spec_from_file_location('study_assess',ROOT/'source/assess.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def poly(node):
    if isinstance(node,ast.Expression): return poly(node.body)
    if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)): return {0:Fraction(str(node.value))}
    if isinstance(node,ast.Name) and node.id=='x0': return {1:Fraction(1)}
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub): return {k:-v for k,v in poly(node.operand).items()}
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='powi' and len(node.args)==2:
        a=poly(node.args[0]); n=ast.literal_eval(node.args[1]); require(isinstance(n,int) and 0<=n<=8,'invalid integer power')
        out={0:Fraction(1)}
        for _ in range(n): out=mul(out,a)
        return out
    if isinstance(node,ast.BinOp):
        a,b=poly(node.left),poly(node.right)
        if isinstance(node.op,ast.Add): return padd(a,b)
        if isinstance(node.op,ast.Sub): return padd(a,{k:-v for k,v in b.items()})
        if isinstance(node.op,ast.Mult): return mul(a,b)
        if isinstance(node.op,ast.Div):
            require(set(b)<= {0} and b.get(0,0)!=0,'nonconstant nested divisor is not supported in frozen rational outputs')
            return {k:v/b[0] for k,v in a.items()}
    raise SystemExit('FAIL: unsupported offered expression form')
def padd(a,b):
    c=dict(a)
    for k,v in b.items(): c[k]=c.get(k,Fraction(0))+v
    return {k:v for k,v in c.items() if v}
def mul(a,b):
    c={}
    for i,x in a.items():
        for j,y in b.items(): c[i+j]=c.get(i+j,Fraction(0))+x*y
    return {k:v for k,v in c.items() if v}
def degree(p): return max(p,default=0)
def expr_shape(text):
    tree=ast.parse(text,mode='eval').body
    if isinstance(tree,ast.BinOp) and isinstance(tree.op,ast.Div):
        n,d=poly(tree.left),poly(tree.right)
    else: n,d=poly(tree),{0:Fraction(1)}
    # The frozen expressions have no cancellable polynomial factors except /1.
    return degree(n),degree(d),tree,n,d

def verify_source_manifest(path):
    for line in path.read_text().splitlines():
        digest, rel=line.split('  ',1)
        candidate=(ROOT/rel).resolve()
        if candidate.is_file(): actual=sha(candidate)
        else:
            # Original frozen recipes recorded their build executable under /tmp.
            archived=[ROOT/'binaries/genetik-study-v1.gz',ROOT/'binaries/genetik-study-v2.gz']
            match=None
            for archive in archived:
                if archive.is_file():
                    with gzip.open(archive,'rb') as stream: archive_sha=hashlib.sha256(stream.read()).hexdigest()
                    if archive_sha==digest: match=archive; break
            require(match is not None,f'unavailable frozen source artifact {rel} ({digest})')
            with gzip.open(match,'rb') as stream: actual=hashlib.sha256(stream.read()).hexdigest()
        require(actual==digest,f'source hash mismatch: {rel}')

def main():
    verify_source_manifest(ROOT/'SOURCE-SHA256SUMS')
    verify_source_manifest(ROOT/'SOURCE-SHA256SUMS-v2')
    for version, frozen in [('v1',ROOT/'frozen'),('v2',ROOT/'frozen-v2')]:
        line=(frozen/'PROGRAM.sha256').read_text().split()
        require(len(line)==2 and line[1]=='program.json' and sha(frozen/'program.json')==line[0],f'{version} frozen program hash mismatch')
    for name,digest in [('genetik-study-v1.gz','2033d324031faae97403328736ff892d72ed8feeb638c634192f029ca3057582'),('genetik-study-v2.gz','c6eeff5da954d90397ef7ae36cbc1bc3042032f9cdafc6bc3a0f2bb278ca2f38')]:
        with gzip.open(ROOT/'binaries'/name,'rb') as stream: require(hashlib.sha256(stream.read()).hexdigest()==digest,f'{name} executable archive mismatch')
    for p,digest in json.loads((ROOT/'plan/input-hashes.json').read_text()).items(): require(sha(ROOT/'inputs'/p)==digest,f'input hash mismatch: {p}')
    # Every receipt hash and archived canonical ledger snapshot is checked.
    receipt_lines=(ROOT/'results/receipt-sha256.txt').read_text().splitlines()
    for line in receipt_lines:
        digest, rel=line.split('  ',1)
        rid, name=rel.split('/',1)
        path=ROOT/'frozen-v2/runs'/rid/name
        require(path.is_file() and sha(path)==digest,f'receipt checksum mismatch: {rel}')
    ledger_hashes=json.loads((ROOT/'results/ledger-snapshot-hashes.json').read_text())
    for version, files in ledger_hashes.items():
        for name,digest in files.items(): require(sha(ROOT/'results/ledgers'/version/name)==digest,f'{version} ledger snapshot checksum mismatch: {name}')
    v1=json.loads((ROOT/'frozen/runs/task-A-refine_off/receipt.json').read_text())
    require(v1['status']=='nonzero_exit' and v1['returncode']==2 and v1['stdout_bytes']==0,'v1 pre-search failure record changed')
    require((ROOT/'frozen/runs/task-A-refine_off/stderr.bin').read_text()=='adapter_error=missing string field: mode\n','v1 failure detail changed')
    raw_bytes=(ROOT/'results/raw.jsonl').read_bytes()
    frozen_hash=(ROOT/'results/FROZEN-WINNERS.sha256').read_text().split()[0]
    require(hashlib.sha256(raw_bytes).hexdigest()==frozen_hash,'frozen winner record hash mismatch')
    raw=[json.loads(line) for line in raw_bytes.decode().splitlines() if line.strip()]
    expected=[('A','refine_off'),('A','refine_on'),('B','refine_off'),('B','refine_on')]
    require([(r['task'],r['mode']) for r in raw]==expected,'winner records missing, duplicated, reordered, or unexpected')
    require(all(r['seed']==202612031 and r['process_status']=='completed' and r['bounded_process_status']=='completed' for r in raw),'a public search did not complete as frozen')
    require(all(r['initializer_offered'] and r['admitted'] and r['candidate_evaluations']==120 for r in raw),'provider offer/admission or candidate budget mismatch')
    for r in raw:
        receipt=ROOT/'frozen-v2/runs'/r['run_id']/'receipt.json'
        stdout=ROOT/'frozen-v2/runs'/r['run_id']/'stdout.bin'
        require(json.loads(receipt.read_text())['status']=='completed','receipt status mismatch')
        require(json.loads(stdout.read_text())['task']==r['task'],'stdout task mismatch')
    scorer=load_assessor()
    assessment=json.loads((ROOT/'results/assessment.json').read_text())
    enriched=json.loads((ROOT/'results/refinement-assessment.json').read_text())
    require(len(assessment['rows'])==len(enriched['rows'])==4,'assessment row count mismatch')
    by={(r['task'],r['mode']):r for r in assessment['rows']}
    en={(r['task'],r['mode']):r for r in enriched['rows']}
    for rec in raw:
        key=(rec['task'],rec['mode']); a=by[key];e=en[key]
        training=scorer.rows(ROOT/f"inputs/task-{rec['task']}-training.csv")
        heldout=scorer.rows(ROOT/f"inputs/task-{rec['task']}-heldout.csv")
        for model_field,score_field,train_score in [('offered_equation','offered_heldout','initializer_training_mse'),('winner_equation','winner_heldout','winner_training_mse')]:
            train=scorer.score(rec[model_field],training); test=scorer.score(rec[model_field],heldout)
            require(abs(train['mse']-rec[train_score])<=1e-14,f'{key} training score mismatch for {model_field}')
            norm=test['rmse']/max(1.0,math.sqrt(math.fsum(y*y for _,y in training)/len(training)))
            require(abs(norm-a[score_field]['normalized_rmse'])<=1e-14,f'{key} held-out score mismatch for {model_field}')
        nd,dd,tree,n,d=expr_shape(rec['offered_equation'])
        require((e['offered_numerator_degree'],e['offered_denominator_degree'])==(nd,dd),f'{key} reported degree mismatch')
        # Preserve source division: its divisor must have strict equal-sign endpoints.
        divisor=tree.right if isinstance(tree,ast.BinOp) and isinstance(tree.op,ast.Div) else None
        if divisor is not None:
            dp=poly(divisor); left=dp.get(0,Fraction(0))-dp.get(1,Fraction(0)); right=dp.get(0,Fraction(0))+dp.get(1,Fraction(0))
            require(left*right>0 and left!=0 and right!=0,f'{key} source divisor has zero/crossing on [-1,1]')
            minimum=float(min(abs(left),abs(right)))
            require(abs(minimum-e['source_divisor_checks'][0]['minimum_absolute_value'])<1e-12,f'{key} divisor minimum mismatch')
        require(e['search_improved_initializer_training'] is False and e['search_improved_initializer_heldout'] is False,'search improvement label mismatch')
    require(sum(r['winner_heldout']['recovered'] for r in enriched['rows'])==1,'recovery count mismatch')
    require(json.loads((ROOT/'results/ledgers/v1/process-budget.json').read_text())['invocations_reserved']==1,'v1 ledger accounting mismatch')
    require(json.loads((ROOT/'results/ledgers/v2/process-budget.json').read_text())['invocations_reserved']==4,'v2 ledger accounting mismatch')
    manifest=(ROOT/'EVIDENCE-SHA256SUMS').read_text().splitlines()
    for line in manifest:
        digest, rel=line.split('  ',1)
        require(sha(ROOT/rel)==digest,f'additive evidence checksum mismatch: {rel}')
    print('PASS: frozen hashes, pre-search failure, four public outputs, scores, degrees, divisors, receipts, ledgers, and additive manifest verified')
if __name__=='__main__': main()
