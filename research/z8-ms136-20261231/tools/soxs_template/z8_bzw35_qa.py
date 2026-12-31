"""Independent inventory causality test, original-order slack ablation and event ledgers."""
from .z8_bzw35_audit import *
import types,json,re
qaDir=project/'08-diagnostics'
def ranking35(px,t,h=105):
 eligible=[];names=[]
 for dist in [h-21,h,h+21]:
  returns=px[t]/px[t-dist]-1
  eligible.append(returns>0);names.append(np.argmax(returns) if max(returns)>0 else -1)
 j=max(names,key=names.count)
 if names.count(j)==1:j=names[1]
 return int(j),np.stack(eligible).sum(axis=0)>=2
def rewind(c,k,sc,tab,prices):
 z=variants35[k];t=daily35(c,k,sc);obs=archive35(c,k,sc)
 samples=[Entitle(z),Entitle(z)]
 for q in samples:
  q.start(types.SimpleNamespace(dates=a.dates[109:]))
  q.past=ranking35(prices,252-1)[0]
 diff=0;diffAmount=0;ineligible=0
 for i,r in enumerate(t):
  pos=i+252;j,elig=ranking35(prices,pos)
  assert r['lead']==asset26(j)
  cap=float(r['cap']);due=float(r['refund'])
  # Counterfactual inventory alternates wrong-name positions, real holding and no inventory.
  stock=np.zeros(4);stock[(j+1)%4]=min(.40,max(.02,.8*cap))
  if i%3==1 and j>=0:stock[j]=.01
  request=[]
  for pol,old in zip(samples,[np.zeros(4),stock]):
   fake=types.SimpleNamespace(info={})
   target=pol.intent(i,np.zeros(4),old,fake,cap,due,j,elig,prices[pos]/prices[pos-1])
   latest=pol.log[-1]
   assert latest['asset']==r['asset']and latest['previous']==r['previous']
   assert abs(float(r['shadow'])-latest['shadow'])<1.e-8
   assert abs(float(r['support'])-latest['support'])<1.e-12
   if sum(target)>1.e-10 and latest['debt']>1.e-10:
    assert max(0.,sum(target)-latest['held'])<=max(0.,cap-sum(old))+1.e-9
   request.append(sum(target))
  if abs(request[0]-request[1])>1.e-9:diffAmount+=1
  if samples[0].owner!=samples[1].owner:diff+=1
  if float(r['debt'])>1.e-8:ineligible+=1
  assert obs['book'][i,4]+1.e-5>=float(r['prior'])*S
  assert float(r['after'])<=float(r['allowed'])+1.e-9
  if float(r['debt'])>1.e-10:
   assert float(r['after'])-float(r['held'])<=max(0.,cap-float(r['prior']))+1.e-9
 assert diff==0 and diffAmount>0
 tab['counterfactual'].append(dict(cost=c,key=k,scene=sc,n=len(t),identityChanged=diff,quantityChanged=diffAmount,daysWithOtherStock=ineligible))
def verify35():
 if sealed35(qaDir):return
 for d in (manifest,e31,e32,e33,e34,e35):assert sealed35(d)
 lock35(qaDir,'35-qa',variants35,[manifest,e31,e32,e33,e34,e35],__file__,dict(role='Control the actual path of the upstream authorization and fix the signal tape. Independently regenerate eligibility twice using either no holdings or artificial stock of another instrument. Never affect path ranking. Also check if applying the debt cap alone would bind after original 30V step size.'))
 t=defaultdict(list);prices,off=a.rt.panel()
 assert off==252
 for c in cost26:
  for sc in scenarios:
   parent=daily35(c,'30V',sc);active=0;influence=0;peak=0.
   for r in parent:
    prior,other,cap,target,step=[float(r[v])for v in ['prior','other','cap','after','originalStep']]
    if other<=1.e-10:continue
    held=prior-other;old=min(target,held+step)
    revised=min(old,held+max(0.,cap-prior))
    active+=1;influence+=int(old-revised>1.e-10);peak=max(peak,old-revised)
   assert peak<=1.e-10
   t['baseline'].append(dict(cost=c,scene=sc,otherDays=active,changed=influence,peak=peak))
   for k in ('31','32','34',*v35):rewind(c,k,sc,t,prices)
   for k in labels35:
    x=archive35(c,k,sc);np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=1.e-10)
    capital(x,sc)
    np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   for k in ('31','32','30V'):
    r=daily35(c,k,sc);y=archive35(c,k,sc)
    for i,d in enumerate(r):
     if d['date'] in ('2021-11-23','2021-12-07','2021-12-15','2021-12-16','2022-01-03','2022-07-19','2022-07-20','2024-10-03','2024-10-04'):
      t['events'].append(dict(cost=c,key=k,scene=sc,at=d['date'],winner=d['lead'],selection=d['asset'],held=d.get('actual',d.get('incumbent')),inventory=float(d['prior'])*S,cap=float(d['cap']),refund=float(d['refund']),intent=float(d['after']),target=y['third'][i],reserved=y['book'][i,4],actual=y['book'][i,5]))
 close35(qaDir,t)
if __name__=='__main__':verify35()

