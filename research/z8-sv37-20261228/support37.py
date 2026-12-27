from pathlib import Path
import json,csv,numpy as np,collections
from collections import Counter
R=Path('data/local/soxs_template/research')
S=R/'z8-sv33_20261228'; r=R/'z8-sv37_20261228'
D=Path('research/z8-sv37-20261228')
def read(p):return json.loads(p.read_bytes())
def rows(n,p=D):return list(csv.DictReader((p/(n+'.csv')).open(encoding='utf-8-sig')))

from collections import Counter
s=S/'inside-r3'
idx=read(s/'index.json')
def support(v):
 ix=np.flatnonzero(v);last=-100;n=0
 for i in ix:
  if i-last>=21:n+=1;last=i
 return len(ix),int(sum(np.diff(np.r_[0,v.astype(int)])==1)),n
with np.load(s/'paths.npz')as z:
 d=z['dates'][-1301:-1]
 for c in ('main','stress'):
  i=next(e['i']for e in idx if e['cost']==c and e['case']=='normal' and 'SV33-compact'in e['key'])
  y=z[str(i)+'_x'][-1301:-1];lev=z[str(i)+'_levels'][-1301:-1,0]
  g=y[:,2]/y[:,8]
  print(c,'positions by baseline gear',[(str(u),support(lev==u))for u in sorted(set(lev))])
  for t in [.6,.7,.8,.9,1.]:print('exposure',t,support(g>=t),support(g<t))
  print('events',Counter(j[1]for j in json.loads(z[str(i)+'_log'].item())))
p=R/'z6-v7-replay-inputs_20261220'
import pickle,hashlib
data=p/'signals.pickle'
assert hashlib.sha256(data.read_bytes()).hexdigest()==read(p/'receipt.json')[data.name]
signals=pickle.loads(data.read_bytes())
for f in ['bull','above200','above20','rising20','bubble','top']:
 q=np.array([bool(signals[t]['SMH'][f])for t in d]);print(f,support(q),support(~q))
for n in [3,5,10,21]:
 px=np.load(R/'z8-sv02_20261227'/'exact.npz');u=px['prices'];ds=px['ds'][-len(u):].tolist()
 g=u.mean(1)
 i=np.array([ds.index(t)for t in d])
 gap=(g[i]-g[i-n])/np.sqrt(np.sum([(g[i-j]-g[i-j-1])**2 for j in range(n)],axis=0))
 print('trend',n,[(t,support(gap<t))for t in (-1.25,-1,-.75,0,.75,1)])

