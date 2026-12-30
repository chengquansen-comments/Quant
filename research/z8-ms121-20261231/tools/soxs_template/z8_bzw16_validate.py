"""BZW16. Validation of the fixed-premise inventory response. No further selection."""
from .z8_bzw14_16_budget import *
def check16(d):
 h=verify(d)
 assert read_json(q16(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':h}
 for f,z in read_json(d/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==z
 return h
def evaluate16():
 check16(run16)
 if (rob16/'results.json').exists():check16(rob16);return
 config(rob16,'16-audit',__file__,[run16,check,trial,books,review9],dict(analysis='Compare full sequence, pre/post HYPE, physical BZ overlap, calendar DD, same-window net, old-position pressure and concentration. Zero third PnL holds capital reservation, core path and transfer fees. Stress prefix excluded. Additional cumulative selection family includes archived BZR/BZW single-mechanism tests as historical diagnostics, not the entire project. Chronological holdouts do not pay for switching candidates.'))
 data={};tabs=defaultdict(list)
 for c in costs9:
  labels=load_rows(c)
  for k in ['F','JLR96','E','11',*rates]:
   folder0=books if k=='11'else run16 if k in rates else trial
   x=data[c,k]=loadp(folder0,c,k);b=data[c,'F']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=1.e-10)
   for phase,(l,h)in dict(a.spans,BZ=(1234,1409)).items():tabs['main'].append(dict(key=k,cost=c,phase=phase,**point(x,l,h,b)))
   if k in rates:
    np.testing.assert_array_equal(x['rows'][:109],b['rows'][:109])
    attribute(tabs,c,k,x,b);stability(tabs,c,k,x,b,labels)
    rows0=readtab(run16,c+'-'+k+'-risk')
    assert len(rows0)==1300
    for i,r in enumerate(rows0):
     assert r['date']==a.dates[109+i]and float(r['goal'])<=float(r['raw'])+1.e-9
     assert float(r['cut'])<=.05000001
     if float(r['old'])<=1.e-10:assert abs(float(r['raw'])-float(r['goal']))<1.e-10
    tabs['risk_summary'].append(dict(key=k,cost=c,breach=sum(float(r['stress'])>=1. for r in rows0),cut=sum(float(r['cut'])>1.e-9 for r in rows0),blocked=sum(float(r['blocked'])>1.e-9 for r in rows0),repair=sum(float(r['repair'])>0. for r in rows0)))
   if k not in ('F','14','15'):continue
   for key,start,end in [('silver-rally','2025-12-08','2026-01-15'),('silver-jump','2026-01-29','2026-02-05'),('silver-march','2026-03-04','2026-03-17'),('brent-run','2026-05-29','2026-08-11'),('brent-2022','2022-01-03','2022-04-01')]:
    l=a.dates.index(start);h=a.dates.index(end);z=x['rows'][l:h];y=b['rows'][l:h]
    tabs['cases'].append(dict(key=k,cost=c,case=key,firstSignal=start,through=end,third=sum(z[:,2])*S,thirdDelta=sum(z[:,2]-y[:,2])*S,coreDelta=(z[:,:2]-y[:,:2]).sum()*S,netDelta=(z[:,:3]-y[:,:3]).sum()*S,avg=z[:,6].mean(),maxGross=max(z[:,6])))
  for scene in ('single','half3','stuck'):
   b=loadp(check,c,'F-'+scene)
   for k in ('F','15'):
    x=b if k=='F'else loadp(run16,c,k+'-'+scene)
    np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-10)
    tabs['execution'].append(dict(key=k,cost=c,case=scene,**point(x,109,1409,b)))
  for k in ('F','15'):
   mm=np.load(check/(c+'-minute-F.npz')if k=='F'else run16/(c+'-15-minutes.npz'))
   for tag in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
    v=mm[tag];tabs['pressure'].append(dict(key=k,cost=c,stage=tag,peak=max(v),breach=sum(v>=1),date=a.dates[109+int(v.argmax())]))
 old=['F',*rates];broad=old.copy()
 for d,names in [(books,list(families)),(secondary,['11flat','11short','11long']),(embedded,['A5','H3','H5','H10','H5BZ']),(addon,['P3','P5','P10']),(trial,['E','P','T','M','C','G']),(opt,list('IRLQAHDVXBKZ')),(check,['low','high'])]:
  for k in names:
   tag='prior-'+k
   for c in costs9:
    with np.load(d/(c+'-'+k+'.npz'))as x:data[c,tag]={'nav':x['nav']}
   broad.append(tag)
 for label,names in [('current',old),('history',broad)]:
  chosen=[];seen=set()
  for k in names:
   fingerprint=b''.join(np.rint(navret(data[c,k])*1.e10).astype('i8').tobytes()for c in costs9)
   if fingerprint not in seen:chosen.append(k);seen.add(fingerprint)
  mat={c:np.stack([navret(data[c,k])for k in chosen],1)for c in costs9}
  for n in (6,8):
   z=rb.audit.pbo(mat,n,chosen)
   tabs['pbo'].append(dict(family=label,total=len(names),unique=len(chosen),blocks=n,pbo=z['pbo']))
   for s in z['splits']:tabs['folds'].append(dict(family=label,blocks=n,**s))
  for c in costs9:
   for i,k in enumerate(chosen):tabs['dsr'].append(dict(family=label,key=k,cost=c,**rb.dsr(mat[c],i,len(names))))
 for how in ('rolling','expanding'):
  for i in range(505,1409,126):
   stop=min(1409,i+126);l=0 if how=='expanding'else i-505
   k=max(old,key=lambda z:min(a.z.metric(data[c,z],l,i-1)['calmar']for c in costs9))
   for c in costs9:
    def mul(tag):return data[c,tag]['nav'][stop]/data[c,tag]['nav'][i]
    tabs['walk'].append(dict(method=how,fitStart=a.dates[l],fitEnd=a.dates[i-1],start=a.dates[i],end=a.dates[stop],cost=c,key=k,relative=mul(k)/mul('F')-1))
 done16(rob16,tabs)
if __name__=='__main__':evaluate16()

