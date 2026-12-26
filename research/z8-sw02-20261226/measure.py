"""SW02 measurement on sealed replay paths; no account access."""
from pathlib import Path
import numpy as np
import json,csv,io,hashlib,math
from datetime import date
from collections import defaultdict
HERE=Path(__file__).resolve().parent
BASE='Z8.J01-vote-style25@0.1.0'
def key(s):return 'Z8.SW02-'+s+'@0.1.0'
JOINT=key('joint');RET=key('return');CASH=key('cash-joint');J0=key('cash-J01')
def ratio(x,y):
    return x/y if abs(y)>1.e-12 else None
def maxdd(v):return np.max(1-v/np.maximum.accumulate(v))
def at(x,q):return np.quantile(x,q) if len(x) else None
def asbytes(rows):
    f=io.StringIO()
    wr=csv.DictWriter(f,list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
    wr.writeheader()
    for row in rows:
        wr.writerow({k:(format(v,'.12g')if isinstance(v,(float,np.floating)) else v) for k,v in row.items()})
    return f.getvalue().encode('utf-8-sig')
def getdata(folder):
    logs=json.loads((folder/'index.json').read_bytes())
    with np.load(folder/'paths.npz') as z:
        aux={k:z[k]for k in ('dates','assets','signals','scores','main','stress')}
        data={(q['cost'],q['key'],q['scenario']):{s.split('_',1)[1]:z[s]for s in z.files if s.startswith(str(q['index'])+'_')}for q in logs}
    return aux,data

def performance(ds,a,base):
    v=a['nav'];cal=a['cal'];r=np.diff(v)/v[:-1]
    dd=1-cal/np.maximum.accumulate(cal);peaks=np.flatnonzero(dd<1e-12)
    depth=np.maximum.reduceat(dd,peaks)
    years=(date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days/365.25
    x=base['nav'];s=np.diff(x)/x[:-1]
    g=v[-1]/v[0];rate=g**(1/years)-1
    worst=np.argsort(r)[:math.ceil(.05*len(r))]
    u=a['legs'];gross=a['gross']
    z=dict(start=ds[0],end=ds[-1],n=len(r),cagr=rate,terminal=v[-1],multiple=g,cumulative=g-1,
           dd=max(dd),d15=sum(depth>.15),d20=sum(depth>.20),days15=sum(dd>=.15),days20=sum(dd>=.20),
           underwater=max(np.diff(np.r_[peaks,len(cal)]))-1,ulcer=np.mean(dd**2)**.5,
           es=-r[worst].mean(),calmar=ratio(rate,maxdd(v)),calmar_calendar=ratio(rate,max(dd)),
           sharpe=ratio(r.mean()*np.sqrt(252),r.std(ddof=1)),sortino=ratio(r.mean()*np.sqrt(252),np.mean(r.clip(max=0)**2)**.5),
           gross=gross.sum(1).mean(),peak=gross.sum(1).max(),capture=ratio(r[s>0].sum(),s[s>0].sum()),
           relative=g/(x[-1]/x[0])-1,crypto=u[:,0].sum(),v7=u[:,1].sum(),third=u[:,2].sum())
    if 'book' not in a:return z
    b=a['book'];fees=a['fees'];t=a['third'];fill=a['filled'].sum(0)
    assert np.allclose(u.sum(1),r,atol=1e-9,rtol=0)
    assert np.all(b[:,0]>=np.maximum(b[:,3],b[:,4])-1e-9)
    assert np.allclose(b[:,6],b[:,0]-np.maximum(b[:,3],b[:,4]),atol=1e-8)
    call=(b[:,3]-b[:,4]).clip(0)
    both=(u[:,0]<0)&(u[:,1]<0)
    z.update(turn=a['turn'].sum()/years,reserve=b[:,0].mean(),prior=b[:,3].mean(),goal=b[:,4].mean(),passive=b[:,6].mean(),
             used=b[:,7].mean(),core_fee=fees[:,0].sum(),core_funding=fees[:,1].sum(),fee3=b[:,9].sum(),resize=b[:,10].sum(),
             call_n=sum(call>1e-10),recall=ratio(np.minimum(call,b[:,8]).sum(),call.sum()),
             overdue=sum(b[:,3]>b[:,5]+1e-10),gas=t[:,6,2].sum(),both=sum(both),third_both=u[both,2].sum(),
             crypto_fill=ratio(fill[0,1],fill[0,0]),v7_fill=ratio(fill[1,1],fill[1,0]),third_fill=ratio(fill[2,1],fill[2,0]))
    return z

def gap(ds,raw,case,arr,tab,c,primary):
    full=arr[RET];base=arr[BASE]
    raw=raw[-len(ds):-1]
    if case=='delay':raw=np.vstack((raw[:1],raw[:-1]))
    X=np.column_stack([abs(raw[:,:4]).sum(1),abs(raw[:,4:]).sum(1)])
    change=np.diff(X,axis=0,prepend=X[:1])>1e-10
    for j,(leg,sl) in enumerate([('crypto',slice(0,4)),('V7',slice(4,7))]):
        direct=full['target'][:,sl]
        sign=np.sign(direct);target=np.abs(direct)
        prior=np.maximum(0,sign*full['start'][:,sl])
        d=(target-prior).clip(0)
        if j and case!='native':
            prior=np.maximum(0,sign*np.vstack((direct[:1],direct[:-1])))
            d=(target-prior).clip(0)
        def gaps(a):
            return np.column_stack([np.minimum(d,(target-(sign*a[field][:,sl]).clip(0)).clip(0)).sum(1)for field in ['target','marked']])
        ref,ret=gaps(base),gaps(full)
        mass=d.sum(1)
        for k,x in arr.items():
            val=gaps(x)
            for name,trig in [('all',change[:,j]),('both',change.all(1))]:
                on=trig&(mass>1e-10)
                v=val[on];den=mass[on].sum()
                tab['recovery'].append(dict(cost=c,key=k,scenario=case,leg=leg,slice=name,n=on.sum(),rises=trig.sum(),
                    demand=den,target_gap=ratio(v[:,0].sum(),den),actual_gap=ratio(v[:,1].sum(),den),
                    worse_J01=sum(v[:,1]>ref[on,1]+1e-8),worse_return=sum(v[:,1]>ret[on,1]+1e-8),
                    worse_target_J01=sum(v[:,0]>ref[on,0]+1e-8),worse_target_return=sum(v[:,0]>ret[on,0]+1e-8),
                    better_J01=sum(v[:,1]<ref[on,1]-1e-8),p95_gap=at(v[:,1],.95),
                    worst_extra_J01=max(v[:,1]-ref[on,1],default=None),model='target' if j and case!='native' else 'inventory'))
            if k==primary and case in ('normal','native','fixed'):
                for i in np.flatnonzero(change[:,j]&(mass>1e-10)):
                    tab['episodes'].append(dict(cost=c,scenario=case,day=ds[i],leg=leg,both=int(change[i].all()),
                      demand=mass[i],target_gap=val[i,0],marked_gap=val[i,1],J01=ref[i,1],returned=ret[i,1],reserve=x['book'][i,0],
                      old=x['book'][i,3],J01_reserve=base['book'][i,0]))

def summarize(aux,data,primary=JOINT,pressure=None):
    tab=defaultdict(list)
    dates=aux['dates'].tolist()
    for c in ('main','stress'):
        for case in dict.fromkeys(t for cc,k,t in data if cc==c):
            arr={k:v for (cc,k,t),v in data.items()if cc==c and t==case}
            ds=dates[-len(next(iter(arr.values()))['nav']):]
            baseline=arr.get(BASE,data[c,BASE,'normal'])
            for k,a in arr.items():
                common=dict(cost=c,key=k,scenario=case)
                m=performance(ds,a,baseline)
                if pressure is not None and 'held' in a:
                    book=a['held'];size=a['nav'][:-1] if case not in ('fixed','native') else np.full(len(book),75000.)
                    peak=pressure(book,size)
                    m.update(pressure=peak.max(),over85=sum(peak>.85))
                tab['metrics'].append(dict(**common,**m))
                if case in ('normal','fixed','native'):
                    ix=np.arange(len(ds)-1)
                    for win in ['all','pre','post',*sorted(set(t[:4]for t in ds[:-1]))]:
                        mask=ix if win=='all' else np.flatnonzero([t<'2025-09-05' if win=='pre' else t>='2025-09-05' if win=='post' else t[:4]==win for t in ds[:-1]])
                        if not len(mask):continue
                        lo,hi=mask[0],mask[-1]+1
                        v=a['nav'][lo:hi+1];u=baseline['nav'][lo:hi+1]
                        tab['periods'].append(dict(**common,window=win,start=ds[lo],end=ds[hi],returns=v[-1]/v[0]-1,
                             dd_common=maxdd(v),relative=(v[-1]/v[0])/(u[-1]/u[0])-1))
                    for j,symbol in enumerate(aux['assets']):
                        target,held,net=a['third'][:,j].T
                        it=ix[target>1e-10];ih=ix[held>1e-10]
                        starts=np.flatnonzero((held>1e-10)&(np.r_[0.,held[:-1]]<=1e-10))
                        tab['assets'].append(dict(**common,symbol=symbol,targets=len(it),held=len(ih),
                            first_target=ds[it[0]] if len(it) else '',first_end=ds[ih[0]+1] if len(ih) else '',starts=len(starts),
                            peak=held.max(),net=net.sum(),loss=net.clip(max=0).sum(),mean=held.mean()))
                if case=='normal' and k==primary:
                    for t,(j,ok,bad,z,u,v) in enumerate(aux['signals'][:-1]):
                        if j<0:continue
                        j=int(j);th=a['third'][t,j]
                        tab['nursery'].append(dict(cost=c,day=ds[t],name=aux['assets'][j],streak=int(ok),weak=int(bad),
                            score21=z,score63=u if np.isfinite(u) else None,score126=v if np.isfinite(v) else None,
                            target=th[0],held=th[1],pnl=th[2],reserve=a['book'][t,0]))
            if RET in arr and BASE in arr and primary in arr:
                gap(ds,aux[c],case,arr,tab,c,primary)
                for title,x,y in [('joint_cash',primary,CASH),('J01_cash',BASE,J0),('joint_J01',primary,BASE),
                                  ('joint_return',primary,RET),('cash_return',CASH,RET),('J01_return',BASE,RET)]:
                    if x not in arr or y not in arr:continue
                    a,b=arr[x],arr[y]
                    if title.endswith('_cash'):
                        np.testing.assert_allclose(a['book'][:,0],b['book'][:,0],atol=1e-10)
                        assert abs(b['third']).max()<1e-10
                    def contrib(p):
                        r=p['legs'].sum(1)
                        return (p['legs']*np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)[:,None]).sum(0)
                    D=contrib(a)-contrib(b)
                    rel=a['nav'][-1]/b['nav'][-1]-1
                    assert abs(D.sum()-np.log1p(rel))<1e-8
                    tab['compare'].append(dict(cost=c,scenario=case,pair=title,key=x,ref=y,relative=rel,
                        delta_log=D.sum(),crypto_log=D[0],v7_log=D[1],third_log=D[2],
                        fee3=(a['book'][:,9]-b['book'][:,9]).sum(),resize=(a['book'][:,10]-b['book'][:,10]).sum(),
                        corefee=(a['fees'][:,0]-b['fees'][:,0]).sum(),funding=(a['fees'][:,1]-b['fees'][:,1]).sum(),
                        avg_nominal_gap=np.abs(a['gross'][:,:2]-b['gross'][:,:2]).sum(1).mean()))
    return tab

