"""BZW09. Timestamp of capital permission versus opportunity, not an execution strategy."""
from .z8_bzw09_book import *
def clock_audit():
 if ready9(atime):return
 lock9(atime,'09-clock',dict(phase='Earliest 1300-period date is a handover, report both with and without it. Within-month asset pairing compares to other valid closes of that winner/month. Circularly shift labels over complete days within each block, 4000 draws. Pure diagnostic, not a feasible order schedule.',observation='First new buy under positive budget spells measured by the existence of a confirmed increment, delays in NY sessions. Budget is after room, staged ceiling and core, before the additional refund request. No dollar transfer inferred. Observations with non-overlapping 5-day horizons sampled greedily.'),[plan9,decomp,trial],__file__)
 tab=defaultdict(list)
 for c in costs9:
  t=load_rows(c)[109:];b=loadp(trial,c,'F');intent=info(trial,c,'F')
  bb=b['book'];cap=np.array([float(v['budget'])for v in intent]);pr=np.r_[0.,cap[:-1]];eps=1.e-8
  begin=(cap>eps)&(pr<=eps);plus=cap>pr+eps
  new=np.maximum(0,b['third']-np.array([x['held']for x in t]))
  assert len(t)==1300
  states=np.select([begin,plus,cap<pr-eps,cap>eps],['restore','expand','shrink','level'],'off')
  cases=np.array([r['case']for r in t]);dates=np.array([r['date']for r in t])
  family=np.array([r['month']+'_'+r['asset']for r in t]);spell=np.array([r['spell']for r in t])
  gross=bb[:,5]/S
  pnls=bb[:,3]
  for i,r in enumerate(t):
   tab['days'].append(dict(cost=c,day=r['date'],asset=r['asset'],stage=states[i],budget=cap[i],delta=cap[i]-pr[i],held=r['held'],goal=r['goal'],role=r['role'],increase=new[i],actualEnd=gross[i],reserve=bb[i,4]/S,raw=float(intent[i]['raw']),net=pnls[i],crypto=b['rows'][i+109,4],semi=b['rows'][i+109,5],f5=r['f5']))
  seen=0
  for i in np.flatnonzero(begin):
   h=next((j for j in range(i+1,len(t))if cap[j]<=eps),len(t))
   ix=next((j for j in range(i,h)if new[j]>eps),None)
   ok=next((j for j in range(i,h)if new[j]>eps and gross[j]>eps and bb[j,13]>eps),None)
   independent=i>=seen
   if independent:seen=i+5
   tab['spells'].append(dict(cost=c,date=dates[i],asset=t[i]['asset'],month=t[i]['month'],firstInBook=int(i==0),role=t[i]['role'],days=h-i,openEnded=int(h==len(t)),initial=cap[i],maxcap=max(cap[i:h]),preHeld=t[i]['held'],intentWait=ix-i if ix is not None else '',fillWait=ok-i+1 if ok is not None else '',onDay=int(new[i]>eps),nextOpen=int(ok==i),nonoverlap=int(independent),f5=t[i]['f5'],bought5=t[ok]['f5'] if ok is not None else '',thirdDuring=sum(pnls[i:h]),thirdThroughRecall=sum(pnls[i:h+1])))
  idx=np.arange(len(t))
  masks=dict(restore=begin,expand=plus&~begin,allUp=plus,shrink=cap<pr-eps,off=cap<eps,onBuy=begin&(new>eps),deferred=begin&(new<=eps),adds=(new>eps)&(np.array([r['held']for r in t])>eps))
  for key,mask in masks.items():
   for wd in [1,5,10,20]:
    y=np.array([x['f'+str(wd)]for x in t])
    for group in ['all','noBridge','other','spaced','spell','weighted']:
     if wd!=5 and group!='all':continue
     valid=np.isfinite(y);m=mask.copy();units=family
     if group=='noBridge':m[0]=False
     if group=='other':
      valid&=np.convolve((cases!='other').astype(int),np.ones(wd+1,int),mode='full')[wd:]==0
     if group=='spaced':
      nxt=0
      for j in np.flatnonzero(m&valid):
       if j<nxt:m[j]=False
       else:nxt=j+wd
     if group=='spell':units=spell
     use=m&valid
     weights=np.ones(len(y)) if group!='weighted' else np.maximum(abs(cap-pr),0.)if key!='adds'else new
     use &=weights>0
     if not use.any():continue
     rng=np.random.default_rng(20261230)
     base=[];sums=[];vol=[];null=np.zeros(4000)
     for block in np.unique(units[use]):
      u=(units==block)&valid;win=use[u];vals=y[u];w=weights[u]*win
      if np.all(win)or sum(w)==0:continue
      total=sum(w);off=vals[~win].mean();v=vals@w/total
      base.append(off);sums.append(v);vol.append(total)
      # Same cluster of release dates, shifted over all possible positions.
      delta=np.array([np.roll(vals,z)@w-total*np.mean(np.roll(vals,z)[~win])for z in range(len(vals))])
      null+=delta[rng.integers(0,len(vals),size=len(null))]
     if not vol:continue
     value=np.average(sums,weights=vol);control=np.average(base,weights=vol);gain=value-control
     p=(sum(abs(null/sum(vol))>=abs(gain)-1.e-12)+1)/(len(null)+1)
     tab['paired'].append(dict(cost=c,event=key,h=wd,scope=group,blocks=len(vol),paired_weight=sum(vol),eventAvg=value,otherAvg=control,delta=gain,p2=p,**empirical(y[use])))
 seal9(atime,tab,comparison='same-clock other days, two-sided placebo only')
if __name__=='__main__':clock_audit()

