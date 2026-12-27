"""Matched reserve and per-core cash ledger."""
from .z8_jy_stress import *
def cash(c,k,x):
    core,third=sets[k]
    a=old.arrays(c)[{'W':'V','WD':'VD'}.get(core,core)]
    def move(i,j,limit,opening,tick,first,flat,rotate):
        return quote.shift(limit,opening,tick,25)if rotate and core.startswith('W')else limit
    du=d.du
    fn=d.locally(quote.custom(size,True),pricing=SimpleNamespace(REF=jx.m.quotes.REF,choose=jx.m.jt.joint(jx.m.jt.lead)),wxquote=move)
    def swap(i,total,carry,prev,common):
        t=x['trace'][i];fv=t[10]
        common[:4]*=t[9]*a['lim'][i];common[4:]*=fv
        swap.last=dict(eligible=0.,vratio=fv,quote=du.Q)
        return total*t[0],-total*du.u.COST[c]*t[11],0.
    b=fn(du.market,du.dates,a['dyn25'],a['semi'],du.u.COST[c],du.core,allocation=swap,vols=du.volumes)
    np.testing.assert_allclose(b['raw'][:,:2],x['book'][:,1:3],atol=1.e-6)
    np.testing.assert_allclose(b['raw'][:,2],-x['book'][:,16],atol=1.e-6)
    return b['nav'],b['raw']
def run():
    stage(Z,'cash',dict(cash='复制每期同预留、两核心倍率、加密限制、原报价与V7调拨费，第三仓无交易，不产生可动用新资金。V7净损益扣其调拨费，第三仓净损益加回该费，以第三仓净损益和现金路径差核对。'))
    init();idx=[]
    for c,k in product(cost,sets):
        x=loadp(c,k);v,r=cash(c,k,x)
        store(Z/f'{c}-{k}.npz',nav=v,raw=r)
        idx.append(dict(key=k,cost=c,cash=r.sum(),trade=x['book'][:,0].sum()-r.sum()))
        print(c,k,flush=True)
    rowsave(Z,'cash.csv',idx);finish(Z,dict(orders=False,forward=0));print(verified(Z))
if __name__=='__main__':run()
