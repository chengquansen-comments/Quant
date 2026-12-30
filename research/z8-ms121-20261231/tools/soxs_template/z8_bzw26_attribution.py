"""BZW26. Exact decomposition of each actual rotation against an equal-notional old-asset shadow."""
from .z8_bzw26_switch import *
clock26=home26/'01a-decomposition'
def attribution26():
 if good26(clock26):return
 freeze26(clock26,'26-event',{},[protocol26,d26,trial,ledger13,feed,rank],__file__,dict(scope='Every F month boundary with prior physical inventory of a different name. 21 sessions maximum including the decision; end at first new stock exit, next month checkpoint, or book cutoff. Old stock movement to first open common to both paths. Same pre-close notional rebalanced in both shadows, up to original raw request limited by inherited stake and no smaller than actual scheduled units. Same daily decision, shadow execution at next opening. No release of cash; mechanical attribution only, not tradable or used to select policies.'))
 tabs=defaultdict(list);market0=market();ix0=market0.lo+109
 for c in cost26:
  fee=.001 if c=='main'else .003
  t=info(trial,c,'F');book=loadp(trial,c,'F');full=extract(c);vec=defaultdict(dict)
  for values in full.values():
   for r in values:vec[r['i']-109][assets.index(r['asset'])]=r
  starts=[i for i,r in enumerate(t) if float(r['prior'])-float(r['held'])>1.e-8]
  for i in starts:
   s=assets.index(t[i]['winner']);old=next(j for j,r in vec[i].items()if r['old']>0 and j!=s)
   assert s!=old and t[i]['date'][:7]!=t[i-1]['date'][:7]
   def carry(j,k,opening=False):
    if j!=3 or k<market0.tr:return 0.
    return (market0.fop[k+1]-market0.fcl[k]) if opening else (market0.fcl[k+1]-market0.fop[k+1])
   prev=vec[i][old]['old'];initial=prev*market0.px[ix0+i,old]
   pre=vec[i][old]['beforeOpen'];event=[];bounded=[]
   for k in range(i,min(1300,i+21)):
    if t[k]['winner']!=t[i]['winner'] or (k>i and t[k]['date'][:7]!=t[i]['date'][:7]):break
    units=vec[k].get(s,{}).get('post',0.)
    need=max(units*market0.px[ix0+k,s],min(initial,S*float(t[k]['raw'])))
    event.append(k);bounded.append(need)
    if units<1.e-8:break
   def shadow(j,actualsize):
    qty=0. if actualsize or j!=old else prev;value=0.;friction=0.
    for k,size in zip(event,bounded):
     n=ix0+k;px=market0.px[n,j];op=market0.op[n+1,j];end=market0.px[n+1,j]
     new=vec[k].get(j,{}).get('post',0.)if actualsize else size/px
     if k>i:value+=qty*(op-px+carry(j,n,True))
     value+=new*(end-op+carry(j,n))
     friction+=abs(new-qty)*op*fee;qty=new
    return value,friction
   hold,holdFee=shadow(old,False);fullNew,_=shadow(s,False);ramp,_=shadow(s,True)
   actual=book['rows'][np.array(event)+109,2].sum()*S
   fees=sum(book['book'][k,17]for k in event)
   oldNet=pre+hold-holdFee;price=fullNew-hold;pace=ramp-fullNew;cost=holdFee-fees;slip=actual-(pre+ramp-fees)
   assert abs(price+pace+cost+slip-(actual-oldNet))<1.e-6
   assert abs(sum(v['net']for k in event for v in vec[k].values())-actual)<1.e-6
   tabs['events'].append(dict(cost=c,start=t[i]['date'],through=a.dates[event[-1]+110],outgoing=assets[old],incoming=assets[s],days=len(event),prior=initial,firstGrant=float(t[i]['goal'])*S,preOpen=pre,price=price,rebuild=pace,exitFee=prev*market0.op[ix0+i+1,old]*fee,allFee=fees,keepFee=holdFee,feeDelta=cost,residual=slip,keep=oldNet,actual=actual,delta=actual-oldNet))
  report=[v for v in tabs['events']if v['cost']==c]
  for name,group in [('all',report),('noSep',[v for v in report if v['start']!='2024-09-03'])]:
   tabs['sum'].append(dict(cost=c,scope=name,n=len(group),**{k:sum(v[k]for v in group)for k in ['price','rebuild','feeDelta','residual','delta','exitFee','allFee','keepFee']}))
 seal26(clock26,tabs)
if __name__=='__main__':attribution26()

