"""BZW13. Historical, perfect-information bounds at fixed core, cash and fees."""
from .z8_bzw13_lots import *
def bookview(x,change):
 # Third credits settle on common closes. Intermediate calendar points only rescale.
 base=x['nav'];cal=x['cal'];day=a.eng.days
 assert len(day)==len(base) and day[-1]+1==len(cal)
 grow=1+change/(S*base[1:]/base[:-1])
 assert np.all(grow>0)
 factor=np.r_[1.,grow.cumprod()]
 v=base*factor;cv=cal*factor[np.searchsorted(day,np.arange(len(cal)),side='right')-1]
 np.testing.assert_allclose(cv[day],v,rtol=1.e-10)
 np.testing.assert_allclose(np.diff(v)/v[:-1],x['rows'][:,:3].sum(1)+change/S,atol=1.e-10)
 d=1-cv/np.maximum.accumulate(cv);low=int(np.argmax(d));start=int(np.argmax(cv[:low+1]));orig=datetime.date.fromisoformat(a.dates[0])
 return dict(nav=v,cal=cv,rows=x['rows'],turn=x['turn']),dict(peak=str(orig+datetime.timedelta(days=start)),trough=str(orig+datetime.timedelta(days=low)))
def gain(x,change,l=0,r=1409):
 y,dates=bookview(x,change);orig=a.z.metric(x,l,r);w=a.z.metric(y,l,r)
 return dict(start=a.dates[l],end=a.dates[r],usd=change[l:r].sum(),cagr=w['cagr'],cagrDelta=w['cagr']-orig['cagr'],dd=w['dd'],ddReduction=orig['dd']-w['dd'],calmar=w['calmar'],terminal=w['multiple'],terminalDelta=w['multiple']/orig['multiple']-1,**(dates if l==0 else {'peak':'','trough':''}))
def shadow(qty,slots,t,mode):
 remain=np.zeros(len(slots));day=np.zeros_like(qty);k=0
 for i,r in enumerate(t):
  if sum(remain)>1.e-9:
   assert abs(sum(remain)-r['old'])<1.e-7
   day[:,i]=remain/r['old']*r['openExitNet']
  remain-=allocate_units(remain,r['sold'],mode);remain[abs(remain)<1.e-10]=0
  if r['buy']>0:
   assert slots[k]==i
   remain[k]+=r['buy'];k+=1
 return day
def oracle(t,pnl,slots,mode,den):
 actual=pnl.sum(0);shape=len(t);lifetime=pnl.sum(1)
 exits=shadow(pnl,slots,t,mode);candidates={};when={}
 zero=np.zeros(shape)
 def offer(name,proposal,i=-1):
  # Each candidate is a PnL delta, not an additional return on released capital.
  if name not in candidates or sum(proposal)>sum(candidates[name])+1e-9:
   candidates[name]=proposal;when[name]=i
 for name in ('exit','cutAdds','joint','jointFirstOptional','exitLate'):offer(name,zero.copy())
 offer('fees',np.array([r['fee']for r in t]))
 offer('campaign',-actual if sum(actual)<0 else zero.copy())
 offer('first',-pnl[0]if lifetime[0]<0 else zero.copy())
 offer('adds',-pnl[1:][lifetime[1:]<0].sum(0))
 offer('allLots',-pnl[lifetime<0].sum(0))
 offer('avoidFirst',-pnl[0]);offer('avoidAdds',-pnl[1:].sum(0))
 offer('dailyFloor',np.maximum(0.,-actual))
 # Contact plane of log(1+r) at baseline. Maximizing this linear upper bound
 # separately over each lot is valid even on dates shared by two campaigns.
 upper={k:0. for k in ('adds','exit','joint','jointFirstOptional','cutAdds')}
 upper['adds']=sum(np.maximum(0,-(pnl[1:]@(1./den))))
 upper['allLots']=sum(np.maximum(0,-(pnl@(1./den))))
 for k in range(1,len(slots)):
  v=-pnl[k:].sum(0)
  offer('cutAdds',v,slots[k]);upper['cutAdds']=max(upper['cutAdds'],sum(v/den))
 for i in range(1,shape+1):
  keep=pnl.copy()
  if i<shape:
   keep[:,i:]=0.;keep[:,i]=exits[:,i]
  delta=keep.sum(0)-actual;offer('exit',delta,i)
  if i>=2:offer('exitLate',delta,i)
  upper['exit']=max(upper['exit'],sum(delta/den))
  for name,limit in [('joint',1),('jointFirstOptional',0)]:
   adjusted=keep.copy()
   drop=(np.arange(len(slots))>=limit)&(keep.sum(1)<0)
   adjusted[drop]=0.
   offer(name,adjusted.sum(0)-actual,i)
   bound=sum(delta/den)+sum(np.maximum(0.,-keep[limit:]@(1./den)))
   upper[name]=max(upper[name],bound)
 # Per-lot perfect daily convention. This dominates any of the constructed skip/exit paths.
 candidates['envelope']=np.maximum(np.maximum(pnl,0.),exits).sum(0)-actual;when['envelope']=-1
 for name,v in candidates.items():
  if name!='fees':assert np.all(candidates['envelope']>=v-1.e-6),name
  if name in upper:assert upper[name]+1.e-8>=sum(np.log1p(v/den))
 return candidates,when,upper
def examine():
 if (oracle13/'results.json').exists():verify13(oracle13);return
 verify13(lots13)
 lock13(oracle13,'space',__file__,[spec13,ledger13,lots13,trial],extra='Supplementary favorable joint set: first entry mandatory, any losing adds skipped, one irreversible next-open liquidation (prior quantity at NY open less explicit costs and pre-open funding). Optional first lot allowed as looser diagnostic. Includes daily per-lot maximum envelope, delay on earliest permitted liquidation, and no-add counterfactual. Maximize fixed-dollar gains by episode, also rigorous linear tangent upper limit for CAGR. Not a strategy or absolute bound outside the fixed release path.')
 tabs=defaultdict(list);paths={}
 for c in costs9:
  x=loadp(trial,c,'F');t=extract(c);ratio=x['nav'][1:]/x['nav'][:-1];den=S*ratio
  base=a.z.metric(x,0,1409);yrs=a.eng.days[-1]/365.25
  tabs['threshold'].append(dict(cost=c,baseline=base['cagr'],dd=base['dd'],years=yrs,requiredTerminal=((1+base['cagr']+.20)/(1+base['cagr']))**yrs-1,minimumTangent=yrs*math.log1p(.20/(1+base['cagr']))))
  for method in methods:
   groups=defaultdict(dict);ups=defaultdict(dict)
   for eid,series in t.items():
    z,slots=trace(c,eid,series,method,defaultdict(list));l=series[0]['i'];r=l+len(series)
    cand,when,upper=oracle(series,z,slots,method,den[l:r])
    for name,delta in cand.items():
     v=np.zeros(1409);v[l:r]=delta;groups[name][eid]=v
     if name in upper:ups[name][eid]=upper[name]
     j=when[name]
     tabs['choices'].append(dict(cost=c,method=method,scenario=name,id=eid,asset=series[0]['asset'],date=series[0]['date'],case=part(series[0]),pnlBefore=z.sum(),pnlAfter=z.sum()+sum(delta),saved=sum(delta),action=series[j]['date']if 0<=j<len(series)else '',execution=series[j]['end']if 0<=j<len(series)else ''))
   for name,changes in groups.items():
    order=sorted(changes,key=lambda j:-changes[j].sum())
    positive=[k for k in order if sum(changes[k])>1.e-7]
    amounts=[sum(changes[j])for j in positive]
    ids=list(t)
    segments={'full':ids,'exFocus':[j for j in ids if part(t[j][0])=='other'],'exSilver':[j for j in ids if part(t[j][0])!='silver'],'exOil':[j for j in ids if part(t[j][0])!='oil'],'closed':[j for j in ids if t[j][-1]['closed']],'ex1':[j for j in ids if j not in positive[:1]],'ex3':[j for j in ids if j not in positive[:3]]}
    for sym in assets:segments['without'+sym]=[j for j in ids if t[j][0]['asset']!=sym]
    for label,subset in segments.items():
     d=np.array([changes[j]for j in subset]).sum(0)
     g=gain(x,d)
     if name in ups:
      b=sum(ups[name][j]for j in subset);bound=(1+base['cagr'])*np.expm1(b/yrs)
      assert bound>=g['cagrDelta']-1.e-7
     else:bound=''
     tabs['limits'].append(dict(cost=c,method=method,scenario=name,scope=label,affected=sum(k in positive for k in subset),tangentMaxCagrDelta=bound,**g))
     if label=='full':
      paths[c+'_'+method+'_'+name]=d
      tabs['concentration'].append(dict(cost=c,method=method,scenario=name,n=len(positive),top1=amounts[0]/sum(amounts)if amounts else '',top3=sum(amounts[:3])/sum(amounts)if amounts else '',best=positive[0]if amounts else '',topIDs=','.join(map(str,positive[:3]))))
      if method=='proportional':
       for sub,(l,h)in dict(a.spans,BZ=(1234,1409)).items():
        tabs['windows'].append(dict(cost=c,scenario=name,scope=sub,**gain(x,d,l,h)))
       for year in sorted(set(q[:4]for q in a.dates[1:])):
        ii=np.flatnonzero([q[:4]==year for q in a.dates[1:]])
        tabs['years'].append(dict(cost=c,scenario=name,year=year,**gain(x,d,int(ii[0]),int(ii[-1])+1)))
   if method=='proportional':
    for k in ('adds','exit','joint','envelope'):
     v=paths[c+'_'+method+'_'+k]
     print(c,k,gain(x,v),flush=True)
 store(oracle13/'changes.npz',**paths);seal13(oracle13,tabs,ranking=False,expost=True)
if __name__=='__main__':examine()

