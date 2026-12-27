from pathlib import Path
from collections import Counter
import numpy as np,json
p=Path(__file__).resolve().parent.with_name('z8-sv13-20261227')
a=json.loads((p/'support/trace.json').read_bytes())
f=p.with_name('z8-sv01-20261227')/'open/exact.npz'
z=np.load(f if f.is_file()else 'data/local/soxs_template/research/z8-sv02_20261227/exact.npz')
px=z['prices'];ds=z['ds'][-len(px):].tolist();ix={d:i for i,d in enumerate(ds)}
g=px.mean(1)


x=json.loads(Path(__file__).with_name('opportunities.json').read_bytes())
def count(t):
 r=sorted(set(t));n=0;prev=-100
 for i in r:
  if i-prev>=21:n+=1;prev=i
 return len(r),n,dict(Counter(ds[i][:4] for i in r))
def points(c):
 w=[];f=[]
 for k in sorted(set(q['leg'] for q in x if q['cost']==c)):
  last=None;anchor=1.;red=None;enter=-10000
  for q in x:
   if k!=q['leg']:continue
   if not last or q['asset']!=last['asset'] or not q['shares']:
    red=None;anchor=last['nav'] if last else 1.;enter=ix.get(q['d'],-1000)
   elif last['action']=='trim' and abs(q['shares'])<abs(last['shares'])-1e-12:red=ix.get(q['d'],-1000)
   elif abs(q['shares'])>abs(last['shares'])+1e-12:red=None
   if q['d']>='2021-10-06':
    i=ix[q['d']]
    if q['action']=='defer':w.append((i,i-red if red!=None else 9999,k,q['asset']))
    if q['action']=='trim':f.append((i,q['nav']/anchor-1,i-enter,k))
   last=q
 return w,f
for c in ('main','stress'):
 w,f=points(c)
 allow={q['d'] for q in a if q['c']==c and q['allowed'] and q['g']=='SOXX' and (q['reason'] or 'ok') in ('ok','REFILL','RESTORE')}&{q['d']for q in a if q['c']==c and q['allowed'] and q['g']=='SMH' and (q['reason'] or 'ok') in ('ok','REFILL','RESTORE')}
 block={q['d'] for q in a if q['c']==c and q['new']<0}
 print(c,len(block),len(allow))
 for n in (5,10,15):
  for safe in [False,True]:
   good=[(i,k) for i,age,k,s in w if age<n and (px[i]>px[i-1]).all() and g[i]>g[i-2] and ds[i] not in block and (not safe or ds[i] in allow)]
   print('wood',n,safe,count(i for i,k in good),len(good))
 for n in (16,21,26):
  for safe in [False,True]:
   good=[i for i,ratio,*_ in f if ratio>0 and g[i]>g[i-n] and ds[i] not in block and(not safe or ds[i] in allow)]
   print('fire',n,safe,count(good),len(good))

