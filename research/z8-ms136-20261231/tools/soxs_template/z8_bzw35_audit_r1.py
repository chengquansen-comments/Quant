"""BZW35 robust audit. Derive like-for-like metrics and independent execution differences."""
from .z8_bzw35_robust import *
from . import z8_bzw30_audit as earlier
from collections import Counter,defaultdict
def tagrows(t,field,value):
 return [dict(**row,**{field:value})for row in t]
evidence=project/'07-audit-r1'
labels35=['E','F','30V',*variants35]
def comparisons(tab,c,k,data):
 logs={s:daily35(c,k,s)for s in scenarios}
 n=logs['normal']
 for s in scenarios:
  cand=logs[s];v=data[k,s];b=data['F',s]
  assert len(n)==len(cand)==1300
  pos0=[];pos1=[];wanted=[];wanted0=[];over=[]
  for i,(a0,a1) in enumerate(zip(n,cand)):
   assert a0['date']==a1['date']==a.dates[109+i]
   p0=a0.get('actual',a0.get('incumbent'));p1=a1.get('actual',a1.get('incumbent'))
   if float(a0['prior'])<=1.e-8:p0='CASH'
   if float(a1['prior'])<=1.e-8:p1='CASH'
   pos0.append(p0);pos1.append(p1)
   wanted.append(a1['asset']if float(a1['after'])>1.e-8 else 'CASH')
   wanted0.append(a0['asset']if float(a0['after'])>1.e-8 else 'CASH')
   if k!='30V':
    assert float(a1['after'])<=float(a1['allowed'])+1.e-8
    if float(a1['debt'])>1.e-10:
     assert max(0.,float(a1['after'])-float(a1['held']))<=max(0.,float(a1['cap'])-float(a1['prior']))+1.e-8
   over.append((float(a1['prior'])>1.e-8 and float(a1['after'])>1.e-8 and p1!=a1['asset']))
   if '2021-11-19'<=a1['date']<='2022-01-04' or '2022-07-18'<=a1['date']<='2022-07-22'or '2024-10-02'<=a1['date']<='2024-10-08':
    tab['trace'].append(dict(cost=c,key=k,scene=s,date=a1['date'],ballot=a1['lead'],nominee=a1['asset'],position=p1,quantityUSD=float(a1['prior'])*S,cap=float(a1['cap']),refund=float(a1['refund']),virtual=a1.get('shadow',''),request=a1['after'],approved=v['third'][i],atClose=v['book'][i,5],reserved=v['book'][i,4],owed=v['decision'][i,22]*S))
  x=np.array(wanted0);y=np.array(wanted);active=(x!='CASH')&(y!='CASH');different=x!=y
  p=np.array(pos0);q=np.array(pos1);both=(p!='CASH')&(q!='CASH')
  def first(m):return n[np.flatnonzero(m)[0]]['date']if m.any()else ''
  changed=np.array([v0['asset']!=r['asset']for v0,r in zip(n,cand)])
  mismatch=np.flatnonzero(active&different)
  tab['divergence'].append(dict(cost=c,key=k,scene=s,n=len(n),rawID=int(sum(changed)),firstID=first(changed),both=int(sum(active)),changed=int(sum(active&different)),first=first(active&different),oneSide=int(sum(different&~active)),allRequest=int(sum(different)),bothHaveStock=int(sum(both)),stockDifferent=int(sum(both&(p!=q))),overhang=sum(over),domains=int(len(mismatch)>0)+sum(np.diff(mismatch)>1),absoluteRequestError=np.mean(abs(np.array([float(r['after'])for r in cand])-np.array([float(r['after'])for r in n])))))
  delta=np.diff(np.log(v['nav']/b['nav']));versus=np.diff(np.log(v['nav']/data['30V',s]['nav']))
  dt=a.dates[109:-1]
  for m in sorted({d[:7]for d in dt}):
   indices=[j for j,day in enumerate(dt)if day[:7]==m];ids=np.array(indices)+109
   row=cand[indices[0]]
   tab['months'].append(dict(cost=c,key=k,scene=s,month=m,first=row['date'],opening=pos1[indices[0]],nominee=row['asset'],vsF=np.expm1(sum(delta[ids])),vs30V=np.expm1(sum(versus[ids])),thirdVs30V=S*sum(v['rows'][ids,2]-data['30V',s]['rows'][ids,2]),mismatches=sum((active&different)[indices])))
def portfolio(tab,c,dat):
 obs=load_rows(c)
 for k in labels35:
  for s in scenarios:
   x=dat[k,s];f=dat['F',s];capital(x,s)
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=1.e-10)
   if k in variants35:np.testing.assert_array_equal(x['rows'][:109],f['rows'][:109])
   bins=dict(a.spans,train=(0,split21),late=(split21,1409),BZ=(1234,1409),Q1_22=(a.dates.index('2021-12-31'),a.dates.index('2022-03-31')))
   for phase,(l,h)in bins.items():
    def mult(y):return y['nav'][h]/y['nav'][l]
    tab['metrics'].append(dict(cost=c,key=k,scene=s,phase=phase,**point(x,l,h,f),vsE=mult(x)/mult(dat['E',s])-1,vs30V=mult(x)/mult(dat['30V',s])-1))
   if k!='F':
    attr=defaultdict(list);attribute(attr,c,k,x,f);tab['legs']+=tagrows(attr['legs'],'scene',s)
   if k in variants35 or k=='30V':
    t=defaultdict(list);stability(t,c,k,x,f,obs)
    for name in ('stability','year','windows','blocks'):tab[name]+=tagrows(t[name],'scene',s)
    difference=np.diff(np.log(x['nav']/dat['30V',s]['nav']))
    dates=a.dates[:-1]
    for group,mask in [('Q1_22',[q[:7]in ('2022-01','2022-02','2022-03')for q in dates]),('sep24',[q[:7]=='2024-09'for q in dates]),('oil',[q['case']=='oil'for q in obs]),('silver',[q['case']=='silver'for q in obs]),('focusFree',[q['case']=='other'for q in obs])]:
     vals=(x['rows'][mask,:3]-dat['30V',s]['rows'][mask,:3]).sum(0)*S
     tab['withdrawals'].append(dict(cost=c,key=k,scene=s,group=group,relative=np.expm1(sum(difference[mask])),excluding=np.expm1(sum(difference[~np.array(mask)])),crypto=vals[0],semi=vals[1],third=vals[2]))
  if k not in ('E','F'):comparisons(tab,c,k,dat)
  if k in variants35:
   comparable=dat[k,'normal'];other=dat['30V','normal']
   for label,l,h in [('all',0,1409),('late',split21,1409)]:
    grid={}
    for sc in scenarios:
     v=dat[k,sc]['nav'];b=dat['F',sc]['nav'];grid[sc]=v[h]/v[l]/(b[h]/b[l])-1
    tab['pathRisk'].append(dict(cost=c,key=k,phase=label,**grid,worst=min(grid.values()),spread=max(grid.values())-min(grid.values())))
def walk35(tab,d):
 for how in ['expand','rolling']:
  for i in range(505,1409,126):
   l=i-505 if how=='rolling'else 0;h=min(i+126,1409)
   def score(k):
    worst=[];penalty=[]
    for c in cost26:
     a1=[]
     for sc in scenarios:
      x=d[c,k,sc]['nav'];b=d[c,'F',sc]['nav'];log=np.diff(np.log(x[l:i]/b[l:i]))
      a1.append(sum(log))
      if sc=='normal':
       best=max([0.]+[sum(log[j:j+63])for j in range(0,len(log),63)])
       worst.append(sum(log)-best)
     worst+=a1;penalty.append(a1[0]-min(a1))
    return min(worst)-max(penalty)
   def calmar0(k):return min(a.z.metric(d[c,k,'normal'],l,i-1)['calmar']for c in cost26)
   top=max(v35,key=score)
   winners={'raw':max(['F','30V',*v31,*v32,*v33,*v34],key=calmar0),'robust':top if score(top)>0 else'F','forced':top}
   for kind,pick in winners.items():
    for c in cost26:
     for sc in scenarios:
      def mult(k):
       v=d[c,k,sc]['nav'];return v[h]/v[i]
      tab['walk'].append(dict(method=how,cost=c,key=pick,kind=kind,scene=sc,fit=a.dates[i-1],start=a.dates[i],end=a.dates[h],relative=mult(pick)/mult('F')-1))
def families35(tab,d,keys):
 # Previous full local family, including the archived controls.
 full={};normal={(c,k):d[c,k,'normal']for c in cost26 for k in ['F',*variants35]}
 for c in cost26:
  for k in list(cfg26)+['22H']:
   with np.load(paths26[k]/(c+'-'+k+'.npz'))as z:normal[c,k]={'nav':z['nav']}
  for k in keys:
   for suffix in ('84','126'):
    with np.load(hold35/(c+'-'+k+suffix+'.npz'))as z:normal[c,k+'n'+suffix]={'nav':z['nav']}
 # Reuse the BZW30 accumulator with the added complete paths.
 src=inspect.getsource(earlier.statistical)
 src=src.replace("old+list(cfg26))","old+list(cfg26)+extraNames)")
 assert 'extraNames' in src
 env=dict(vars(earlier),extraNames=[*variants35,*[k+'n'+s for k in keys for s in ('84','126')]])
 exec(compile(src,'<BZW35 historical family>','exec'),env)
 temp=defaultdict(list);env['statistical'](normal,temp)
 for stem0 in ['pbo','splits','dsr']:
  tab[stem0]+=[r for r in temp[stem0]if r['scope']=='cumulative']
 for scene in scenarios:
  for label,names in [('round',['F','30V',*variants35]),('newRisk',['F','30V',*v35])]:
   unique=[];seen=set()
   for k in names:
    sig=b''.join(np.rint(navret(d[c,k,scene])*1.e10).astype('i8').tobytes()for c in cost26)
    if sig not in seen:unique.append(k);seen.add(sig)
   mat={c:np.stack([navret(d[c,k,scene])for k in unique],1)for c in cost26}
   for n in (6,8):
    s=rb.audit.pbo(mat,n,unique);tag=label+'-'+scene
    tab['pbo'].append(dict(scope=tag,blocks=n,total=len(names),unique=len(unique),pbo=s['pbo']))
    for q in s['splits']:tab['splits'].append(dict(scope=tag,n=n,**q))
   for c in cost26:
    for i,k in enumerate(unique):
     y=rb.dsr(mat[c],i,len(names))
     if y:tab['dsr'].append(dict(scope=tag,cost=c,key=k,**y))
def evaluate35():
 if sealed35(evidence):return
 for q in (manifest,e31,e32,e33,e34,e35,hold35):assert sealed35(q)
 focus=read_json(hold35/'results.json')['results']['tests']
 lock35(evidence,'35-audit',variants35,[manifest,e31,e32,e33,e34,e35,hold35,check,baseE,d30],__file__,dict(primary=focus,notes='Compare pre-fill intents only on dates both request positive, plus coverage, other-only, independent actually held stock divergence, third exposures, ex-Q1 and blind removal. Current selection group and prior research group. No future dated calendar omission when refitting. Include all failed candidates.'))
 data={};tab=defaultdict(list)
 for c in cost26:
  panel={}
  for k in labels35:
   for sc in scenarios:
    panel[k,sc]=data[c,k,sc]=archive35(c,k,sc)
  portfolio(tab,c,panel)
  for k in focus:
   for sc in ['84','126','stuck','noOil']:
    x=loadp(hold35,c,k+(''if sc in ('84','126')else '-')+sc)
    f=loadp(check,c,'F-'+('noOil' if sc=='noOil'else 'stuck'))if sc in ('stuck','noOil')else panel['F','normal']
    l=109 if sc in ('stuck','noOil')else 0
    if sc=='noOil':assert all(v['asset']!='BNO' for v in readtab(hold35,c+'-'+k+'-noOil-gate'))
    tab['sensitivity'].append(dict(cost=c,key=k,case=sc,**point(x,l,1409,f)))
   with np.load(hold35/(c+'-'+k+'-minutes.npz'))as mm:
    for key in ['peak_equity','peak_pending','peak_buy_first','peak_tie_first']:
     z=mm[key];tab['pressure'].append(dict(cost=c,key=k,stage=key,peak=max(z),hits=sum(z>=1),day=a.dates[109+int(np.argmax(z))]))
  for lhs,rhs in [('31','30V'),('32','31'),('34','31'),('35C','32'),('35R','35C'),('35S','32')]:
   for sc in scenarios:
    x=panel[lhs,sc];b=panel[rhs,sc];u=(x['rows']-b['rows'])[:,:3].sum(0)*S
    tab['incremental'].append(dict(cost=c,key=lhs,base=rhs,scene=sc,relative=x['nav'][-1]/b['nav'][-1]-1,crypto=u[0],semi=u[1],third=u[2],ddDelta=stats(x)['dd']-stats(b)['dd'],cagrDelta=stats(x)['cagr']-stats(b)['cagr']))
 for k in ['30V',*variants35]:
  for c in cost26:
   for pick in cost26:
    for sc in scenarios:
     blocks=[r for r in tab['blocks']if r['key']==k and r['scene']==sc]
     winners=sorted([r for r in blocks if r['cost']==pick and r['log']>0],key=lambda z:-z['log'])
     for n in (1,3):
      skip={r['date']for r in winners[:n]}
      tab['cross'].append(dict(key=k,cost=c,scene=sc,pick=pick,n=n,relative=np.expm1(sum(r['log']for r in blocks if r['cost']==c and r['date']not in skip))))
 walk35(tab,data);families35(tab,data,focus)
 close35(evidence,tab,primary=focus,promote=False)
if __name__=='__main__':evaluate35()

