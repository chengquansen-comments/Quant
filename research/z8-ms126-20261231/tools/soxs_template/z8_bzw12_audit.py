"""BZW12: path verification, attribution and falsification of the frozen family."""
from .z8_bzw11_control import *
from . import z8_bzr06_audit as prior6
def navret(x):return x['nav'][1:]/x['nav'][:-1]-1
def point(x,l,h,ref):
 v=navret(x)[l:h];u=navret(ref)[l:h];up=u>0
 return dict(start=a.dates[l],end=a.dates[h],n=h-l,**stats(x,l,h),relative=x['nav'][h]/x['nav'][l]/(ref['nav'][h]/ref['nav'][l])-1,capture=v[up].sum()/u[up].sum(),missed=np.maximum(0.,u[up]-v[up]).sum())
def attribute(tab,c,k,x,b):
 d=x['rows'][:,:3]-b['rows'][:,:3];r=navret(x);q=navret(b)
 slope=np.divide(np.log1p(r)-np.log1p(q),r-q,out=1./(1+q),where=abs(r-q)>1.e-10)
 vec=d*slope[:,None];delta=np.diff(np.log(x['nav']/b['nav']))
 np.testing.assert_allclose(vec.sum(1),delta,atol=1.e-10)
 rect=x['book'];raw=b['book']
 for bank,z in ((rect,x),(raw,b)):
  np.testing.assert_allclose(z['rows'][109:,2]*S,bank[:,3]+bank[:,16],atol=1.e-7)
  np.testing.assert_allclose(z['rows'][109:,1]*S,bank[:,2]-bank[:,16],atol=1.e-7)
 def shadow(j):
  # Replace third returns with cash but keep the same realized core trades, obligations and transfers.
  return np.prod(1.+j['rows'][109:,:2].sum(1))
 for group,l,h in [('full',0,1409),('pre',0,1091),('post',1091,1409),('listed',1234,1409)]:
  u=d[l:h].sum(0)*S;v=vec[l:h].sum(0);w=rect[max(0,l-109):h-109];t=raw[max(0,l-109):h-109]
  tab['legs'].append(dict(key=k,cost=c,scope=group,relative=np.expm1(v.sum()),crypto=u[0],semi=u[1],third=u[2],net=sum(u),cryptoLog=v[0],semiLog=v[1],thirdLog=v[2],transfer=sum(w[:,16]),fee3=sum(w[:,17]),cryptoFee=sum(w[:,14]),fundingBook=sum(w[:,15]),deltaTransfer=sum(w[:,16]-t[:,16]),deltaFee3=sum(w[:,17]-t[:,17]),deltaReserve=(w[:,4]-t[:,4]).mean()/S,deltaExposure=(w[:,5]-t[:,5]).mean()/S,cashCoreRelative=shadow(x)/shadow(b)-1 if group=='full'else '',thirdNetEffect=x['nav'][-1]/x['nav'][109]/shadow(x)-1 if group=='full'else ''))
def stability(tab,c,k,x,b,t):
 v=x['nav'];u=b['nav'];inc=np.diff(np.log(v/u));inc[abs(inc)<1.e-11]=0
 w0={}
 for size in [126,252]:
  for tail in [False,True]:
   r=rb.windows(a.dates,v,u,size,tail);w0[str(size)+('T'if tail else 'H')]=r['wins']/r['count']
   for row in r['rows']:tab['windows'].append(dict(key=k,cost=c,width=size,tail=tail,**row))
 groups={a.dates[i]:float(sum(inc[i:i+63]))for i in range(0,1409,63)}
 s=rb.concentration(groups);z=sorted([y for y in groups.values()if y>0],reverse=True)
 for date,val in groups.items():tab['blocks'].append(dict(key=k,cost=c,date=date,log=val))
 for sym in assets:w0['without'+sym]=np.expm1(sum(y for y,e in zip(inc,t)if e['asset']!=sym))
 for year in sorted(set(day[:4]for day in a.dates[1:])):
  mask=[i for i,day in enumerate(a.dates[1:])if day[:4]==year]
  tab['year'].append(dict(key=k,cost=c,year=year,**point(x,min(mask),max(mask)+1,b)))
 other=np.array([y['case']=='other'for y in t])
 tab['stability'].append(dict(key=k,cost=c,**w0,**s,**match(x,b),ex1=np.expm1(sum(inc)-sum(z[:1])),ex3=np.expm1(sum(inc)-sum(z[:3])),exFocus=np.expm1(sum(inc[other]))))
def checkpaths(tab,c,data0):
 for scenario in ('single','half3','stuck'):
  b=loadp(check,c,'F-'+scenario)
  for k in (['F','12','11'] if scenario=='single'else ['F','12']):
   x=b if k=='F'else loadp(secondary if k=='11'else scenes9,c,k+'-'+scenario)
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   tab['execution'].append(dict(key=k,cost=c,scene=scenario,**point(x,109,1409,b)))
 for k in ('F','12'):
  path=check/(c+'-minute-F.npz')if k=='F'else books/(c+'-12-minutes.npz')
  t=np.load(path)
  for col in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
   v=t[col];tab['pressure'].append(dict(key=k,cost=c,stage=col,peak=max(v),n=int(sum(v>=1)),decision=a.dates[109+int(np.argmax(v))]))
def uptake(tab,c,d,obs):
 x=d[c,'11'];b=d[c,'F'];log=readtab(books,c+'-11-permission');ref=readtab(books,c+'-F-permission')
 assert len(ref)==len(log)==1300
 for i,v in enumerate(log):
  if v['role'] not in ('first','reentry'):continue
  if float(v['fraction'])>=1:continue
  for h in [0,1,2,4,9,19]:
   if i+h>=1300:continue
   if obs[i]['spell']!=obs[i+h]['spell']:continue
   at=i+h
   tab['starter'].append(dict(cost=c,decision=v['date'],asset=v['asset'],role=v['role'],sameOrigin=int(ref[i]['role']==v['role']),horizon=h+1,approved=float(v['approved']),before=float(v['request']),factor=float(v['fraction']),baseExposure=b['book'][at,5]/S,actual=x['book'][at,5]/S,difference=(x['book'][at,5]-b['book'][at,5])/S,windowThirdDelta=(x['rows'][109+i:110+at,2]-b['rows'][109+i:110+at,2]).sum()*S))
 for role in ['all','first','reentry']:
  for h in (1,2,3,5,10,20):
   pool=[z for z in tab['starter']if z['cost']==c and z['sameOrigin'] and (role=='all'or role==z['role'])and z['horizon']==h]
   tab['starterMean'].append(dict(cost=c,role=role,h=h,n=len(pool),live=sum(r0['baseExposure']>1.e-8 for r0 in pool),baseMean=np.mean([q['baseExposure']for q in pool]),actualMean=np.mean([q['actual']for q in pool]),meanGap=np.mean([q['difference']for q in pool]),stillLower=sum(q['difference']<-1.e-5 for q in pool)))
 for key in ['F',*families]:
  log0=readtab(books,c+'-'+key+'-permission')
  for role in ('first','reentry','hold'):
   ix=[i for i,r in enumerate(log0)if r['role']==role]
   tab['triggers'].append(dict(key=key,cost=c,role=role,n=len(ix),capped=sum(float(log0[i]['fraction'])<1. for i in ix),want=sum(float(log0[i]['request'])for i in ix),grant=sum(float(log0[i]['approved'])for i in ix)))
 for sign in ('underwater','small','full'):
  ids=[i for i,v in enumerate(ref)if v['role']=='hold'and ('underwater'if float(v['profit'])<=(.002 if c=='main'else .006)else 'small'if float(v['profit'])-(.002 if c=='main'else .006)<float(v['vol'])else'full')==sign]
  for clean in (False,True):
   for h in [5,20]:
    sel=[i for i in ids if (not clean or all(r['case']=='other'for r in obs[i:i+h+1]))and np.isfinite(obs[i]['f'+str(h)])]
    tab['profit'].append(dict(cost=c,condition=sign,scope='clean'if clean else 'all',h=h,**empirical([obs[i]['f'+str(h)]for i in sel])))
def family9(tab,data):
 ks0=['F',*families]
 # Deduplicate by both daily paths; former probes stay in the broader diagnostic family.
 group=['F',*families,'11flat','11short','11long']
 for c in costs9:
  for tag,prefix,basket in [(trial,'bz-',['E','P','T','M','C','G']),(opt,'old-',list('IRLQ AHDVX BKZ'.replace(' ',''))),(embedded,'fast-',['A5','H3','H5','H10','H5BZ']),(addon,'prior-',['P3','P5','P10']),(check,'check-',['low','high'])]:
   for k in basket:
    name=prefix+k
    if c=='main':group.append(name)
    with np.load(tag/(c+'-'+k+'.npz'))as x:data[c,name]={'nav':x['nav']}
 for label,names in [('frozen',ks0),('combined',group)]:
  seen=set();chosen=[]
  for k in names:
   raw=b''.join(np.rint(navret(data[c,k])*1.e10).astype('i8').tobytes()for c in costs9)
   if raw not in seen:seen.add(raw);chosen.append(k)
  mat={c:np.stack([navret(data[c,k])for k in chosen],1) for c in costs9}
  for n in (6,8):
   stat=rb.audit.pbo(mat,n,chosen)
   tab['pbo'].append(dict(family=label,entries=len(names),unique=len(chosen),blocks=n,pbo=stat['pbo']))
   for split in stat['splits']:tab['folds'].append(dict(family=label,blocks=n,**split))
  for c in costs9:
   for i,k in enumerate(chosen):
    z=rb.dsr(mat[c],i,len(names))
    if z is not None:tab['dsr'].append(dict(family=label,cost=c,key=k,**z))
 for k in families:
  for c in costs9:
   for ref in costs9:
    rr=[v for v in tab['blocks']if v['cost']==ref and v['key']==k and v['log']>0]
    rr=sorted(rr,key=lambda r:r['log'],reverse=True)
    for n in (1,3):
     drop={r['date']for r in rr[:n]}
     value=sum(r['log']for r in tab['blocks']if r['cost']==c and r['key']==k and r['date']not in drop)
     tab['cross'].append(dict(key=k,cost=c,pick=ref,n=n,relative=np.expm1(value)))
 for how in ('expand','rolling'):
  for i in range(505,1409,126):
   stop=min(i+126,1409);start=0 if how=='expand'else i-505
   def score1(k):return min(a.z.metric(data[c,k],start,i-1)['calmar']for c in costs9)
   winner=max(ks0,key=score1)
   for c in costs9:
    def mult(k):return data[c,k]['nav'][stop]/data[c,k]['nav'][i]
    tab['walk'].append(dict(method=how,trainStart=a.dates[start],trainEnd=a.dates[i-1],testStart=a.dates[i],testEnd=a.dates[stop],key=winner,cost=c,relative=mult(winner)/mult('F')-1))
def perform():
 if ready9(review9):return
 for p in (books,scenes9,atime,secondary):assert ready9(p)
 lock9(review9,'12-audit',dict(notes='Confirmed one-step capital lag, same reserved cash by retaining observed core returns including reallocation fees, fixed-size and log attribution. Static common average per leg. Matched first size separately. Walk-forward fold returns only, no switching charges. Cases removed by signal-date log increments, not repriced. Local PBO, no forward promotion.'),[books,scenes9,atime,secondary,addon,embedded,trial,check,opt],__file__)
 data={};tabs=defaultdict(list)
 for c in costs9:
  obs=load_rows(c)
  for k in ['F','JLR96','E','P5',*families,'11flat','11short','11long']:
   d=trial if k in ('F','JLR96','E')else addon if k=='P5'else books if k in families else secondary
   x=data[c,k]=loadp(d,c,k);b=data[c,'F']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['cal'][a.eng.days],x['nav'],rtol=1.e-10)
   if k in families:np.testing.assert_array_equal(x['nav'][:109],b['nav'][:109])
   for group,(l,h)in dict(a.spans,listed=(1234,1409)).items():
    tabs['summary'].append(dict(key=k,cost=c,scope=group,**point(x,l,h,b)))
   if k in ('E','JLR96','F'):continue
   attribute(tabs,c,k,x,b);stability(tabs,c,k,x,b,obs)
  checkpaths(tabs,c,data);uptake(tabs,c,data,obs[109:])
 family9(tabs,data)
 seal9(review9,tabs,qualified=False)
if __name__=='__main__':perform()

