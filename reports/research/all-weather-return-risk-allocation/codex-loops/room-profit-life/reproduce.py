"""Python 3.12.14, NumPy 2.3.5, pandas 3.0.1. No data fetch required."""
import hashlib,json,sys,subprocess,os
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
out=Path('replay')
if out.exists() and any(out.iterdir()):raise SystemExit('Use a clean extraction directory to protect existing results')
os.environ.update(PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
for name in ['optimize','analyze','paper','review','life']:
    subprocess.run([sys.executable,'-B',name+'.py','--out',str(out)],check=True)
subprocess.run([sys.executable,'-B','verify_dec.py',str(out)],check=True)
mismatches=[f.name for f in Path('evidence').iterdir() if f.read_bytes()!=(out/f.name).read_bytes()]
if mismatches:
    import pandas as pd
    for f in mismatches:
        a,b=(pd.read_csv(q/f,float_precision='round_trip') for q in [Path('evidence'),out])
        pd.testing.assert_frame_equal(a,b,check_exact=False,rtol=1e-9,atol=1e-9)
print('PASS',len(list(out.iterdir())),'tables, byte differences:',mismatches)
