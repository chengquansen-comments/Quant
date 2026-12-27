"""Five separate scorecards. All fields are whole-path or sleeve fractions, not recommendation scores."""
import sys,csv,json,math,hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
H=Path(__file__).resolve().parent
UP=H.with_name('z8-sv04-20261227')
if UP.exists():sys.path.insert(0,str(UP))
import measure_sv as m
import portfolio as pf
if (H/'combo').is_dir():
    primary=H/'single';focus=H/'focus';combo=H/'combo'
else:
    root=H.parents[1]/'data/local/soxs_template/research/z8-sv07-11_20261227'
    primary=root/'single-r2';focus=root/'focus';combo=root/'combo'

def ratio(x,y):return x/y if abs(y)>1.e-12 else None
def avg(arr):return float(np.mean(arr))if len(arr) else None
def recoveries(nav):
    h=l=0
    for i in range(1,len(nav)+1):
        if i==len(nav) or nav[i]>=nav[h]*(1-1e-12):
            if nav[l]<=nav[h]*.9 and l+3<len(nav):yield h,l
            h=l=i
        elif nav[i]<nav[l]:l=i

def assess(aux,data,cfg):
    tab=defaultdict(list)
    ext=np.load(combo/'events.npz')
    ds=aux['dates'].tolist()
    j=cfg['baseline'];p=cfg['parameters'];k=p['primary'];a=p['secondary'];seq=p['sequence'];one=p['singles']
    for c in ('main','stress'):
        for case in ('normal','fixed','native'):
            arr={key:q for (cost,key,t),q in data.items()if cost==c and t==case}
            base=arr[j];n=len(base['legs']);start=1300-n
            cash=base['legs'][:,1];d=ds[start:];events=list(recoveries(aux[c+'v7'][start:]))
            for name,q in arr.items():
                contrib=q['legs'][:,1];log=pf.contributions(q)-pf.contributions(base)
                ee=np.abs(base['target'][:,4:]-q['target'][:,4:]).sum(1)>1.e-9
                risk=3*(q['target'][:,5]-q['target'][:,4])
                data0=dict(cost=c,case=case,key=name)
                got=[];miss=[]
                for t in ext['repairs']:
                    if t<start or t+21>=len(ds):continue
                    i=t-start;g=ext['sector'][t+21]>ext['sector'][t]
                    change=contrib[i:i+5].sum()
                    (got if g else miss).append(change)
                    if name in (j,k,a,*one):
                        tab['opportunities'].append(dict(**data0,day=ds[t],last=ds[t+21],success=int(g),
                            initial=change,net21=contrib[i:i+21].sum(),base5=cash[i:i+5].sum(),affected5=int(ee[i:i+5].any())))
                three=[]
                for h,l in events:
                    diff=contrib[l:l+3].sum()-cash[l:l+3].sum()
                    three.append(diff)
                    if name in (j,k,a,*one):
                        tab['recoveries'].append(dict(**data0,peak=d[h],trough=d[l],repaired=d[l+3],next3=diff,
                           before=(contrib[h:l]-cash[h:l]).sum(),affected3=int(ee[l:l+3].any())))
                fill=q['filled'][:,1].sum(0)
                tab['roles'].append(dict(**data0,changed=sum(ee),requests=sum(ee&(q['filled'][:,1,0]>0)),
                  wood=avg(got),success_n=len(got),failed=avg(miss),failed_n=len(miss),three=avg(three),three_n=len(three),
                  fire=ratio(contrib[cash>0].sum(),cash[cash>0].sum()),sector=risk.mean(),peak=risk.max(),
                  water=ratio(fill[1],fill[0]),delta_log=log.sum(),crypto_log=sum(log[:,0]),v7_log=sum(log[:,1]),third_log=sum(log[:,2]),
                  saved_down=log[cash<0,1].sum(),extra_up=log[cash>0,1].sum()))
            for t,label in enumerate(('wood','fire','earth','metal','water')):
                path=arr[seq[t]];previous=arr[j if t==0 else seq[t-1]];control=arr[one[t]]
                minus=p['minus'][t]
                tab['sequence'].append(dict(cost=c,case=case,element=label,order=t+1,key=seq[t],single=one[t],
                    alone=control['nav'][-1]/base['nav'][-1]-1,increment=path['nav'][-1]/previous['nav'][-1]-1,
                    cumulative=path['nav'][-1]/base['nav'][-1]-1,
                    removal=arr[k]['nav'][-1]/arr[minus]['nav'][-1]-1 if minus in arr else None))
            for name in (seq[2],seq[3],k,a,one[2],one[3]):
                v=arr[name];z=pf.contributions(v)-pf.contributions(base)
                for group in range(4):
                    mask=ext['phase'][start:]==group
                    tab['phases'].append(dict(cost=c,case=case,key=name,phase=['修复','扩张','转弱','收缩'][group],
                         n=sum(mask),delta=sum(z[mask].sum(1)),v7_log=z[mask,1].sum(),as_return=np.expm1(z[mask].sum())))
            for name in (k,a):
                v=arr[name];z=pf.contributions(v)-pf.contributions(base)
                for i,day in enumerate(d[:-1]):
                    tab['attribution'].append(dict(cost=c,case=case,key=name,signal=day,end=d[i+1],base_v7=cash[i],
                        candidate_v7=v['legs'][i,1],base_total=base['legs'][i].sum(),total=v['legs'][i].sum(),delta=z[i].sum(),
                        base_sector=3*(base['target'][i,5]-base['target'][i,4]),sector=3*(v['target'][i,5]-v['target'][i,4])))
    return tab

def controls():
    tbl,data,ds=pf.full(combo)
    cfg=m.read(combo/'protocol.json')
    aux,_=m.reader(combo)
    tbl.update(assess(aux,data,cfg))
    return tbl,data,ds

