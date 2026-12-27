from pathlib import Path
import csv,json,numpy as np
from datetime import date
from collections import Counter,defaultdict
H=Path(__file__).resolve().parent
P=H.with_name('z8-sv23-20261227')
U=H.with_name('z8-sv19-20261227')
def rows(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
a=rows(U/'orders.csv')
e=rows(P/'episodes.csv')
t=json.loads((U/'opportunities.json').read_bytes())
def setup(c):
 days=sorted({q['signal'] for q in a})
 idx={d:i for i,d in enumerate(days)}
 buf={}
 for q in a:
  if q['cost']!=c or '12-earthMetal@'not in q['key']:continue
  l=int(q['leg']);d=q['signal'];r=float(q['ratio']);tol=float(q['tolerance'])
  value=np.sign(float(q['qty']))*r/tol if tol and int(q['same'])and not int(q['pending'])else 0.
  buf[l,d]=dict(u=value,day=q['day'],asset=q['asset'],same=int(q['same']),pending=int(q['pending']),gap=float(q['gap']),qty=float(q['qty']),order=float(q['order']))
 for q in t:
  if q['cost']==c and q['d']in idx:buf[q['leg']%3,q['d']]['action']=q['action']
 return days,idx,buf
def support(c):
 ds,ix,b=setup(c)
 sel=[q for q in e if q['cost']==c and q['case']=='normal'and '23-shared' in q['key']]
 for pop,dls in [('raw',[(l,d)for (l,d),v in b.items() if v['action']=='defer']),('pilot',[(int(q['leg']),q['signal']) for q in sel])]:
  def stat(z):
   days=sorted(set(ix[d]for l,d in z));init=-100;n=0
   for i in days:
    if i-init>=21:init=i;n+=1
   return len(z),len(days),n,dict(Counter(ds[i][:4]for i in days))
  print(c,pop,stat(dls))
  for n in (1,2,3):
   for f in ([1,1.25,1.5,2] if n<=2 else [1]):
    zz=[(l,d)for l,d in dls if ix[d]+1>=n and all(b[l,x]['action']=='defer' and b[l,x]['u']>=f-1.e-9 and b[l,x]['asset']==b[l,d]['asset']for x in ds[ix[d]-n+1:ix[d]+1])]
    print(n,f,stat(zz))
  print('ratio median',np.percentile([b[l,d]['u'] for l,d in dls],[10,25,50,75,90]))
if __name__=='__main__':
 for c in ('main','stress'):support(c)
