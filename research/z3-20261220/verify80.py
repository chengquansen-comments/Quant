"""Read-only standard library audit. Run from the handoff snapshot."""
import json,hashlib,math
from pathlib import Path
r=Path(__file__).resolve().parent/'data/local/soxs_template/research'
folder=r/'z3-size-80_20261220'
out=json.loads((folder/'results.json').read_bytes())
for k,h in {**out['artifacts_sha256'],'protocol.json':out['protocol_sha256']}.items():
 if hashlib.sha256((folder/k).read_bytes()).hexdigest()!=h:raise ValueError(k)
data=json.loads((folder/'ledger.json').read_bytes())
dates=data['dates']
from datetime import date
years=(date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days/365.25
prefix=json.loads((r/'z3-budget-79_20261220/ledger.json').read_bytes())
if dates[:len(prefix['dates'])]!=prefix['dates']:raise ValueError('history')
def check(x,y):
 if not math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-9):raise ValueError((x,y))
for k,row in data['paths'].items():
 for c,t in row.items():
  a=out['results'][k][c];v=t['nav']
  check((v[-1]/v[0])**(1/years)-1,a['cagr'])
  peak=dd=0.
  for b in t['calendar']:
   peak=max(peak,b);dd=max(dd,1-b/peak)
  check(dd,a['calendar_dd'])
  if k.startswith('Z3.81-'):check(sum(b/z-1 for z,b in zip(v,v[1:]))*v[0],a['pnl'])
  else:check(v[-1]-v[0],a['pnl'])
  if k.startswith('Z3.80-100000-'):
   cap=k.split('-')[-1].split('@')[0]
   prior={'Z2':'z2@1.3.0','b60':'Z3.51-no-short@0.1.0'}.get(cap,'Z3.73-'+cap[1:]+'@0.1.0')
   for x,y in zip(v,prefix['paths'][c][prior]['nav']):check(x,y)
print('OK',len(data['paths'])*2,dates[0],dates[-1])
