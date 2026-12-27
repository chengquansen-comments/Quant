"""Causal intervention coverage and ex-post V7 recovery diagnostics."""
from measure_sv import *
from portfolio import contributions
def cycles(d5,d6):
    cfg=read(d6/'protocol.json');J=cfg['baseline'];focus=cfg['parameters']['primary']
    keys=[J,focus,cfg['parameters']['secondary'],'Z8.SV06-trim@0.1.0']
    g,b=reader(d5);aux,x=reader(d6);ds=aux['dates'].tolist()
    clock=np.load(d6/'evaluation.npz');repairs=clock['repairs']
    tab=defaultdict(list)
    for c in ('main','stress'):
        for sc in ['normal','fixed','native']:
            ref=x[c,J,sc];n=len(ref['legs']);offset=1300-n
            acts=ds[offset:];v=aux[c+'v7'][offset:];peak=trough=0;events=[]
            for i in range(1,len(v)+1):
                if i==len(v) or v[i]>=v[peak]*(1-1e-12):
                    if v[trough]<=.9*v[peak]:events.append((peak,trough))
                    peak=trough=i
                elif v[i]<v[trough]:trough=i
            refv=ref['legs'][:,1]
            for key in keys:
                q=x[c,key,sc];vol=q['legs'][:,1]
                ev=[i for i in events if i[1]+3<=n];rr=[]
                for hi,lo in ev:
                    d=(vol[lo:lo+3]-refv[lo:lo+3]).sum()
                    rr.append(d)
                    tab['recovery'].append(dict(cost=c,case=sc,key=key,high=acts[hi],low=acts[lo],last=acts[lo+3],
                      depth=1-v[lo]/v[hi],core_delta3=d,core_down_delta=(vol[hi:lo]-refv[hi:lo]).sum()))
                good=[];bad=[]
                for i in repairs:
                    if i<offset or i+21>1300:continue
                    y=vol[i-offset:i-offset+5].sum();ok=clock['sector'][i+21]>clock['sector'][i]
                    (good if ok else bad).append(y)
                    tab['wood'].append(dict(cost=c,case=sc,key=key,start=ds[i],end=ds[i+21],success=int(ok),v7_first5=y))
                lift=contributions(q)-contributions(ref)
                active=abs(q['target'][:,4:]-ref['target'][:,4:]).sum(1)>1e-9
                fill=q['filled'][:,1,0]
                tab['roles'].append(dict(cost=c,case=sc,key=key,changed=sum(active),requests=sum(active&(fill>0)),
                   repairs=len(good),wood=np.mean(good) if good else None,failures=len(bad),wood_failed=np.mean(bad) if bad else None,
                   fire=ratio(sum(vol[refv>0]),sum(refv[refv>0])),declines=len(ev),recovery3=np.mean(rr)if rr else None,
                   delta_v7=sum(lift[:,1]),log_up=sum(lift[refv>0,1]),log_down=sum(lift[refv<0,1])))
    return tab

