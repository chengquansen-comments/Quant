"""Full one-intervention replays under simultaneous blocked sales."""
from .z8_jyp_lock_check import *
T=dest('episodes')
def run():
    pairs=[(c,k)for c in cost for k in lead]
    src={k+c:digest(L/f'stuck-{c}-{k}.npz') for c,k in pairs}
    seal5(T,'episodes',dict(sources=src,method='见阻塞主表后，对所有V7新增受限日逐日撤销且由首日起重算，逐日核定机会成本和压力。同期原组合对照及朝同方向的连续限额不当作独立事件。移除某次干预不等同于扣除当日收益。只做风险诊断，不改参数。'))
    boot();rows=[]
    for c,k in pairs:
        full=read5(c,k,'stuck');parent=loadp1(c,mapping[k],'stuck')
        for i in np.flatnonzero(full['decision'][:,5]<1.-1.e-9):
            i=int(i);x=sim5(c,k,'stuck',off=[(i,i+1)])
            np.testing.assert_allclose(x['nav'][:i+1],full['nav'][:i+1],rtol=1e-10)
            u=x['limits'][:,4];y=full['limits'][:,4];f=f'{c}-{k}-{i}.npz'
            store(T/f,**{n:x[n]for n in ['book','nav','cal','limits','decision']})
            z=money(full)-money(x);a=z[i:].sum(0)
            rows.append(dict(key=k,cost=c,day=d34[i],end=d34[i+1],i=i,file=f,old=parent['limits'][i,4],without=u[i],withRule=y[i],noRuleDays=sum(u>=1.),withRuleDays=sum(y>=1.),nominal=full['decision'][i,23]*size,relative=full['nav'][-1]/x['nav'][-1]-1,dayCash=z[i].sum(),cash=sum(a),crypto=a[0],v7=a[1],third=a[2]))
            print(c,k,i,u[i],y[i],sum(a),flush=True)
    rowsave(T,'events.csv',rows);finish(T,dict(orders=False,paths=len(rows)));print(verified(T))
if __name__=='__main__':run()

