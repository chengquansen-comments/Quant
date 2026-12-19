"""Verify the paired calendars and headline comparisons from the published paths."""
from pathlib import Path
import json,math,hashlib
base=Path(__file__).resolve().parent/'data/local/soxs_template'
root=base/'research'
def load(folder,name):return json.loads((root/folder/name).read_bytes())
def check(a,b):
 if not math.isclose(a,b,abs_tol=1e-9,rel_tol=1e-9):raise ValueError((a,b))
for folder in [root/'z3-basket-78_20261220',*root.glob('z3-budget-79*_20261220')]:
 if not (folder/'results.json').exists():continue
 r=load(folder,'results.json')
 for name,h in dict(r['artifacts_sha256'],**{'protocol.json':r['protocol_sha256']}).items():
  if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=h:raise ValueError(folder/name)
raw=load('z3-budget-79_20261220','ledger.json')
audit=load('z3-budget-79-audit_20261220','ledger.json')['phase']
i=raw['dates'].index('2025-09-05')
assert len(raw['dates'])-1-i==318
for c,t in raw['paths'].items():
 for level in [0,5,10,15,20,30,40,50,60]:
  ks=[f'Z3.73-{level}@0.1.0' if level!=60 else 'Z3.51-no-short@0.1.0',f'Z3.79-three-{level}@0.1.0']
  if t[ks[0]]['nav'][:i+1]!=t[ks[1]]['nav'][:i+1]:raise ValueError(ks)
  for k in ks:
   y=t[k]['nav']
   check(y[-1]/y[i]-1,audit[c]['post'][k]['total'])
   if level==20:print(c,k,format(audit[c]['post'][k]['relative'],'.2%'))
print('Paired curves verified')
