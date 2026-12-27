from pathlib import Path
import csv,numpy as np,json
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent.with_name('z8-sv19-20261227')
R=Path('data/local/soxs_template/research/z8-sv19-21_20261227')
def rows(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
if (D/'inside').exists():R=D
log=rows(R/'inside/sizes.csv'); data=rows(D/'orders.csv')
from datetime import date
def week(d):return date.fromisoformat(d).isocalendar()[:2]
def run(c):
 b={(int(q['leg']),q['signal']):q for q in data if q['cost']==c and q['key'].startswith('Z8.SV12-')}
 y={(int(q['leg']),q['signal']):q for q in data if q['cost']==c and q['key'].startswith('Z8.SV19-')}
 ds=list(dict.fromkeys(d for l,d in b))
 T=[]
 for q in log:
  if q['cost']!=c or not q['key'].startswith('Z8.SV19-early') or not float(q['fill']):continue
  i=ds.index(q['signal']);l=int(q['leg']);j=i+1
  while j<len(ds) and week(b[l,ds[j]]['day'])==week(q['day']):j+=1
  if j==len(ds):continue
  base=b[l,ds[j]];act=y[l,ds[j]]
  target=float(base['qty'])*float(base['order'])>0 and int(base['same'])and not int(base['pending']) 
  missing=bool(target and not float(act['order']))
  T.append((i,l,j-i,bool(target),missing,q['signal'],base['day'],abs(float(act['ratio'])),float(act['tolerance']),int(q['strict'])))
 return T
for c in ['main','stress']:
 t=run(c)
 ds0=[q["day"] for q in data if q["cost"]==c and q["key"].startswith("Z8.SV12-") and q["leg"]=="0"]
 for n in [1,2,3,4]:
  a=[q for q in t if q[2]<=n]
  days=sorted(set(q[0]for q in a));last=-100;cnt=0
  for i in days:
   if i-last>=21:cnt+=1;last=i
  print(c,n,len(a),len(days),cnt,Counter((q[3],q[4])for q in a),Counter(q[5][:4]for q in a))
 print([q for q in t if q[4]])
 print('all',len(t),Counter((q[3],q[4])for q in t))
 for wd in (2,3,4):
  sel=[q for q in t if date.fromisoformat(ds0[q[0]]).weekday()>=wd]
  print('execution weekday',wd,len(sel),Counter((q[3],q[4])for q in sel))

