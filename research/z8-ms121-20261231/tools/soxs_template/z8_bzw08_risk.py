"""BZW08: walk-forward distributions from intent information. No live access."""
from .z8_bzw06_phase_r1 import *
def load_rows(c):
 records=[r for r in readtab(decomp,'features')if r['cost']==c]
 assert len(records)==1409
 for r in records:
  for k in list(r):
   if k in ('date','month','cost','case','legacy','role','asset','phase'):continue
   r[k]=int(r[k])if k in ('i','age','spell','A','F','A3','A10','B')else float(r[k])
 return records
def empirical(x):
 v=np.sort(np.asarray(x));n=len(v);p=v[v>0];m=v[v<0]
 if not n:return dict(n=0,avg='',med='',win='',pay='',loss5='',q10='',es='',worst='')
 b=n*.1;i=int(b);s=(sum(v[:i])+(b-i)*v[i])/b
 return dict(n=n,avg=v.mean(),med=np.median(v),win=len(p)/n,pay=-p.mean()/m.mean() if len(p)*len(m) else '',loss5=np.mean(v<=-.05),q10=v[int(math.ceil(b))-1],es=s,worst=v[0])
def summarize(out0,obs,c):
 for role in targets:
  t=[r for r in obs if r['role']==role]
  groups=[('all',t),('post', [r for r in t if r['i']>=1091]),('pre',[r for r in t if r['i']<1091]),('other',[r for r in t if r['case']=='other'])]
  for f in ('case','asset','phase','A','F'):
   groups.extend((f+'_'+str(g),[r for r in t if r[f]==g])for g in sorted({r[f]for r in t}))
  for name,b in groups:
   for col in ['f1','f5','f10','f20']+(['carry']if role=='hold'else []):
    if name!='all'and col!='f5':continue
    q=[r for r in b if np.isfinite(r[col])]
    out0['roles'].append(dict(cost=c,role=role,scope=name,label=col,months=len({r['month']for r in q}),spells=len({r['spell']for r in q}),**empirical([r[col]for r in q])))
  for offset in range(5):
   b=[];prev=-100
   for r in t[offset:]:
    if np.isfinite(r['f5'])and r['i']>=prev+5:b.append(r);prev=r['i']
   out0['nonoverlap'].append(dict(cost=c,role=role,skip=offset,**empirical([r['f5']for r in b])))
  for k in sorted(set(r['month']for r in t)):
   b=[r['f5'] for r in t if r['month']!=k and np.isfinite(r['f5'])]
   out0['dropMonth'].append(dict(cost=c,role=role,omit=k,**empirical(b)))
def measures(y,vals,w):
 # vals and probabilities sorted on training labels, weighted empirical left 10% including partial mass.
 w=w/w.sum();f=np.cumsum(w);idx=np.searchsorted(f,.1)
 win=w[vals>0].sum();loss=w[vals<0].sum()
 rr=(w@np.maximum(vals,0)/win)/(-w@np.minimum(vals,0)/loss)if win*loss>0 else 0.
 es=np.sum(np.maximum(0.,np.minimum(.1,f)-(f-w))*vals)*10
 q=vals[idx];mu=w@vals;p5=w[vals<=-.05].sum()
 crps=w@abs(vals-y)-w@(vals*(2*f-w-1))
 return dict(expected=mu,win=win,pay=rr,es=es,q10=q,loss5=p5,crps=crps,brier=(win-int(y>0))**2,tailBrier=(p5-int(y<=-.05))**2,mse=(y-mu)**2,pin=(y-q)*(.1-int(y<q)),coverage=int(y<=q))
def predict(t,c,scenario='primary',prior=20):
 entries=np.array([r['role']in targets for r in t]);ix=np.arange(len(t))
 labels=np.array([r['f5']for r in t]);months=np.array([r['month']for r in t]);roles=np.array([r['role']for r in t]);phase=np.array([r['phase']for r in t])
 x=np.array([[r[k]for k in ['s5','s15','s40','s45','rolloff']]for r in t])
 assets0=np.array([r['asset']for r in t]);valid=entries&np.isfinite(labels)
 # Case removal also purges training labels straddling any excluded day.
 ban=np.array([scenario=='clean'and r['case']!='other'for r in t])
 purge=np.convolve(ban.astype(int),np.ones(6,int),mode='full')[5:]>0
 for m in sorted(set(months)):
  d=int(np.flatnonzero(months==m)[0])
  if d<504:continue
  train=valid&(ix+5<d)&~purge
  if scenario=='rolling':train&=ix>=d-504
  for j in np.flatnonzero((months==m)&valid&~purge):
   eligible=train&(assets0!=assets0[j])if scenario=='unseenAsset'else train
   ids=np.flatnonzero(eligible)
   if len(ids)<20:continue
   ids=ids[np.argsort(labels[ids])]
   u=labels[ids];s=(roles[ids]==roles[j]).astype(float);g=(phase[ids]==phase[j])
   dif=(x[ids]-x[j])/np.maximum(x[ids].std(axis=0),1.e-8)
   kernel=np.exp(-.5*np.mean(dif*dif,axis=1))
   w=s+prior/len(s);w/=w.sum()
   methods=dict(role=w,phase=s*g+prior*w,structure=s*kernel+prior*w)
   assert max(ids)+5<d
   for mode,weight in methods.items():
    r=t[j]
    yield dict(cost=c,scenario=scenario,prior=prior,mode=mode,i=j,date=r['date'],month=m,role=roles[j],case=r['case'],asset=assets0[j],phase=phase[j],cut=t[max(ids)+5]['date'],fit=len(ids),same=int(s.sum()),y=labels[j],**measures(labels[j],u,weight))
def interval(t,score):
 # Each chronological cluster includes the zero-contribution months between event months.
 days=sorted(set(r['month']for r in t))
 if not days:return ('','','')
 anchor=np.arange(np.datetime64(min(days)),np.datetime64(max(days))+1,dtype='datetime64[M]')
 blocks={str(m):i for i,m in enumerate(anchor)}
 b=np.zeros(len(anchor));g=b.copy()
 for r in t:
  z=blocks[r['month']];b[z]+=r['base'+score];g[z]+=r[score]
 n=len(b);sel=np.random.default_rng(20261230).integers(0,n,(2000,(n+2)//3))
 ix=((sel[:,:,None]+np.arange(3))%n).reshape(2000,-1)[:,:n]
 x=b[ix].sum(1);y=g[ix].sum(1);lo,hi=np.quantile(1-y[x>1.e-12]/x[x>1.e-12],[.025,.975])
 return 1-g.sum()/b.sum(),lo,hi
def audit_forecast(tables,rr,c):
 for scenario,prior in [('primary',20),('primary',10),('primary',40),('rolling',20),('clean',20),('unseenAsset',20)]:
  r=list(predict(rr,c,scenario,prior))
  base1={w['i']:w for w in r if w['mode']=='role'}
  fields=['crps','mse','brier','tailBrier','pin']
  for v in r:
   v.update({'base'+k:base1[v['i']][k]for k in fields})
  tables['forecasts']+=r
  for mode in ('role','phase','structure'):
   a0=[v for v in r if v['mode']==mode]
   for name in ['all',*targets,*assets,'other','silver','oil']:
    b=[v for v in a0 if name in ('all',v['asset'],v['role'],v['case'])]
    if not b:continue
    means={k:np.mean([v[k]for v in b])for k in ['expected','win','pay','es','loss5','coverage',*fields]}
    perf={'gain_'+k:1-means[k]/np.mean([v['base'+k]for v in b]) for k in fields}
    _,lo,hi=interval(b,'crps')
    tables['test'].append(dict(cost=c,mode=mode,prior=prior,scenario=scenario,scope=name,months=len({v['month']for v in b}),start=b[0]['date'],end=b[-1]['date'],**means,**perf,lo=lo,hi=hi,**{'obs_'+k:t for k,t in empirical([v['y']for v in b]).items()}))
def main():
 corrected()
 if (risk/'results.json').exists():verify(risk);return
 spec(risk,'BZW08',dict(parent='00-freeze',additional='When role unavailable, no fit. Three empirical distributions use identical dated rows. Prior = 20 observations. Phase conditions on six states. Structure kernel exp(-0.5 mean squared standardized feature difference), four log speeds plus 5-period outgoing base. Loss5 at -5%. Purge crossing clean. First available 504-day monthly cutoff.'),[prep,decomp],__file__)
 tabs=defaultdict(list)
 for c in COST:
  t=load_rows(c);summarize(tabs,t,c);audit_forecast(tabs,t,c)
  print(c,len(tabs['forecasts']),flush=True)
 save(risk,tabs)
if __name__=='__main__':main()

