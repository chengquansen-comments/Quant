"""BZR06-08. Ledger integrity, contribution and anti-selection checks. Offline."""
from .z8_bzr05_check import *
from collections import defaultdict
def read_all():
 paths={}
 for d,arms0 in [(trial,['JLR96',*arms]),(opt,list(modes)),(check,['low','high'])]:
  for k in arms0:
   for c in COST:paths[c,k]=loadp(d,c,k)
 return paths
def ret(x):return np.diff(x['nav'])/x['nav'][:-1]
def match(x,b):
 # Sleeve-wise static attribution, sizing/cost already in each series.
 goal=np.minimum(x['rows'][:,4:7].mean(0),b['rows'][:,4:7].mean(0))
 def calc(z):
  vals=z['rows'];f=goal/np.maximum(1.e-12,vals[:,4:7].mean(0));r=vals[:,:3]@f
  assert abs(np.mean(vals[:,4:7]@f)-sum(goal))<1.e-10
  v=np.cumprod(np.r_[1.,1+r]);g=v[-1]**(365.25/2047)-1
  return v[-1],g,max(1-v/np.maximum.accumulate(v))
 (tx,gx,dx),(tb,gb,db)=calc(x),calc(b)
 return dict(matched=sum(goal),matchedDelta=tx/tb-1,matchedCAGR=gx-gb,matchedDD=dx-db)
def metrics(rows,p,k,c):
 x=p[c,k];y=p[c,'F'];ds=a.dates
 np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=2.e-10)
 np.testing.assert_allclose(x['rows'][:,:3].sum(1),ret(x),atol=1.e-9)
 bins=dict(a.spans,listing=(1234,1409),unmixed=(1339,1409))
 t=np.array([int(d[:4])for d in ds[1:]])
 for year in np.unique(t):
  pos=np.flatnonzero(t==year);bins[str(year)]=(pos[0],pos[-1]+1)
 for phase,(l,r) in bins.items():
  u=ret(x)[l:r];v=ret(y)[l:r];high=v>0
  rows['metrics'].append(dict(key=k,cost=c,phase=phase,start=ds[l],end=ds[r],n=r-l,**stats(x,l,r),capture=u[high].sum()/v[high].sum(),missed=np.maximum(v[high]-u[high],0).sum(),relative=x['nav'][r]/x['nav'][l]/(y['nav'][r]/y['nav'][l])-1))
 if k=='F':return
 delta=np.diff(np.log(x['nav']/y['nav']));delta[abs(delta)<1.e-11]=0
 groups={ds[i]:float(delta[i:i+63].sum())for i in range(0,len(delta),63)}
 e=rb.concentration(groups)
 for d,t in groups.items():rows['events'].append(dict(key=k,cost=c,date=d,logDelta=t))
 w={}
 for width in (126,252):
  for tail in (False,True):
   report=rb.windows(ds,x['nav'],y['nav'],width,tail)
   w['win'+str(width)+('T'if tail else 'H')]=report['wins']/report['count']
   for z in report['rows']:rows['windows'].append(dict(key=k,cost=c,width=width,tail=tail,**z))
 cash=np.prod(1+x['rows'][:,:2].sum(1))/np.prod(1+y['rows'][:,:2].sum(1))-1
 rows['robustness'].append(dict(key=k,cost=c,**e,**w,**match(x,y),ex1=np.expm1(delta.sum()-sum(sorted([v for v in groups.values()if v>0],reverse=True)[:1])),ex3=np.expm1(delta.sum()-sum(sorted([v for v in groups.values()if v>0],reverse=True)[:3])),cashCoreDelta=cash,thirdDelta=(x['rows'][:,2]-y['rows'][:,2]).sum()*S))
def audit_family(rows,p):
 candidates=['F']+[k for k in modes if k!='Z']
 families={'loop':candidates+['low','high'],'allLocal':[*candidates,'low','high','P','T','Z','E','M','G','C']}
 for kind,names in families.items():
  seen=set();keys=[]
  for k in names:
   fingerprint=b''.join(np.rint(ret(p[c,k])*1e10).astype('i8').tobytes()for c in COST)
   if fingerprint not in seen:keys.append(k);seen.add(fingerprint)
  mat={c:np.stack([ret(p[c,k])for k in keys],1)for c in COST}
  for n in (6,8):
   test=rb.audit.pbo(mat,n,keys)
   rows['pbo'].append(dict(family=kind,n=len(keys),blocks=n,pbo=test['pbo'],splits=len(test['splits'])))
   for z in test['splits']:rows['folds'].append(dict(family=kind,blocks=n,**z))
  for c in COST:
   for i,k in enumerate(keys):
    d=rb.dsr(mat[c],i,len(keys))
    rows['dsr'].append(dict(family=kind,key=k,cost=c,adjusted=d['adjusted']if d else None))
 for train in ['rolling','expanding']:
  for l in range(505,1409,126):
   end=min(l+126,1409);start=0 if train=='expanding'else l-505
   def score0(k):return min(a.z.metric(p[c,k],start,l-1)['calmar']for c in COST)
   key=max(candidates,key=score0)
   for c in COST:
    def total(k):return p[c,k]['nav'][end]/p[c,k]['nav'][l]
    rows['walk'].append(dict(method=train,key=key,cost=c,start=a.dates[l],end=a.dates[end],n=end-l,relative=total(key)/total('F')-1,net=total(key)-1,base=total('F')-1))
def oil(rows,p,c):
 z=inputs();days=z.dates.tolist()
 for k in ('G','F','M','P','T'):
  t=readtab(trial,c+'-'+k+'-fills')
  def col(n):return np.array([float(r[n])for r in t])
  # Independently check linear P&L from settled inventory and changes, before any rescaling.
  cash=col('old')*(col('mark1')-col('mark0'))+col('filled')*(col('mark1')-col('limit'))-col('fee')+col('funding')
  np.testing.assert_allclose(cash,col('pnl'),atol=1e-7)
  gap=col('missing')*col('old')*col('mark0')
  order=abs(col('order'))*col('limit');done=col('notional')
  rows['fills'].append(dict(cost=c,key=k,active=len(t),notional=done.sum(),required=order.sum(),ratio=done.sum()/order.sum(),fee=sum(col('fee')),fund=sum(col('funding')),net=sum(cash),less=order.sum()-done.sum(),deficits=sum(col('leaves')>.0100001),gapExposure=max(gap),gap50bps=.005*max(gap)))
 for k,base in [('F','E'),('F','G'),('T','F'),('P','F'),('C','F'),('M','F'),('L','F'),(leader(),'F')]:
  x=p[c,k];y=p[c,base];r=x['rows']-y['rows']
  for m in sorted(set(q[:7]for q in a.dates[1234:-1])):
   pos=np.array([i for i,d in enumerate(a.dates[:-1])if d[:7]==m])
   diff=np.diff(np.log(x['nav']/y['nav']))[pos].sum()
   rows['monthly'].append(dict(cost=c,key=k,base=base,month=m,relative=np.expm1(diff),crypto=r[pos,0].sum()*S,semi=r[pos,1].sum()*S,third=r[pos,2].sum()*S,turn=(x['turn'][pos]-y['turn'][pos]).sum()))
def challenges(rows,p,c):
 name=leader()
 for scenario in ['single','stuck','half3','noOil','total']:
  l=109 if scenario in ['single','stuck','half3']else 0
  def source(k):return p[c,'T']if k=='F'and scenario=='total'else loadp(check,c,k+'-'+scenario)
  b=source('F')
  for k in ('F',name):
   x=source(k)
   rows['challenges'].append(dict(key=k,cost=c,scenario=scenario,start=a.dates[l],end=a.dates[-1],relative=x['nav'][-1]/x['nav'][l]/(b['nav'][-1]/b['nav'][l])-1,**stats(x,l)))
 for k in ('F',name):
  t=np.load(check/(c+'-minute-'+k+'.npz'))
  for stage in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
   v=t[stage];rows['pressure'].append(dict(key=k,cost=c,stage=stage,peak=max(v),over=int(sum(v>=1)),date=a.dates[109+int(np.argmax(v))]))
def audit_main():
 assert len(a.dates)==1410 and a.dates[1234]=='2026-04-01' and a.dates[1339]=='2026-09-01'
 freeze_run(audit,'BZR06-08',dict(BZR06='账本、成交、归因',BZR07='反证、同暴露、敏感性',BZR08='窗口、PBO、DSR、滚动留后'),dict(inputs=[verify(trial),verify(opt),verify(check)],policy='frozen by BZR04, 63-day disjoint group contributions, zero-rate cash, chronological 504d+1d holdout stitched only as fold diagnostics, no promotion'),[__file__,Path(__file__).with_name('z8_bzr04_loop.py'),Path(__file__).with_name('z8_bzr05_check.py')])
 p=read_all();rows=defaultdict(list)
 for c,k in p:metrics(rows,p,k,c)
 audit_family(rows,p)
 for c in COST:oil(rows,p,c);challenges(rows,p,c)
 for n,t in rows.items():write(audit,n,t)
 seal(audit,observations={k:len(v)for k,v in rows.items()},promotion=False)
if __name__=='__main__':audit_main()

