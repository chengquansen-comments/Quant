"""Re-open WX17 with independent sleeve definitions. Distinguish footprint from return per unit of footprint."""
from .z8_wx19_tests import *
sequences=R/'z8-wx19-sequence_20261226'
canonical_order=(0,1,2,3,4,0)
def split(pnl,units,yes,no):
    # Midpoint identity for the two pooled rates. This is an attribution, not a return on invested capital.
    if not len(yes) or not len(no):return [None]*5
    a,b=units[yes].mean(),units[no].mean()
    if min(a,b)<=1.e-10:return [a,b,None,None,None]
    x=pnl[yes].mean()/a;y=pnl[no].mean()/b
    footprint=(a-b)*(x+y)/2;eff=(x-y)*(a+b)/2
    assert abs(footprint+eff-(pnl[yes].mean()-pnl[no].mean()))<1.e-9
    return [a,b,footprint,eff,footprint+eff]
def run():
    sequences.mkdir(exist_ok=True)
    p=read_json(review/'protocol.json')
    p.update(strategy_id='Z8.WX19-sequence',data_visibility=dict(parent=verified(review),anchor=verified(checks),script=digest(Path(__file__))))
    p['parameters'].update(posthoc='复核WX17的59个合成转强起点。各仓分别观察21期，仍按水木火土金水，须不同收盘依次出现，后续另计21期。对照各自转强与独立固定网格，首端42期不重叠另列，未满足最短样本不出差值。原WX17组间差按各仓随后21期平均名义及对数贡献/平均名义的中点恒等式拆分，只对账，不把后验名义作为信号。原WX17混合活动用原程序复算。')
    p['scoring']='比较旧指标与各仓复刻，核对收益放缓能否迁移并按两成本及前后段保留。否则按反例记录。'
    freeze(sequences,p)
    examples=[];compare=[];attribution=[];alignment=[]
    old0=data(checks,'sensitivity')
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z)
        d=z['ds'];n=len(d)
        volume=np.load(study/'clock.npz')['volume']
        m=np.array([np.nanmedian(r)if np.any(np.isfinite(r))else np.nan for r in volume])
        legacy=indicator(a,b['log'],m)[0]
        solar=entry_indices(z,'mix',2.)
        for j in range(4):
            tag=(*sleeves,'WX17')[j]
            flags=z['D'][:,j]if j!=3 else legacy
            assert np.all(flags[21:]>=0)
            first=np.flatnonzero(np.diff(market(z,j,'D'))==2)+1 if j!=3 else solar
            sources=[('mix',solar),('grid',np.arange(21,n,21))]
            if j!=3:sources.append(('own',first))
            for clock,start in sources:
                for ph,l,h in spans:
                    use=start[(start>=max(l,21))&(start+42<=h)&~((start<982)&(start+42>982))]
                    for apart in [0,1]:
                        ix=disjoint(use,42)if apart else use
                        if not len(ix):continue
                        t=ix+21
                        amount=np.array([sequence(flags[i+1:i+22],canonical_order) for i in ix])
                        ok=amount==6
                        now=z['power'][t]-z['power'][ix]
                        future=z['power'][t+21]-z['power'][t]
                        exposure=(prefix(z['gross'][1:])[t+21]-prefix(z['gross'][1:])[t])/21
                        if j==3 and clock=='mix'and not apart:
                            q=next(q for q in old0 if q['cost']==c and q['market']=='mix' and float(q['k'])==2 and q['h']=='21' and q['phase']==ph)
                            np.testing.assert_allclose(difference(ok,future.sum(1)),float(q['gap']),atol=1.e-9)
                        meta=dict(cost=c,source=tag,anchor=clock,phase=ph,apart=apart,n=len(t),done=sum(ok))
                        total=future.sum(1)
                        row=dict(**meta,gap=difference(ok,total),simple=difference(ok,np.expm1(total)),prior=difference(ok,now.sum(1)))
                        for k,name in enumerate(sleeves):
                            row[name]=difference(ok,future[:,k])
                            a1,a0,ex,ef,dd=split(future[:,k],exposure[:,k],np.flatnonzero(ok),np.flatnonzero(~ok))
                            attribution.append(dict(**meta,leg=name,gross_yes=a1,gross_no=a0,notional=ex,per_unit=ef,total=dd))
                        compare.append(row)
                        if ph=='all'and not apart and clock=='mix':
                            for s0,at,steps0,yes,x,y,g in zip(ix,t,amount,ok,now,future,exposure):
                                examples.append(dict(cost=c,source=tag,i=s0,start=d[s0],known=d[at],end=d[at+21],steps=steps0,done=int(yes),before=np.expm1(x.sum()),after=np.expm1(y.sum()),
                                    crypto=y[0],v7=y[1],third=y[2],gross_c=g[0],gross_v=g[1],gross_a=g[2]))
        for tf in periods:
            d0=z[tf+'i'];ix=np.flatnonzero(d0==np.arange(n))
            for ph,l,h in spans:
                it=ix[(ix>=l)&(ix<h)]
                for j,name in enumerate(sleeves):
                    f=z[tf][it,j];codes=[''.join(np.array(list(roles))[r>0])or'无' for r in f]
                    for text,num in Counter(codes).most_common():
                        alignment.append(dict(cost=c,phase=ph,freq=tf,sleeve=name,roles=text,n=num,share=num/len(it)))
    for name,rows in [('sequence',compare),('decomposition',attribution),('traces',examples),('coexist',alignment)]:rowsave(sequences,name+'.csv',rows)
    finish(sequences,dict(cases=len(compare),forward=0));print(verified(sequences))
if __name__=='__main__':run()
