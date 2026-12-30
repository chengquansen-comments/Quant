"""BZW25: pre-locked out-of-time tests, attribution, and cumulative model family."""
from .z8_bzw25_pair import *
from collections import defaultdict,Counter
from . import z8_bzw20_audit as old20
def addfam(d,tab,new):
 orig=['F',*rmap,*confirm18,*arms19,*simple,'20A','20G3','20G7',*rates]
 for c in costs9:
  for k in orig:
   if (c,k) not in d:
    q=old20.paths20[k]if k in old20.paths20 else run16
    with np.load(q/(c+'-'+k+'.npz'))as t:d[c,k]={'nav':t['nav']}
 for q,ks in [(books,list(families)),(secondary,['11flat','11short','11long']),(embedded,['A5','H3','H5','H10','H5BZ']),(addon,['P3','P5','P10']),(trial,['E','P','T','M','C','G']),(opt,list('IRLQAHDVXBKZ')),(check,['low','high'])]:
  for k in ks:
   tag='prev'+k;orig.append(tag)
   for c in costs9:
    with np.load(q/(c+'-'+k+'.npz'))as x:d[c,tag]={'nav':x['nav']}
 extra=['25low','25high','24T-84','24T-126','22H-84','22H-126']
 for k in extra:
  for c in costs9:
   with np.load((d25 if k.startswith('25') else pair25)/(c+'-'+k+'.npz'))as x:d[c,k]={'nav':x['nav']}
 for label,names in [('new',['F','20A','20G',*new]),('combined',orig+new+extra)]:
  chosen=[];seen=set()
  for k in names:
   sig=b''.join(np.rint(navret(d[c,k])*1.e10).astype('i8').tobytes()for c in costs9)
   if sig not in seen:chosen.append(k);seen.add(sig)
  mat={c:np.stack([navret(d[c,k])for k in chosen],1)for c in costs9}
  for n in (6,8):
   v=rb.audit.pbo(mat,n,chosen)
   tab['pbo'].append(dict(scope=label,blocks=n,count=len(names),unique=len(chosen),pbo=v['pbo'],selected=json.dumps(Counter(u['winner']for u in v['splits']))))
   for w in v['splits']:tab['folds'].append(dict(scope=label,blocks=n,**w))
  for c in costs9:
   for i,k in enumerate(chosen):
    s=rb.dsr(mat[c],i,len(names))
    if s:tab['dsr'].append(dict(scope=label,cost=c,key=k,**s))
def rolling25(tab,d):
 for kind in ('rolling','expand'):
  for i in range(505,1409,126):
   l=i-505 if kind=='rolling'else 0;end=min(i+126,1409)
   keys=['F','20A','20G',*models21,*models22,*models23]
   def score(k):return min(a.z.metric(d[c,k],l,i-1)['calmar']for c in costs9)
   primary=max(keys,key=score)
   for c in costs9:
    for pick in [primary,'22H','23M','24T','24F']:
     def mult(k):return d[c,k]['nav'][end]/d[c,k]['nav'][i]
     tab['walk'].append(dict(method=kind,screened=int(pick==primary and not any(z['method']==kind and z['start']==a.dates[i]and z['cost']==c and z['screened']for z in tab['walk'])),fitStart=a.dates[l],fitEnd=a.dates[i-1],start=a.dates[i],end=a.dates[end],key=pick,cost=c,relative=mult(pick)/mult('F')-1))
def uncertainty(t,c,k,x,b):
 diff=np.diff(np.log(x['nav']/b['nav']))
 for label,l,h in [('late',split21,1409),('all',0,1409)]:
  z=diff[l:h];rng=np.random.default_rng(2125);length=63
  seed=rng.integers(0,len(z),(3000,(len(z)+length-1)//length))
  ids=((seed[:,:,None]+np.arange(length))%len(z)).reshape(len(seed),-1)[:,:len(z)]
  values=np.expm1(z[ids].sum(1));lo,hi=np.quantile(values,[.025,.975])
  t['uncertainty'].append(dict(cost=c,key=k,period=label,n=h-l,relative=np.expm1(z.sum()),lo=lo,hi=hi,above=np.mean(values>0)))
def execution25(tab,d,c):
 for k in ('23M','24T','22H','24F'):
  q=d25 if k=='23M'else pair25
  for case in (['single']if k=='24F'else['single','half3','stuck']):
   x=loadp(q,c,k+'-'+case);b=loadp(check,c,'F-'+case)
   capital(x,case);np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   tab['execution'].append(dict(cost=c,key=k,case=case,referenceCAGR=stats(b,109)['cagr'],**point(x,109,1409,b)))
  for sym in assets if k=='23M'else ['BNO']:
   base=loadp(check,c,'F-noOil')if sym=='BNO'else loadp(q,c,'base-no'+sym)
   x=loadp(q,c,k+'-no'+sym)
   assert all(r['asset']!=sym for r in readtab(q,c+'-'+k+'-no'+sym+'-gate'))
   capital(x,'normal')
   tab['basket'].append(dict(cost=c,key=k,omit=sym,referenceCAGR=stats(base,109)['cagr'],**point(x,109,1409,base)))
  if k!='24F':
   for h0 in (84,126):
    key=('25low'if h0==84 else '25high')if k=='23M'else k+'-'+str(h0)
    x=loadp(q,c,key)
    tab['neighbors'].append(dict(cost=c,key=k,horizon=h0,**point(x,0,1409,d[c,'F'])))
 for k in ['F','23M']:
  path=check/(c+'-minute-F.npz')if k=='F'else d25/(c+'-23M-minutes.npz')
  with np.load(path)as x:
   for name in ['peak_equity','peak_pending','peak_buy_first','peak_tie_first']:
    v=x[name];tab['pressure'].append(dict(cost=c,key=k,stage=name,max=max(v),count=int(sum(v>=1.)),date=a.dates[109+int(v.argmax())]))
def score25():
 if ready21(final25):return
 for d in [pr,d21,d22,d23,d24,d25,pair25]:check21(d)
 assert meta21(d24)['winner']=='23M'and meta21(d24)['selection']=='24U'
 plans=models21|models22|models23|simple24()[1]
 freeze21(final25,'25-audit',plans,[pr,d21,d22,d23,d24,d25,pair25,p6,rob16,review9],__file__,dict(primary='24U reverted to F. 23M challenger and supplementary 24T,22H,24F cannot replace lock after unblinding. Original 1300 for scene tests. Warm-up locked. Selection only on 2021–24. Same-gross static shadow using cost-inclusive sleeve returns. 63-day circular intervals 3000 samples. Ex-focus attribution removes return differences on original decision dates; no-oil basket is an actual replay.',walk='Only F, original 20A/G and initial nine preset arms in historical reselection. Additional fixed routes diagnostic. Switch costs excluded in fold aggregation. No prospective/OOS claims.'))
 tab=defaultdict(list);data={};basepaths=paths24()
 for c in costs9:
  t=load_rows(c);days=np.array([r['date']for r in t]);focus=np.array([r['case']for r in t])
  for k,place in basepaths.items():
   x=data[c,k]=loadp(place,c,k);b=data[c,'F']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['cal'][a.eng.days],x['nav'],rtol=1.e-9)
   for ph,(l,h)in dict(a.spans,design=(0,split21),late=(split21,1409),BZ=(1234,1409)).items():
    tab['summary'].append(dict(cost=c,key=k,scope=ph,**point(x,l,h,b)))
   if k in ('F','E','JLR96','11'):continue
   attribute(tab,c,k,x,b);stability(tab,c,k,x,b,t)
   uncertainty(tab,c,k,x,b)
   delta=np.diff(np.log(x['nav']/b['nav']));cash=(x['rows']-b['rows'])[:,:3]*S
   for s in ['silver','oil','other','2025','2026','design','late']:
    keep=focus==s if s in ['silver','oil','other']else np.char.startswith(days,s)if s.isdigit()else days<'2024-12-31'if s=='design'else days>='2024-12-31'
    w=cash[keep].sum(0)
    tab['cases'].append(dict(cost=c,key=k,scope=s,crypto=w[0],semi=w[1],third=w[2],relative=np.expm1(sum(delta[keep]))))
   if k not in plans:continue
   capital(x,'normal')
   np.testing.assert_array_equal(x['rows'][:109],b['rows'][:109])
   if k in meta21(d24)['aliases']:
    np.testing.assert_array_equal(x['nav'],b['nav']);continue
   old=readtab(place,c+'-'+k+'-gate')
   for label,l,h in [('design',0,split21-109),('late',split21-109,1300),('all',0,1300)]:
    part0=old[l:h]
    count=lambda pred:sum(pred(v)for v in part0)
    tab['actions'].append(dict(cost=c,key=k,scope=label,days=len(part0),evts=count(lambda r:float(r['blocked'])>1.e-9),entries=count(lambda r:int(r['flat'])and float(r['after'])>0),newRisk=count(lambda r:int(r['flat'])and float(r['blocked'])>1.e-8),otherAsset=count(lambda r:r['base']!=r['asset']and float(r['after'])>1.e-9),switch=count(lambda r:r['asset']!=r['old']and float(r['after'])>0 and not int(r['flat']))))
   for i,r in enumerate(old):
    if (r['asset']!=r['base'] and float(r['after'])>1.e-8)or float(r['blocked'])>1.e-8:
     tab['differences'].append(dict(cost=c,key=k,**r,thirdDelta=cash[i+109,2],coreDelta=sum(cash[i+109,:2]),netLog=delta[i+109]))
  execution25(tab,data,c)
  for k,ref in [('22H','21A'),('22F','21A'),('22T','22F'),('23M','22F'),('23W','23M'),('23D','23M'),('24B','23M'),('24T','24B'),('24U','24T'),('24F','22H')]:
   x=data[c,k];y=data[c,ref];dd=(x['rows']-y['rows'])[:,:3]*S
   for tag,l,h in [('all',0,1409),('late',split21,1409)]:
    values=dd[l:h].sum(0);tab['ablation'].append(dict(cost=c,key=k,ref=ref,scope=tag,relative=(x['nav'][h]/x['nav'][l])/(y['nav'][h]/y['nav'][l])-1,crypto=values[0],semi=values[1],third=values[2]))
 for k in plans:
  for c in costs9:
   for chosen in costs9:
    rr=[r for r in tab['blocks']if r['key']==k and r['cost']==chosen and r['log']>1.e-12]
    for count in (1,3):
     mask={v['date'] for v in sorted(rr,key=lambda r:-r['log'])[:count]}
     inc=sum(r['log']for r in tab['blocks'] if r['cost']==c and r['key']==k and r['date'] not in mask)
     tab['cross'].append(dict(cost=c,key=k,chosen=chosen,n=count,relative=np.expm1(inc)))
 addfam(data,tab,list(plans));rolling25(tab,data)
 done21(final25,tab,primary=meta21(d24)['selection'],stress=meta21(d24)['winner'],independent=False,upgrade=False)
if __name__=='__main__':score25()

