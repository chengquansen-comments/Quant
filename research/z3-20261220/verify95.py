"""Recalculate all 21 new and both reference trajectories without external packages."""
import json,hashlib,math
from pathlib import Path
root=Path(__file__).resolve().parent
if not (root/'data').exists():root=Path.cwd()
for run in ('stability-95','stability-99','stability-check','blocks'):
 f=root/'data/local/soxs_template/research'/('z3-shadow-'+run+'_20261220')
 a=json.loads((f/'results.json').read_bytes())
 for k,h in dict(a['artifacts_sha256'],**{'protocol.json':a['protocol_sha256']}).items():
  if hashlib.sha256((f/k).read_bytes()).hexdigest()!=h:raise ValueError(k)
 if 'audits' in a:
  l=json.loads((f/'ledger.json').read_bytes())
  for k,series in l['paths'].items():
   for c,v in series.items():
    y=v['nav'];stats=a['results'][k][c]['fixed'];peak=dd=0
    for x in v['calendar']:
     peak=max(peak,x);dd=max(dd,1-x/peak)
    if abs(75000*sum(b/t-1 for t,b in zip(y,y[1:]))-stats['pnl'])>1e-5 or abs(dd-stats['calendar_dd'])>1e-9:raise ValueError((k,c))
 print(run,'OK')
