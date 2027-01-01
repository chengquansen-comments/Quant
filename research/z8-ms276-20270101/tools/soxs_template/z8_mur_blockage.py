"""Post-hoc downside attribution in the frozen blocked execution scenario. No strategy changes."""
from .z8_mur_fit import *
out=home/'18-blockage'
def run():
    if sealed(out):return
    assert sealed(pressC)
    freeze(out,[pressC],dict(scope='换仓阻塞时六项原倍率均不及母版，事后检查每版对母版三个最差共同区间和三个最佳区间。对齐常规与阻塞，按同成本同倍率核对目标、期末持仓与损益。剔除只为静态分解，不重新选择参数。'))
    try:
        rows=[];summary=[]
        for c in costs:
            for md in modes:
                for k in variants:
                    sets0={(tag,sc):load(fp(pressC,c,tag,sc+'-'+md))for sc in ('normal','stuck')for tag in (G,k)}
                    lg=lambda s:np.diff(np.log(sets0[k,s]['nav']/sets0[G,s]['nav']))[cut:]
                    r=lg('stuck');w=lg('normal')
                    hi=np.argsort(r)
                    for side,ind in [('worst',hi[:3]),('best',hi[::-1][:3])]:
                        summary.append(dict(key=k,cost=c,mode=md,side=side,original=np.expm1(r.sum()),daysLog=r[ind].sum(),without=np.expm1(r.sum()-r[ind].sum()),normalLog=w[ind].sum()))
                        for order,i in enumerate(ind,1):
                            for case in ('normal','stuck'):
                                x,y=sets0[k,case],sets0[G,case]
                                d=(x['rows'][cut+i,:3]-y['rows'][cut+i,:3])*S
                                row=dict(key=k,cost=c,mode=md,case=case,side=side,rank=order,decision=dates[cut+i],end=dates[cut+i+1],deltaLog=r[i]if case=='stuck'else w[i],crypto=d[0],semi=d[1],third=d[2],net=d.sum())
                                for tag,t in [('current',x),('mother',y)]:
                                    for j0,symbol in enumerate(('BTC','ETH','SOL','HYPE')):
                                        for field in ('goal','core'):row[tag+'_'+field+'_'+symbol]=t[field][i,j0]
                                rows.append(row)
        csvout(out,'events',rows);csvout(out,'summary',summary);end(out,postHoc=True)
    except Exception:fail(out);raise
if __name__=='__main__':run()
