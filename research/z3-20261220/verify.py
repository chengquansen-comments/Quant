"""Offline verification. Python 3.10+ standard library only."""
import json,hashlib
from pathlib import Path
from datetime import date
root=Path(__file__).resolve().parent
def load(f):return json.loads(f.read_bytes())
def check(f,h):
 if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError(f)
for name,h in load(root/'manifest.json').items():check(root/name,h)
base=root/'data/local/soxs_template'
reg=base/'research_champions'
pointer=load(reg/'active_z3.json')
check(reg/pointer['record'],pointer['sha256'])
for name,h in load(reg/pointer['record'])['evidence'].items():check(root/name,h)
folder=base/'research/z3-factorial-77_20261220'
results=load(folder/'results.json')['results']
ledger=load(folder/'ledger.json')
dates=ledger['dates']
years=(date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days/365.25
for c,t in ledger['paths'].items():
 for k,v in t.items():
  peak=dd=0
  for x in v['calendar']:
   peak=max(peak,x)
   dd=max(dd,1-x/peak)
  growth=(v['nav'][-1]/v['nav'][0])**(1/years)-1
  row=results[c][k]['normal']
  if max(abs(growth-row['cagr']),abs(dd-row['calendar_dd']))>1e-9:raise ValueError(k)
  if k==pointer['strategy']:print(c,k,f'{growth:.2%}',f'{dd:.2%}')
print('OK',len(results),len(t),dates[0],dates[-1])
