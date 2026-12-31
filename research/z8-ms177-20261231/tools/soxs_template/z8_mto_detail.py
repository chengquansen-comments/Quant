"""MS172. Post-selection diagnosis of blocked releases. No optimization."""
from .z8_mto_audit_r4 import *
from .z8_mto_lag import clockO,lagO
detail=home/'08-attribution'
def run():
    if check(detail):return
    assert all(check(p)for p in [lagO,clockO,evidence,pressureN])
    freeze(detail,'172-attribution',[lagO,clockO,evidence,pressureN],dict(selected=subject(),note='事后看正常执行可以启用增强、仅退出半量时仍有资金占用的共同日。按账户0.1%、1%残量报告，不作为忽略残量的阈值。按时间先后分组。共振强度按最初922期三本可用样本同向训练四分位分组。只对现有回放归因。'))
    try:
        records=defaultdict(list)
        for c in costs:
            raw=table(lagO,'days-'+c)
            for k in [B,P,subject()]:
                for u in ['raw','risk']:
                    data=pick(raw,key=k,series=u)
                    assert len(data)==1300
                    col=lambda key:np.array([float(r[key])for r in data])
                    wait=col('freeBlocked')>0
                    lost=col('highLost')>0
                    old=col('prior')
                    for ph in ['full','pre','post','late']:
                        i,j=segments[ph];mask=wait&(np.arange(1300)>=i-cut)&(np.arange(1300)<j-cut)
                        ids=np.flatnonzero(mask)
                        duration=[len(v)for v in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1)if len(v)]
                        for tag,sub in [('all',mask),('small',mask&(old<.001)),('under1',mask&(old<.01))]:
                            records['blocked'].append(dict(cost=c,key=k,series=u,phase=ph,band=tag,n=sum(sub),lost=sum(lost&sub),median=np.median(old[sub])if sub.any()else '',p90=np.quantile(old[sub],.9)if sub.any()else '',fullRuns=len(duration),fullLongest=max(duration,default=0),netLog=col('log')[sub].sum()))
            r=votes(c)
            strength0=np.array([strength('geo',v)for v in r])
            p=pathM(c,P)
            ix=(p['room'][:,4]<=1.e-10)&(strength0>0)
            edges=np.quantile(strength0[ix&(np.arange(1300)<train-cut)],[.25,.50,.75])
            groups=np.digitize(strength0,edges)
            for k in [B,P,*trials]:
                q=pathM(c,k);mass=np.maximum(0.,q['approval'][:,11:13]-1.)
                x=mass.max(1);diff=(q['rows'][cut:,:3]-p['rows'][cut:,:3]).sum(1)*S
                for ph in ['full','design','late','pre','post']:
                    i,j=segments[ph]
                    for it in range(4):
                        hit=(groups==it)&ix&(np.arange(1300)>=i-cut)&(np.arange(1300)<j-cut)
                        records['strength'].append(dict(cost=c,key=k,phase=ph,bin=it+1,floor=[0.,*edges][it],ceiling=[*edges,1.][it],n=sum(hit),mean=x[hit].mean()if hit.any()else '',over=sum(hit&(x>.15000001)),net=diff[hit].sum(),positive=sum(diff[hit]>1.e-8)))
            for ph,(i,j)in segments.items():
                for typ in ('raw','risk'):
                    parent=elected()[0]
                    arms=[parent,'171P2','171R','171J2']
                    navs=[pair_path(c,k,False,typ)['nav']for k in arms]
                    a,b0,d0,h=[n[j]/n[i]for n in navs]
                    records['interaction'].append(dict(cost=c,phase=ph,series=typ,cycle=parent,cash=b0/a-1,exit=d0/a-1,both=h/a-1,interaction=h*a/b0/d0-1))
        for name,data in records.items():save(detail,name,data)
        end(detail,'小额残仓依然计入义务。按金额分层为事后统计，不能用于豁免。',selected=subject())
    except Exception as err:failed(detail,err);raise
if __name__=='__main__':run()
