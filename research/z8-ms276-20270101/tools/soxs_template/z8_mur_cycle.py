"""Descriptive attribution. No cycle dates enter strategy construction or scoring."""
from .z8_mur_fit import *
out=home/'15-cycle'
clockPath=R/'z8-wx02-cycle_20261226'
def run():
    if sealed(out):return
    assert sealed(metricsC)and sealed(attrC)
    verify(clockPath)
    freeze(out,[metricsC,attrC,clockPath],dict(postHoc=True,scope='在看到主窗原倍率的单项与合并结果后，按已冻结WX02三个时钟描述同日收盘到下一共同收盘的对数贡献。作用日与其他日期分列。不能据此按后段挑选新规则。',bands=[5,21,42]))
    try:
        with np.load(clockPath/'clock.npz')as f:
            assert list(f['dates'])==list(dates[cut:])
            masks={w:f['mix'+str(w)][:-1]for w in (5,21,42)}
        rows=[];dt=[];summary=[]
        for c in costs:
            for md in modes:
                b=book(c,G,md)
                for k in variants:
                    x=book(c,k,md);z=x['intervention']
                    active=(z[:,[3,4,8]]>1.e-10).any(1)
                    logs=np.diff(np.log(x['nav'][cut:]/b['nav'][cut:]))
                    cash=(x['rows'][cut:,:3]-b['rows'][cut:,:3])*S
                    order=x['order'][:,1:,:2].sum(1)-b['order'][:,1:,:2].sum(1)
                    for phase in ('actual','dual','post','late','earlyClean'):
                        l,h=phases[phase];inside=(np.arange(len(logs))>=l-cut)&(np.arange(len(logs))<h-cut)
                        tag=dict(key=k,cost=c,mode=md,phase=phase)
                        for w,labels0 in masks.items():
                            total=0.
                            for code,kind in enumerate(['修复','扩张','转弱','收缩']):
                                mask=inside&(labels0==code)
                                local=mask&active
                                total+=logs[mask].sum()
                                rows.append(dict(**tag,window=w,stage=kind,n=sum(mask),touched=sum(local),allLog=logs[mask].sum(),onLog=logs[local].sum(),offLog=logs[mask&~active].sum(),net=cash[mask].sum(),crypto=cash[mask,0].sum(),semi=cash[mask,1].sum(),third=cash[mask,2].sum()))
                            assert abs(total-logs[inside].sum())<1e-10
                        highs=sorted(np.flatnonzero(inside),key=lambda i:-logs[i])
                        summary.append(dict(**tag,best=dates[cut+highs[0]],worst=dates[cut+highs[-1]],removed=np.expm1(logs[highs[1:]].sum()),removed3=np.expm1(logs[highs[3:]].sum()),days=sum(active&inside),meanCapOn=z[inside&active,3].mean() if sum(active&inside)>0 else 0.))
                        if phase in ('dual','post')and k==A:
                            for side,idx in [('positive',highs[:5]),('negative',highs[-5:])]:
                                for i in idx:
                                    dt.append(dict(**tag,sign=side,signal=dates[cut+i],end=dates[cut+i+1],cycle=masks[21][i],down=z[i,3],log=logs[i],net=cash[i].sum(),crypto=cash[i,0],semi=cash[i,1],third=cash[i,2],ask=order[i,0],filled=order[i,1]))
        csvout(out,'regimes',rows);csvout(out,'extremes',dt);csvout(out,'concentration',summary)
        end(out,postHoc=True,role='diagnostic')
    except Exception:fail(out);raise
if __name__=='__main__':run()
