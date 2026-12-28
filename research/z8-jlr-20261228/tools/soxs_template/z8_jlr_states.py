"""Shared price state, distinct suspension and reduced permissions. No new thresholds."""
from .z8_jlr_core import *
from .z8_jlr_combined import FIRST,SECOND
T2=outp('states')
def make_signal(a,tag):
    if tag=='two':return jm.kr.normal(a,['noMin','noRetreat','noAbsolute','shared'])
    if tag=='pin':return jm.kr.normal(a,['noMin','noRetreat','noAbsolute','shared','priceOnly'])
    if tag=='nobtc':return jm.kr.normal(a,['noMin','noRetreat','noAbsolute','shared','noRotate'])
    if tag=='weak':return jm.kr.normal(a,['noMin','noRetreat','noAbsolute','noBreak'])
    if tag=='union':
        alt={day:r|dict(legs=[q|dict(div=q['div'] or q['weak'] or q['break'])for q in r['legs']])for day,r in a.items()}
        return jm.kr.normal(alt,['noMin','noRetreat','noAbsolute','noRelative','noBreak'])
    if tag=='short':
        return jm.kr.normal(a,['noMin','noRetreat','noAbsolute','shared','noDivergence'])
    raise ValueError(tag)
states2={'two':[6,8],'pin':[6,7],'nobtc':[5,7],'weak':[6,7],'union':[5,8],'short':[5,7]}
def run():
    freeze0(T2,'states',{'JLR-C2-'+k:v for k,v in states2.items()},dict(why='第一轮普通减档与趋势失效合用冷却损失较大。将普通弱势和放量统一为低额度态，背离用JPL37原暂停期，撤去单独高位上限和影子。nobtc停轮换，pin不要扩张确认，weak不要放量，union将三项合成暂停，short只减不暂停。原硬约束照常。',seen=verified(C)),[FIRST,SECOND])
    a=jm.data0()[0];rows=[]
    for k in states2:
        sig=make_signal(a,k);plan=jm.paths(sig)[1]
        for c in cost:
            w=jm.make(c,'directM',sig,plan)[:,:4];f=f'{c}-{k}.npz'
            v=np.max(abs(w-coins(c,'simpleM')),1)>1e-10
            store(T2/f,w=w);rows.append(dict(key=k,cost=c,pre=v[:982].sum(),post=v[982:1300].sum(),intervals=sum(v&~np.r_[False,v[:-1]])))
            print(rows[-1],flush=True)
    rowsave(T2,'diff.csv',rows);finish(T2,dict(orders=False));print(verified(T2))
if __name__=='__main__':
    from .z8_jlr_combined import FIRST,SECOND
    run()

