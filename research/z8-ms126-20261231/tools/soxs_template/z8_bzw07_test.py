"""BZW07 supplementary diagnostics. Extreme advances chosen after observing the SLV miss."""
from .z8_bzw08_risk import *
modes0=['H','h3','F','h10','A','A3','A10','B','hot90','hot80','hot95','union']
def compute_heat(p,t):
 q=np.log(p.cl[20:]/p.cl[:-20])
 for r in t:
  i=p.lo+r['i']-20;j=assets.index(r['asset']);past=q[i-252:i,j]
  assert len(past)==252
  percentile=np.mean(past<q[i,j]);r['heat']=percentile
  for k in [80,90,95]:r['hot'+str(k)]=int(percentile>=k/100)
  r['union']=max(r['A'],r['hot90'])
  r['h3']=int(p.cl[i+20,j]<p.cl[i+17,j]);r['h10']=int(p.cl[i+20,j]<p.cl[i+10,j]);r['H']=0
def goals(rows,k):
 prev=1.;last='';v=[]
 for r in rows:
  if r['asset']!=last:prev=1.;last=r['asset']
  level=.5 if r[k]else 1.
  prev+=np.clip(level-prev,-.25,.25);v.append(prev)
 return v
def new_run():
 s=inspect.getsource(solo.replay)
 old="  if h and j>=0 and p.cl[i,j]<p.cl[i-h,j]:signal=.5"
 assert s.count(old)==1
 e=dict(vars(solo));exec(compile(s.replace(old,"  if j>=0:signal=h[i-p.lo]"),'<BZW07>','exec'),e)
 return e['replay']
def prior():
 paths=defaultdict(list)
 for r in readtab(out,'unitDays'):
  key={'Hold':'H','h5':'F'}.get(r['key'],r['key'])
  paths[r['cost'],key,int(r['lag'])].append((float(r['end']),float(r['opening']),float(r['turn'])))
 return {k:tuple(np.array(v).T)for k,v in paths.items()}
def metrics(v,g,u,bref,l,h,days):
 nav=v[l:h+1]/v[l];r=np.diff(v)[l:h]/v[l:h];gross=np.mean(g[l:h]);yr=(days[h]-days[l])/365.25
 dd=1-nav/np.maximum.accumulate(nav);ann=nav[-1]**(1/yr)-1
 basev,baseg,_=bref;relative=nav[-1]/(basev[h]/basev[l])-1
 scale=gross/np.mean(baseg[l:h]);br=np.diff(basev)[l:h]/basev[l:h];eq=np.cumprod(np.r_[1.,1.+br*scale])
 matched=eq[-1]**(1/yr)-1;md=max(1-eq/np.maximum.accumulate(eq))
 above=br>0
 return dict(cagr=ann,dd=max(dd),calmar=ann/max(dd),turn=u[l:h].sum()/yr,terminal=nav[-1],relative=relative,gross=gross,matchedCAGR=matched,matchedDD=md,matchedDelta=nav[-1]/eq[-1]-1,matchedCalmar=matched/md,sharpe=r.mean()/r.std(ddof=1)*np.sqrt(252),sortino=r.mean()/np.sqrt(np.mean(np.minimum(0,r)**2))*np.sqrt(252),es5=np.mean(np.sort(r)[:int(np.ceil(len(r)*.05))]),capture=r[above].sum()/br[above].sum(),lostUp=np.maximum(0,br-r)[above].sum(),deep10=int(sum(dd>=.1)),episodes10=sum(max(w)>=.1 for w in np.split(dd,np.flatnonzero(dd==0))if len(w)),longest=max(map(len,np.split(dd,np.flatnonzero(dd==0))))-1)
def challenge():
 if (validation/'results.json').exists():verify(validation);return
 spec(validation,'BZW07-test',dict(frozen='00-freeze A primary forecast falsification. Unit account, not MS109b. Stage by 25 points toward 50% or back to 100%, reset step state on switching. Legacy Hold/h3/5/10 replayed as archived. Every extra step at daily clock, delay moves all intents one later.',after='Post-hoc SLV alternative, not pre-registered in first family. Recent log20 percentile vs prior 252 daily observations own history. >=90% weakens budget, 80/95 neighbors and union with A. Support above 80/90/95 =353/205/139 days and 41/32/18 months. Sparse no promotion.',extraVariants={k:'Z8.BZW07-'+k+'@0.1.0'for k in modes0},test='Drop adverse asset-spell by return day attribution. Non-overlap spacing for false alarms, point counts separated. Nominal match via static post-cost returns, yearly, 63d contribution, delay, 6/8 PBO, DSR. Date of first action for 5d return outcome is next open, not the signal bar.'),[prep,decomp,out,risk],__file__)
 p=market();t=load_rows('main');compute_heat(p,t)
 tabs=defaultdict(list);book={};cache=prior();fn=new_run()
 assets0=np.array([r['asset']for r in t]);ds=p.days[p.lo:];days=np.array([(datetime.date.fromisoformat(d)-datetime.date.fromisoformat(ds[0])).days for d in ds])
 for r in t:
  tabs['heat'].append({k:r[k]for k in ('i','date','asset','case','phase','role','heat','hot80','hot90','hot95','A','union','r105','r20','r5','f5')})
 for k in ['F','A','A3','A10','B','hot80','hot90','hot95','union']:
  for part in ['all','other','silver','oil']:
   for fire in [0,1]:
    idx=[r for r in t if (part=='all'or r['case']==part)and r[k]==fire and np.isfinite(r['f5'])]
    fresh=[r for r in idx if not r['i'] or t[r['i']-1]['spell']!=r['spell'] or t[r['i']-1][k]!=fire]
    one=[]
    for r in fresh:
     if not one or r['i']-one[-1]['i']>=5:one.append(r)
    for tag,s0 in [('all',idx),('transition',one)]:
     tabs['alert'].append(dict(key=k,group=part,fire=fire,kind=tag,spells=len(set(r['spell']for r in s0)),**empirical([r['f5']for r in s0])))
 for c,fee in zip(COST,[.001,.003]):
  for lag in [0,1]:
   for k in modes0:
    if (c,k,lag)in cache:
     v,g,u=cache[c,k,lag];v=np.r_[1.,v]
    elif k in ('h3','h10'):continue
    else:
     v,g,u,trace=fn(p,goals(t,k),fee,lag)
    assert len(v)==1410 and len(g)==1409
    book[c,k,lag]=v,g,u
    ref=book[c,'H',lag]
    scopes={'full':(0,1409)}
    if not lag:
     scopes.update(proxy=(0,109),original=(109,1409),pre=(0,1091),post=(1091,1409),listed=(1234,1409))
     for y in sorted(set(d[:4]for d in ds)):
      j=[i for i,d in enumerate(ds[1:])if d[:4]==y]
      scopes[y]=(min(j),max(j)+1)
    for scope,(l,h)in scopes.items():
     tabs['account'].append(dict(cost=c,key=k,lag=lag,scope=scope,start=ds[l],end=ds[h],**metrics(v,g,u,ref,l,h,days)))
    if lag or k=='H':continue
    refv=ref[0];dx=np.diff(np.log(v/refv));dx[abs(dx)<1.e-12]=0.
    groups={ds[l]:float(dx[l:l+63].sum())for l in range(0,1409,63)}
    e=rb.concentration(groups);best=sorted((x for x in groups.values()if x>0),reverse=True)
    for width in (126,252):
     for tail in [False,True]:
      w=rb.windows(ds,v,refv,width,tail)
      e[str(width)+('T'if tail else 'H')]=w['wins']/w['count']
      for z in w['rows']:tabs['windows'].append(dict(cost=c,key=k,width=width,tail=tail,**z))
    keep=np.array([r['case']=='other' for r in t])
    for a0 in assets:
     e['no'+a0]=np.expm1(sum(dx[assets0!=a0]))
    tabs['robust'].append(dict(cost=c,key=k,**e,ex1=np.expm1(sum(dx)-sum(best[:1])),ex3=np.expm1(sum(dx)-sum(best[:3])),exCases=np.expm1(sum(dx[keep]))))
  for k in ['H','F','A','B','hot90','union']:
   v,g,u=book[c,k,0]
   for date in ['2026-01-23','2026-01-28','2026-01-29','2026-01-30','2026-05-04','2026-05-29','2026-06-01','2026-06-08','2026-06-12','2026-07-01']:
    i=ds.index(date);r=t[i];tabs['cases'].append(dict(cost=c,key=k,date=date,signal=r[k],nextOpen=ds[i+1],budget=g[i],heldAtPrevOpen=g[i-1],next5=v[i+5]/v[i]-1,heat=r['heat']))
 for label,ks in [('initial',modes0[:8]),('extended',modes0)]:
  mat={c:np.stack([np.diff(book[c,k,0][0])/book[c,k,0][0][:-1]for k in ks],1)for c in COST}
  for n in [6,8]:
   st=rb.audit.pbo(mat,n,ks)
   tabs['pbo'].append(dict(family=label,models=len(ks),blocks=n,pbo=st['pbo'],winners=json.dumps(Counter(r['winner']for r in st['splits']))))
  for c in COST:
   for i,k in enumerate(ks):tabs['dsr'].append(dict(family=label,key=k,cost=c,**rb.dsr(mat[c],i,len(ks))))
  for start in range(505,1409,126):
   def score(k):
    def c0(c):
     v=book[c,k,0][0][:start];return (v[-1]**(365.25/days[start-1])-1)/max(1-v/np.maximum.accumulate(v))
    return min(c0(c) for c in COST)
   pick=max(ks,key=score);stop=min(1409,start+126)
   for c in COST:
    def mult(k):return book[c,k,0][0][stop]/book[c,k,0][0][start]
    tabs['walk'].append(dict(family=label,cost=c,key=pick,fitEnd=ds[start-1],start=ds[start],end=ds[stop],relative=mult(pick)/mult('H')-1))
 store(validation/'account.npz',**{'_'.join((c,k,str(lag))):np.c_[v,np.r_[0.,g],np.r_[0.,u]]for (c,k,lag),(v,g,u)in book.items()})
 save(validation,tabs)
if __name__=='__main__':challenge()

