"""Run with Python 3.12, exclusively offline. Never overwrite the initial evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parent

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    for label in ['freeze.json','manifest.sha256.json']:
        for path,expected in json.loads((ROOT/label).read_text(encoding='utf8')).items():
            if digest(ROOT/path)!=expected:
                raise ValueError('hash mismatch '+path)
    print('SHA256 PASS',flush=True)

def run(out):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose a new output directory')
    out.mkdir(parents=True,exist_ok=True)
    child=dict(os.environ,PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for name in ['protect','five','evaluate','episode','diagnose','verify']:
        print('run',name,flush=True)
        task=[sys.executable,'-B',str(ROOT/(name+'.py')),'--out',str(out)]
        if name=='verify':
            v=subprocess.check_output(task,env=child,cwd=ROOT).decode('utf-8').strip()
            if not v.startswith('PASS '):raise ValueError('reconciliation')
            (out/'reconciliation.json').write_bytes((v[5:]+'\n').encode('utf8'))
            print(v)
        else:
            subprocess.run(task,env=child,cwd=ROOT,check=True)
    ref=ROOT/'evidence'
    diff=[f.name for f in ref.iterdir() if not (out/f.name).is_file() or digest(f)!=digest(out/f.name)]
    if diff:
        print('Byte differences (check library versions and floating point platform):',diff)
        import pandas as pd
        for name in diff:
            if name.endswith('.json'):
                if json.loads((out/name).read_text())!=json.loads((ref/name).read_text()):
                    raise ValueError(name)
            else:
                x,y=(pd.read_csv(q/name,float_precision='round_trip') for q in (out,ref))
                pd.testing.assert_frame_equal(x,y,check_exact=False,rtol=1e-10,atol=1e-10)
    print('PASS',len(list(ref.iterdir())),'results,',len(diff),'byte differences')
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,default=ROOT/'replication')
    cli.add_argument('--verify-only',action='store_true')
    args=cli.parse_args()
    verify()
    if not args.verify_only:run(args.out.resolve())
