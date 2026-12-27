"""Portable daily accounting for the SW04 study. Only Python and NumPy."""
from pathlib import Path
import sys, csv, json, types, hashlib, math, io
import numpy as np
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.with_name('z8-sw02-20261226')))
import measure as m, causes, bounds
J=m.BASE;RET=m.RET
PRE='Z8.SW03-nursery@0.1.1'
def key(t):return 'Z8.SW04-'+t+'@0.1.0'
K,B,W,F,C,S,FL,INST,D3=[key(t)for t in ('confirm5','exit-first','release5','paper5','cash','six','no-idle','instant','delay-cash03')]
def read(folder):
    aux,data=m.getdata(folder)
    with np.load(folder/'paths.npz') as z:
        aux.update(watch=z['watch'],incumbent=z['incumbent'])
    return aux,data
def gap(ds,raw,case,arr,tab,c,primary):
    if case=='lag1':raw=np.vstack((raw[:1],raw[:-1]))
    m.gap(ds,raw,case,arr,tab,c,primary)
def book_tables(aux,paths,press=None):
    data={i:p for i,p in paths.items() if i[2]!='delay_legacy'}
    measure=types.FunctionType(m.summarize.__code__,dict(vars(m),CASH=C,gap=gap))
    tab=measure(dict(aux,signals=aux['watch']),data,K,press)
    for mod,keys in [(causes,[J,PRE,K,W,F,B,FL]),(bounds,[J,PRE,K,W,F,B,FL])]:
        tab.update(mod.analyze(aux,data,keys))
    for c in ('main','stress'):
        for case in ('normal','fixed','native','delay','lag1'):
            v={k:p for (cost,k,t),p in data.items() if t==case and c==cost}
            for k,other in ((J,m.J0),(PRE,D3),(K,C)):
                if k not in v or other not in v:continue
                a=v[k];b=v[other];r=a['book'][:,:3].copy()
                if case in ('delay','lag1'):r[:,1:3]=np.vstack((np.zeros((1,2)),r[:-1,1:3]))
                np.testing.assert_allclose(r,b['book'][:,:3],rtol=0,atol=1e-10)
                legacy=paths.get((c,other,'delay_legacy')) if case=='delay' else None
                if case in ('fixed','native'):
                    for x in ('target','held'):np.testing.assert_allclose(a[x],b[x],rtol=0,atol=1e-9)
                    np.testing.assert_allclose(a['legs'][:,:2],b['legs'][:,:2],rtol=0,atol=1e-9)
                tab['cash_check'].append(dict(cost=c,key=k,scenario=case,control=other,
                   max_reserve_diff=max(abs(r[:,0]-b['book'][:,0])),
                   request_mismatch=sum(np.any(abs(r[:,1:3]-b['book'][:,1:3])>1e-10,axis=1)),
                   legacy_mismatch=None if legacy is None else sum(np.any(abs(r[:,1:3]-legacy['book'][:,1:3])>1e-10,axis=1)),
                   target_diff_days=sum(np.any(abs(a['target']-b['target'])>1e-10,axis=1)),
                   inventory_diff_days=sum(np.any(abs(a['held']-b['held'])>1e-10,axis=1)),
                   relative=a['nav'][-1]/b['nav'][-1]-1,
                   legacy_relative=None if legacy is None else a['nav'][-1]/legacy['nav'][-1]-1))
            if case not in ('normal','fixed','native') or RET not in v:continue
            raw=aux[c][-len(v[RET]['nav']):-1]
            parts=[('crypto',slice(0,4)),('V7',slice(4,7))]
            rises=np.diff(np.c_[np.abs(raw[:,:4]).sum(1),np.abs(raw[:,4:]).sum(1)],axis=0,prepend=np.zeros((1,2)))>1e-10
            rises[0]=False
            both=rises.all(1)
            test=[]
            for j,(leg,sl) in enumerate(parts):
                y=v[RET];sgn=np.sign(y['target'][:,sl])
                goal=abs(y['target'][:,sl]);proxy=j==1 and case!='native'
                held=np.vstack((y['target'][:1,sl],y['target'][:-1,sl])) if proxy else y['start'][:,sl]
                d=np.maximum(0,goal-np.maximum(0,sgn*held))
                def gaps(path):
                    return np.minimum(d,np.maximum(0,goal-np.maximum(0,sgn*path['marked'][:,sl])))
                both &= d.sum(1)>1e-10
                test.append((leg,d,{k:gaps(v[k]) for k in [J,RET,PRE,K] if k in v}))
            for j,(leg,d,gs) in enumerate(test):
                for t,mask in [('same_days',both),('standard',rises[:,j]&(d.sum(1)>1e-10)),
                               ('other_demand',(~rises[:,j])&(d.sum(1)>1e-10)&(np.arange(len(d))>0))]:
                    for k,z in gs.items():
                        diff=z[mask]-gs[J][mask]
                        tab['concurrent'].append(dict(cost=c,key=k,scenario=case,leg=leg,sample=t,days=sum(mask),
                            demand=d[mask].sum(),gap=m.ratio(z[mask].sum(),d[mask].sum()),
                            worse_aggregate=sum(diff.sum(1)>1.e-8),worse_any_leg=sum(np.any(diff>1.e-8,axis=1))))
        # Wealth contrasts on identical full-account paths. Attribution uses the exact log decomposition.
        for scenario in ('normal','fixed','native'):
            a={k:v for (cost,k,t),v in data.items() if c==cost and t==scenario}
            for k,b,name in [(B,J,'exit'),(W,B,'water'),(F,B,'wood'),(K,W,'wood_after_water'),(K,F,'water_after_wood'),
                              (K,B,'both'),(K,PRE,'previous'),(K,S,'gas'),(K,INST,'persistence'),(K,J,'net'),(K,C,'cash'),(K,RET,'return')]:
                if k not in a or b not in a:continue
                def terms(x):
                    r=x['legs'].sum(1)
                    return (x['legs']*np.divide(np.log1p(r),r,where=r!=0,out=np.ones_like(r))[:,None]).sum(0)
                logd=terms(a[k])-terms(a[b])
                rel=a[k]['nav'][-1]/a[b]['nav'][-1]-1
                assert abs(np.expm1(logd.sum())-rel)<1.e-8
                tab['mechanism'].append(dict(cost=c,scenario=scenario,pair=name,key=k,ref=b,relative=rel,
                   crypto_log=logd[0],v7_log=logd[1],third_log=logd[2],log_sum=logd.sum()))
        for scenario in ('normal','fixed','native'):
            if (c,K,scenario) not in data:continue
            a=data[c,K,scenario];n=len(a['book'])
            ds=aux['dates'][-n-1:-1];ids=aux['watch'][-n-1:-1];names=aux['assets']
            for j,name in enumerate(names):
                on=ids[:,0]==j
                qualified=on&(ids[:,1]>=5)&(ids[:,4]>0)
                grow=qualified&(ids[:,1]>=10)&(ids[:,5]>0)
                target=a['third'][:,j,0]
                accepted=on&(target>1e-10)
                old=np.r_[0.,a['third'][:-1,j,1]* (a['nav'][:-2]/a['nav'][1:-1] if scenario=='normal' else 1.)]
                added=on&(target>old+1.e-8)
                # Matching holds inherited from 195 may exist after the name ceases to lead.
                assert not np.any(added&~qualified)
                assert not np.any(added&(target>.005+1e-9)&~grow)
                assert not np.any(added&(old<1.e-10)&(target>.005+1e-9))
                tab['watch'].append(dict(cost=c,scenario=scenario,asset=name,observed_days=sum(on),
                    spells=sum(on&~np.r_[False,on[:-1]]),qualified_days=sum(qualified),growth_days=sum(grow),
                    positive_targets=sum(accepted),add_days=sum(added),fresh=sum(added&(old<=1.e-10)),
                    increased_above_half_point=sum(added&(target>.005+1e-9)),first_add=ds[added][0] if any(added) else '',
                    net_all_roles=a['third'][:,j,2].sum()))
                for i in np.flatnonzero(added):
                    tab['admit'].append(dict(cost=c,scenario=scenario,day=ds[i],asset=name,
                       streak=int(ids[i,1]),score63=ids[i,4],score126=ids[i,5] if np.isfinite(ids[i,5]) else None,
                       prior=old[i],target=target[i],end=a['third'][i,j,1],new=int(old[i]<=1e-10)))
    return tab

