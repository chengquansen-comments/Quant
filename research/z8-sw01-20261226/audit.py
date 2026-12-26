"""Offline SW01 audit. Only Python 3.10+ and NumPy are needed for derived tables."""
import csv, io, json, math, hashlib, sys
from pathlib import Path
from collections import defaultdict
from datetime import date
import numpy as np

HERE=Path(__file__).resolve().parent
RUN=HERE/'run' if (HERE/'run').exists() else HERE.parents[1]/'data/local/soxs_template/research/z8-sw01_20261226'
E=75000
LEGS=['加密','V7','第三仓']
COINS=['BTC','ETH','SOL','HYPE']
STAGE=['修复','扩张','转弱','收缩']
EPS=1e-10
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ratio(x,y):return x/y if abs(y)>EPS else None
def mean(x):return float(np.mean(x)) if len(x) else None
def divmin(a,b):return ratio(np.minimum(a,b).sum(),b.sum())
def ds0(x):
    if isinstance(x,np.generic):x=x.item()
    return format(x,'.11g') if isinstance(x,float) else x
def asbytes(rows):
    f=io.StringIO()
    wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    wr.writeheader()
    for row in rows:wr.writerow({k:ds0(v) for k,v in row.items()})
    return f.getvalue().encode('utf-8-sig')

def horizons(R,core,h,cut):
    # The input ends at the last decision, not the last mark.
    A=np.abs(core)
    d=np.maximum(0,R[:-h]-np.lib.stride_tricks.sliding_window_view(R[1:],h).min(1))
    n=np.stack([np.maximum(A[j:len(A)-h+j]-A[:-h],0).sum(1) for j in range(1,h+1)]).max(0)
    i=np.arange(len(d))
    return d,n,~((i<cut)&(i+h>=cut))

def replenish(R):
    # First fall after previous return. Open durations are lower bounds.
    i=1
    while i<len(R):
        if R[i]<R[i-1]-EPS:
            k=i+1
            while k<len(R) and R[k]<R[i-1]-EPS:k+=1
            yield i,k
            i=k
        i+=1

def compute(root=RUN):
    cfg=json.loads((root/'protocol.json').read_bytes())
    p=cfg['parameters']
    data=dict(np.load(root/'evidence.npz',allow_pickle=False))
    ds=data['dates'].tolist()
    n=len(ds)-1
    cut=p['split']
    assert n==1300 and ds[cut]=='2025-09-05' and cfg['capital']==E
    ix=np.arange(n)
    ymd=np.array([d[:4] for d in ds[:-1]])
    days=np.array([(date.fromisoformat(t)-date.fromisoformat(ds[0])).days for t in ds])
    windows={'all':ix,'pre':ix[:cut],'post':ix[cut:]}
    windows.update({y:ix[ymd==y] for y in np.unique(ymd)})
    for j,(a,b) in enumerate(p['groups']):windows[f'G{j+1:02}']=ix[a:b]
    res=defaultdict(list)
    scores=data['score']
    assets=data['assets'].tolist()
    picks=np.full(n,-1)
    for t in ix:
        if not t or ds[t][:7]!=ds[t-1][:7]:
            valid=np.flatnonzero(np.isfinite(scores[t])&(scores[t]>0))
            lead=valid[np.argmax(scores[t,valid])] if len(valid) else -1
            res['months'].append(dict(day=ds[t],rank1=assets[lead] if lead>=0 else '',**{
                s:(scores[t,j] if np.isfinite(scores[t,j]) else None) for j,s in enumerate(assets)}))
        picks[t]=lead
    for key in ('native','stress','metrics','calibration'):
        res['wx_'+key]=json.loads(data['wx_'+key].item())
    for i,c in enumerate(('main','stress')):
        b=data['book'][i]
        tr=data['trace'][i]
        room,R,O,G,held,net,eligible,settled=tr[:,:8].T
        net=net/E
        P=R-np.maximum(O,G)
        assert min(P)>-EPS
        P=np.maximum(P,0)
        need=np.maximum(O-G,0)
        got=np.minimum(need,net)
        core=data[c+'_core']
        sat=data[c+'_sat']
        coin=data[c+'_coin']
        nav=data['nav'][i]
        cal=data['cal'][i]
        np.testing.assert_allclose(nav,cal[days],rtol=1e-10)
        np.testing.assert_allclose(abs(core[:,4:]).sum(1),b[:,7]/E,atol=EPS)
        np.testing.assert_allclose(O[1:],held[:-1]/E,atol=EPS)
        np.testing.assert_allclose(sat[:,:,2].sum(1)-b[:,16],b[:,3],atol=1e-7)
        np.testing.assert_allclose(coin[:,:,1].sum(1),b[:,1],atol=1e-7)
        np.testing.assert_allclose(coin[:,:,0],data['held'][i],atol=1e-7)
        assert np.all(abs(core[:cut,3])<EPS) and not np.any(abs(coin[:cut,3])>EPS)
        r=b[:,0]/E
        pnl=b[:,1:4]
        ret=pnl/E
        logpart=ret*np.divide(np.log1p(r),r,where=r!=0,out=np.ones_like(r))[:,None]
        np.testing.assert_allclose(logpart.sum(1),np.diff(np.log(nav)),atol=EPS)
        pos=b[:,[6,7,5]]/E
        goal=np.c_[abs(core[:,:4]).sum(1),abs(core[:,4:]).sum(1),G]
        order=data['order'][i,:,:,0]
        flow=data['flow'][i,:,:,0]
        regen=list(replenish(R))
        for a,k in regen:
            res['rebuild'].append(dict(cost=c,down=ds[a],base=R[a-1],first_drop=R[a-1]-R[a],
              return_day=ds[k] if k<n else '',elapsed=min(k,n-1)-a,open=int(k>=n)))
        for name,m in windows.items():
            a=m[0];e=m[-1]+1
            tail=m[np.argsort(r[m],kind='stable')[:math.ceil(.05*len(m))]]
            both=m[(pnl[m,0]<0)&(pnl[m,1]<0)]
            for j,L in enumerate(LEGS):
                res['attribution'].append(dict(cost=c,window=name,start=ds[a],end=ds[e],n=len(m),leg=L,
                  cash=pnl[m,j].sum(),log_contribution=logpart[m,j].sum(),mean_position=pos[m,j].mean(),
                  target_days=sum(goal[m,j]>EPS),held_days=sum(pos[m,j]>EPS),turn=b[m,11+j].sum(),
                  tail_n=len(tail),tail_mean=ret[tail,j].mean(),both_down=len(both),
                  both_mean=mean(ret[both,j]),both_positive=mean(pnl[both,j]>0),both_cash=pnl[both,j].sum(),
                  account_return=nav[e]/nav[a]-1))
            union=np.maximum(np.vstack((np.zeros((1,6)),sat[:-1,:,1])),sat[:,:,0]).sum(1)
            res['water'].append(dict(cost=c,window=name,n=len(m),room=room[m].mean(),reserve=R[m].mean(),old=O[m].mean(),
              goal=G[m].mean(),passive=P[m].mean(),passive_days=sum(P[m]>EPS),end_held=held[m].mean()/E,
              end_gap=b[m,9].mean()/E,overlap_days=sum(union[m]>R[m]+EPS),overlap_max=max(0,max(union[m]-R[m])),
              old_over_room=sum(O[m]>room[m]+EPS),recall_days=sum(need[m]>EPS),recall=need[m].sum()*E,
              recall_covered=divmin(net[m],need[m]),recall_missing=(need[m]-got[m]).sum()*E,
              eligible=eligible[m].sum(),settled=settled[m].sum(),core_peak=b[m,22].max(),
              core_over85=sum(b[m,22]>.85),headroom_p05=np.quantile(.85-b[m,22],.05),
              buy=ratio(flow[m,0].sum(),order[m,0].sum()),reduce=ratio(flow[m,1:].sum(),order[m,1:].sum()),
              stale_days=sum(data['inv'][i,m,4]>EPS),stale_peak=max(data['inv'][i,m,4])/E,
              core_fee=b[m,14].sum(),funding=b[m,15].sum(),resize=b[m,16].sum(),third_fee=b[m,17].sum()))
            if name not in ('all','pre','post'):continue
            for j,L in enumerate(COINS+assets):
                if j<4:
                    target=core[:,j];balance=coin[:,j,0]/E;profit=coin[:,j,1]
                    elig=m[m>=cut] if j==3 else m
                    rank=available=valid_days=None
                else:
                    target,balance,profit=sat[:,j-4].T
                    elig=m[np.isfinite(scores[m,j-4])]
                    month=[t for t in m if not t or ds[t][:7]!=ds[t-1][:7]]
                    available=sum(np.isfinite(scores[month,j-4]))
                    rank=sum(picks[month]==j-4)
                    valid_days=sum(data['valid'][a:e+1,j-4])
                on=m[np.abs(target[m])>EPS];own=m[abs(balance[m])>EPS]
                res['assets'].append(dict(cost=c,window=name,name=L,eligible_days=len(elig),closes=valid_days,
                  eligible_months=available,rank1=rank,target_days=len(on),held_days=len(own),
                  first_target=ds[on[0]] if len(on) else '',first_end=ds[own[0]+1] if len(own) else '',
                  mean_position=mean(balance[elig]),cash=profit[m].sum(),negative_cash=profit[m].clip(max=0).sum()))
        for j,(L,series) in enumerate(zip(LEGS,['crypto','semi','mix'])):
            for f in (21,5,42):
                stage=data[series+str(f)][:-1]
                for k,label in enumerate(STAGE):
                    for name in ('all','pre','post'):
                        m=windows[name];m=m[stage[m]==k]
                        res['cycle'].append(dict(cost=c,leg=L,clock=series,fast=f,window=name,stage=label,n=len(m),
                          mean_return=mean(ret[m,j]),account=mean(r[m]),pnl=pnl[m,j].sum(),mean_pos=mean(pos[m,j]),
                          mean_target=mean(goal[m,j]),passive=mean(P[m]),recall=mean(need[m]),
                          buy_timely=ratio(flow[m,0].sum(),order[m,0].sum()) if j==0 else None))
                for t,m,g in data['repairs']:
                    if m!=j or g!=f:continue
                    assert t+21<=n and not t<cut<t+21 and stage[t]==0
                    path=np.expm1(data['marketlog'][j,t:t+22]-data['marketlog'][j,t])
                    prof=np.r_[0.,ret[t:t+21,j].cumsum()]
                    res['events'].append(dict(cost=c,leg=L,fast=f,start=ds[t],end=ds[t+21],window='pre' if t<cut else 'post',
                      success=int(path[-1]>0),market=path[-1],up=max(path),down=-min(path),
                      first5=prof[5],worst5=min(prof[:6]),total21=prof[-1],giveback=max(prof)-prof[-1],
                      held5=pos[t:t+5,j].mean(),account5=nav[t+5]/nav[t]-1,account21=nav[t+21]/nav[t]-1))
                for ok in (0,1):
                    ev=[q for q in res['events'] if q['cost']==c and q['leg']==L and q['fast']==f and q['success']==ok]
                    vals=sorted([q['total21'] for q in ev],reverse=True)
                    pos_sum=sum(max(x,0) for x in vals)
                    res['wood'].append(dict(cost=c,leg=L,fast=f,success=ok,n=len(ev),pre=sum(q['window']=='pre' for q in ev),
                      **{k:mean([q[k] for q in ev]) for k in ['first5','worst5','total21','held5','giveback','up','down']},
                      after1=mean(vals[1:]),after3=mean(vals[3:]),top1=ratio(sum(max(x,0) for x in vals[:1]),pos_sum),
                      top3=ratio(sum(max(x,0) for x in vals[:3]),pos_sum),negative=sum(min(x,0) for x in vals)))
        for h in p['h']:
            D,N,valid=horizons(R,core,h,cut)
            t_all=np.flatnonzero(valid&(np.arange(len(D))>=p['start']))
            qd=[];qn=[]
            for t in t_all:
                hist=np.flatnonzero(valid[:t-h])
                assert hist[-1]+h<t
                qd.append(np.quantile(D[hist],p['q']))
                qn.append(np.quantile(N[hist],p['q']))
                res['forecast'].append(dict(cost=c,h=h,day=ds[t],through=ds[hist[-1]+h],end=ds[t+h],sample=len(hist),
                  R=R[t],P=P[t],core_headroom_lag=.85-b[t-1,22],Q90=qd[-1][1],N90=qn[-1][1],
                  future_draw=D[t],future_core=N[t]))
            for name in ('all','pre','post','spaced'):
                select=(t_all<cut if name=='pre' else t_all>=cut if name=='post' else np.ones(len(t_all),bool))
                if name=='spaced':
                    last=-h
                    for a,t in enumerate(t_all):
                        select[a]=t>=last+h
                        if select[a]:last=t
                t=t_all[select];d=D[t];s=P[t]
                for j,q in enumerate(p['q']):
                    pred=np.array(qd)[select,j]
                    nm=np.array(qn)[select,j]
                    res['coverage'].append(dict(cost=c,h=h,window=name,q=q,n=len(t),positive=sum(d>EPS),
                      mean_passive=mean(s),mean_pred=mean(pred),mean_draw=mean(d),
                      bounded_plan_posthoc=divmin(s,np.minimum(pred,R[t])),
                      plan_cover=divmin(s,pred),real_cover=divmin(s,d),full_given_positive=mean((s>=d-EPS)[d>EPS]),
                      mean_gap=mean((d-s).clip(min=0)),worst_gap=max((d-s).clip(min=0)),
                      calibration=mean(d<=pred+EPS),core_prediction=mean(nm),core_draw=mean(N[t]),
                      core_calibration=mean(N[t]<=nm+EPS)))
    return {k+'.csv':asbytes(v) for k,v in res.items()}

def verify():
    read=lambda p:json.loads(p.read_bytes())
    rec=read(RUN/'results.json')
    assert sha(RUN/'protocol.json')==rec['protocol_sha256']
    for k,h in rec['artifacts_sha256'].items():assert sha(RUN/k)==h,k
    for k,h in rec['results']['code'].items():assert sha(HERE/k)==h,k
    computed=compute()
    assert set(computed)==set(rec["artifacts_sha256"])-{"evidence.npz"}
    for name,raw in computed.items():
        data=lambda raw:list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        found,expected=data(raw),data((RUN/name).read_bytes())
        assert len(found)==len(expected),name
        for line,(row,ref) in enumerate(zip(found,expected),1):
            assert len(row)==len(ref)
            for x,y in zip(row,ref):
                if x!=y:assert math.isclose(float(x),float(y),rel_tol=1e-9,abs_tol=1e-10),(name,line,x,y)
        print('OK',name,len(found)-1)
    if (HERE/'manifest.json').exists():
        for file,h in read(HERE/'manifest.json').items():assert sha(HERE/file)==h,file
    print('SW01 OK')
if __name__=='__main__':verify()

