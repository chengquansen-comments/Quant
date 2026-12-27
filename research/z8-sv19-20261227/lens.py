"""Attribution and stress diagnostics for the frozen SV19–22 J01 accounts."""
from pathlib import Path
import sys,math,hashlib
import numpy as np
from collections import defaultdict
H=Path(__file__).resolve().parent
UP=H.with_name('z8-sv04-20261227')
if UP.exists():sys.path.insert(0,str(UP))
import measure13 as m
import portfolio as pf
if (H/'inside').is_dir():root=H
else:root=H.parents[1]/'data/local/soxs_template/research/z8-sv19-21_20261227'
primary=root/'inside';combo=root/'portfolio';guard=root/'reserve';linked=root/'reserve-portfolio'
def effects(y,x,events,ds):
    v=np.log(y/y[0])-np.log(x/x[0])
    e=np.array([v[h]-v[l]for l,h in events])
    assert abs(e.sum()-v[-1])<1e-10
    pos=np.sort(e[e>1e-10])[::-1];neg=e[e< -1e-10];total=sum(pos)
    return dict(relative=np.expm1(v[-1]),positive=len(pos),negative=len(neg),neg_log=sum(neg),pos_log=total,
        top1=m.ratio(sum(pos[:1]),total),top3=m.ratio(sum(pos[:3]),total),effective=1/np.sum((pos/total)**2) if len(pos) else None,
        best=ds[events[e.argmax()][0]] if len(pos) else None,ex1=np.expm1(v[-1]-sum(pos[:1])),ex3=np.expm1(v[-1]-sum(pos[:3])))
def stats(v):return np.mean(v)if len(v) else None
def assess(aux,raw,cfg,folder):
    ds=aux['dates'].tolist();params=cfg['parameters'];names=params['sequence']
    b,j=cfg['controls'];ev=params['events']
    tab=defaultdict(list)
    with np.load(folder/'events.npz') as z:
        sector=z['sector'];phase=z['phase'];repairs=z['repairs']
    for c in ('main','stress'):
        for key in names:
            y=raw[c,key,'normal']
            for ref in (b,j):
                if key==ref:continue
                x=raw[c,ref,'normal']
                tab['dependency'].append(dict(cost=c,key=key,baseline=ref,**effects(y['nav'],x['nav'],ev,ds)))
            for t in ('normal','fixed','native'):
                path=raw[c,key,t];base=raw[c,b,t];n=len(path['legs']);d0=1300-n
                v=path['legs'][:,1];u=base['legs'][:,1]
                log=pf.contributions(path)-pf.contributions(base)
                change=np.sum(abs(path['target'][:,4:]-base['target'][:,4:]),axis=1)>1e-9
                info=dict(cost=c,key=key,case=t)
                runs=[(l,h)for l,h,_ in pf.intervals(aux[c+'v7'][d0:]) if h+3<=n]
                three=[]
                for h,l in runs:
                    z=(v-u)[l:l+3].sum();three.append(z)
                    tab['troughs'].append(dict(**info,peak=ds[h+d0],low=ds[l+d0],until=ds[l+d0+3],delta3=z,affected=int(any(change[l:l+3]))))
                gain=[];miss=[]
                for opening in repairs:
                    if opening<d0 or opening+21>=len(ds):continue
                    i=opening-d0;ok=bool(sector[opening+21]>sector[opening])
                    diff=(v-u)[i:i+5].sum()
                    (gain if ok else miss).append(diff)
                    tab['repair'].append(dict(**info,signal=ds[opening],until=ds[opening+21],success=int(ok),affected=int(any(change[i:i+5])),
                        delta5=diff,initial5=v[i:i+5].sum(),ref5=u[i:i+5].sum(),delta21=(v-u)[i:i+21].sum()))
                yes=u>0
                tab['roles'].append(dict(**info,changed=sum(change),success_n=len(gain),failed_n=len(miss),wood5=stats(gain),
                     failed5=stats(miss),troughs=len(three),wood3=stats(three),fire=m.ratio(v[yes].sum(),u[yes].sum()),
                     up_log=log[yes,1].sum(),down_log=log[u<0,1].sum(),flat_log=log[u==0,1].sum(),
                     crypto_log=log[:,0].sum(),v7_log=log[:,1].sum(),third_log=log[:,2].sum(),relative=np.expm1(log.sum())))
                for i,name in enumerate(('修复','扩张','转弱','收缩')):
                    on=phase[d0:]==i
                    tab['cycle'].append(dict(**info,phase=name,n=sum(on),changed=sum(change&on),
                       v7_log=log[on,1].sum(),full_log=log[on].sum(),relative=np.expm1(log[on].sum())))
            for t in ('normal','lag','lag2','delay','partial','half','stale','SOXX','SMH','stuck','thin','cross5','overlap'):
                if (c,key,t)not in raw:continue
                x=raw[c,b,t];z=raw[c,key,t]
                delta=(pf.contributions(z)-pf.contributions(x)).sum(0)
                end=z['nav'][-1]
                tab['sensitivity'].append(dict(cost=c,key=key,case=t,relative=end/x['nav'][-1]-1,own_move=end/y['nav'][-1]-1,
                     sv12_move=x['nav'][-1]/raw[c,b,'normal']['nav'][-1]-1,
                     j01=end/raw[c,j,t if (c,j,t)in raw else 'normal']['nav'][-1]-1 if t not in ('half','partial','stale') else None,
                     crypto_log=delta[0],v7_log=delta[1],third_log=delta[2]))
    return tab

def extra(aux,raw,cfg,folder):
    tab=defaultdict(list)
    ds=aux['dates'].tolist();p=cfg['parameters'];b=cfg['baseline'];j=cfg['controls'][1]
    local=primary if folder==combo else guard
    solo=m.read(local/'protocol.json')
    ordered=[q for q in p['sequence'] if q not in (b,j) and q.startswith(('Z8.SV19','Z8.SV20','Z8.SV21','Z8.SV22'))]
    for c in ('main','stress'):
        for key in ordered:
            x=raw[c,b,'normal'];y=raw[c,key,'normal'];gx=x['gross'].mean(0);gy=y['gross'].mean(0)
            target=np.minimum(gx,gy)
            def match(z,mean):
                v=z['legs']@np.divide(target,mean,out=np.ones_like(mean),where=mean>0)
                return np.r_[1.,np.cumprod(1+v)]
            vx=match(x,gx);vy=match(y,gy)
            tab['matched'].append(dict(cost=c,key=key,relative=vy[-1]/vx[-1]-1,delta_calmar=m.wealth(ds,vy,vx)['calmar']-m.wealth(ds,vx,vx)['calmar'],
                mean_crypto=target[0],mean_semi=target[1],mean_third=target[2]))
            sign=np.log(y['nav']/x['nav'])
            for i,(l,h)in enumerate(p['events']):
                z=raw.get((c,key,'omit'+str(i)))
                tab['omissions'].append(dict(cost=c,key=key,event=i,start=ds[l],end=ds[h],log_delta=sign[h]-sign[l],
                    removed=(z['nav'][-1]/x['nav'][-1]-1)if z else None))
            for length in (126,252):
                for side in (0,1):
                    start=(len(ds)-1)%length if side else 0
                    for i in range(start,len(ds)-length,length):
                        sl=slice(i,i+length+1)
                        vy=y['nav'][sl];vx=x['nav'][sl]
                        a=m.wealth(ds[sl],vy,vx);u=m.wealth(ds[sl],vx,vx)
                        tab['blocks'].append(dict(cost=c,key=key,width=length,align='tail' if side else 'head',start=ds[i],
                          end=ds[i+length],relative=a['relative'],calmar=a['calmar'],base=u['calmar'],win=int(a['calmar']>u['calmar']+1e-10)))
    return tab

