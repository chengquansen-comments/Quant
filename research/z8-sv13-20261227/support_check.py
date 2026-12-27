from pathlib import Path
import numpy as np,json
from collections import defaultdict,Counter
p=Path(__file__).resolve().parent
r=Path('data/local/soxs_template/research')
f=p.with_name('z8-sv01-20261227')/'open/exact.npz'
if not f.exists():f=r/'z8-sv02_20261227/exact.npz'
obs=json.loads((p/'support/trace.json').read_bytes())
a=np.load(f)
px=a['prices'];ds=a['ds'][-len(px):].tolist();ix={d:i for i,d in enumerate(ds)}
g=px.mean(1);ret=np.diff(g,prepend=0)
def regime(n):
 p=np.exp(px)
 ma=np.lib.stride_tricks.sliding_window_view(p,n,axis=0).mean(2)
 up=np.r_[np.zeros(n-1,bool),(p[n-1:]>ma).all(1)]
 balance=np.r_[np.zeros(n-1),np.lib.stride_tricks.sliding_window_view(ret*abs(ret),n).mean(1)]
 return up,balance
def stat(idxs):
 x=sorted(set(idxs));l=-100;n=0
 for t in x:
  if t-l>=21:n+=1;l=t
 return len(x),n,sum(ds[t]>='2025-09-05'for t in x),dict(Counter(ds[t][:4]for t in x))
def eligible(c):
 result=[]
 for ga in ['SOXX','SMH']:
  prev=None;live=None
  for q in obs:
   if q['c']!=c or q['g']!=ga:continue
   i=ix[q['d']]
   if q['actual']!=0:
    live=None
    if prev and abs(prev['extra'])>0 and np.sign(q['actual'])==np.sign(prev['new']) and abs(q['actual']/prev['new']-1)<1e-8:
     live=(i,prev['reason'])
   if live and not q['new'] and q['allowed'] and q['space']>0 and q['shares']>0:
    result.append((i,i-live[0],live[1],q['market'],live[0]))
   if q['new']!=0:live=None
   prev=q
 return result

for c in ('main','stress'):
 print(c)
 for n in [3,5,8]:
  z=eligible(c)
  sel=[q for q in z if q[1]<n and (px[q[0]]>px[q[0]-1]).all()and g[q[0]]>g[q[0]-2]]
  print(n,stat([q[4]for q in sel]),{t:len(set(q[4]for q in sel if q[2]==t)) for t in ('REFILL','WEATHER_COVER')})
 t=[ix[q['d']]for q in obs if q['c']==c and q['extra']and q['reason']=='REFILL']
 up,u=regime(21);_,v=regime(5)
 for n in [2,3,4]:
  print('fire',n,stat([i for i in t if up[i+1-n:i+1].all() and g[i]>g[i-1] and u[i]>0 and v[i]>0]))
