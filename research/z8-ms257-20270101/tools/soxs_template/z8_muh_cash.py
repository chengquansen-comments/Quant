"""Fill-by-fill attribution for the original 1.075 books. Include funding and both buy and sale charges."""
from .z8_muh_book import *
from . import z8_msupr_intraday as intra
def compute(c,x,tape):
    from .z8_wx06_water import du
    bars,funds,terms,_,lot,*_=du.market
    lot=np.array(lot[:4]);fills=tape['fills'];fee=du.u.COST[c]
    out=np.zeros((1300,4,6));prior=None
    for i,(t,submit,_,e,_) in enumerate(terms):
        if prior is None:prior=np.rint(tape['opened'][i]/bars[submit,:4,0]/lot)*lot
        subs=fills[slice(*np.searchsorted(fills[:,0],[t,e]))]
        delta=np.zeros((e-t,4));pay=np.zeros(4);fees=pay.copy()
        for tt,leg,amt,px in subs:
            h=int(leg);delta[int(tt)-t,h]+=amt
            pay[h]+=amt*px;fees[h]+=abs(amt)*px*fee
            out[i,h,1 if amt>0 else 2]+=abs(amt)*px
        pos=np.rint((prior+np.cumsum(delta,axis=0))/lot)*lot
        np.testing.assert_allclose(pos[-1],tape['holdings'][e],rtol=0.,atol=1.e-8)
        obs=bars[t-1,:4,3]if t else bars[t,:4,0]
        gross=pos[-1]*bars[e-1,:4,3]-prior*obs-pay
        funding=(pos*funds[t:e,:4]).sum(0)
        out[i,:,0]=gross-fees-funding;out[i,:,3]=fees;out[i,:,4]=funding;out[i,:,5]=gross
        prior=pos[-1].copy()
    np.testing.assert_allclose(out[:,:,0].sum(1),x['rows'][cut:,0]*S,atol=1.e-5,rtol=1.e-10)
    return out
def detail(c,k):
    old=intra.capture;times=[]
    def hook(y):
        ret=old(y);times.append(ret)
        return ret
    with patch.object(intra,'capture',hook):
        x,_=sim(c,k)
    ref=raw(c,k)
    for q in ('nav','cal','core','goal','order','rows'):np.testing.assert_allclose(x[q],ref[q],atol=1.e-9,rtol=1.e-10)
    assert times
    return compute(c,x,times[-1])
def worker(job0):
    c,k=job0;data=detail(c,k)if k in variants else load(priorC.attrC/(c+'-'+k+'.npz'))['data']
    z.store(attrC/(c+'-'+k+'.npz'),data=data)
    print(k,c,round(data[:,0,0].sum(),2),flush=True)
def run():
    if sealed(attrC):return
    assert all(sealed(q)for q in stages)
    freeze(attrC,[planC,*stages,priorC.attrC],dict(scope='原倍率逐笔重演，逐日核对BTC和成分币扣费及资金费后损益之和等于组合加密净额，净现金差按四币、半导体和第三仓分列。只用于归因。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUH_N','3')))as pool:list(pool.map(worker,[(c,k)for k in subjects for c in costs]))
        rr=[];details=[];totals=[]
        for c in costs:
            paths={k:raw(c,k)for k in subjects}
            pnl={k:load(attrC/(c+'-'+k+'.npz'))['data']for k in subjects}
            for k in subjects:
                x=paths[k]
                np.testing.assert_allclose(pnl[k][:,:,0].sum(1),x['rows'][cut:,:3][:,0]*S,atol=1.e-5,rtol=1.e-10)
                for ph in ('actual','dual','post','late','native94'):
                    l,h=phases[ph];s=slice(l-cut,h-cut)
                    for g in (B,T,G):
                        delta=(pnl[k][s,:,0]-pnl[g][s,:,0]).sum(0)
                        semi,third=(x['rows'][l:h,1:3]-paths[g]['rows'][l:h,1:3]).sum(0)*S
                        total=sum(delta)+semi+third
                        assert abs(total-(x['rows'][l:h,:3]-paths[g]['rows'][l:h,:3]).sum()*S)<1.e-4
                        rr.append(dict(cost=c,key=k,phase=ph,ref=g,btc=delta[0],eth=delta[1],sol=delta[2],hype=delta[3],semi=semi,third=third,net=total,base=paths[g]['nav'][h]/paths[g]['nav'][l],own=x['nav'][h]/x['nav'][l]))
                    if k not in variants:continue
                    f=x['mixture'][s];b,d,w,proposal,goal=[f[:,:,u]for u in range(5)]
                    goal=goal*x['overlay'][s,11,None]*x['restriction'][s,14,None]
                    days=lambda t:int(t.any(1).sum())
                    totals.append(dict(key=k,cost=c,phase=ph,plus=days(goal>b+1.e-10),minus=days(goal<b-1.e-10),both=days((w>b+1.e-10)&(d>b+1.e-10)),conflict=days((w>b+1.e-10)&(d<b-1.e-10)),down=days((w<b-1.e-10)&(d<b-1.e-10)),change=days(abs(goal-w)>1.e-10),massDiff=(goal-w).sum(1).mean(),maxError=abs((goal-w).sum(1)).max(),avgGross=goal.sum(1).mean(),actual=x['core'][s,1:4].sum(1).mean(),fees=pnl[k][s,:,3].sum(),funding=pnl[k][s,:,4].sum()))
                    if k=='225GT':assert abs((goal-f[:,:,12]).sum(1)).max()<1.e-9
                if k in variants:
                    for i,row in enumerate(x['mixture']):
                        for b0,label in enumerate(('ETH','SOL','HYPE')):
                            a0=row[b0]
                            if i<982 and b0==2:continue
                            details.append(dict(key=k,cost=c,day=dates[cut+i],asset=label,base=a0[0],D=a0[1],W=a0[2],proposal=a0[3],mother=a0[4],unrestricted=a0[4]*x['overlay'][i,11],request=a0[4]*x['overlay'][i,11]*x['restriction'][i,14],adjustment=a0[5],held=a0[6],pnl=a0[7],pending=a0[8],priorEligible=a0[9],G=a0[10],ideal=a0[11],middle=a0[12],repair=a0[13],fade=a0[14],second=a0[15],approved=x['goal'][i,b0+1],closing=x['core'][i,b0+1],net=pnl[k][i,b0+1,0]))
        csvout(attrC,'cash',rr);csvout(attrC,'details',details);csvout(attrC,'totals',totals);end(attrC,refs=[B,T,G])
    except Exception:fail(attrC);raise
if __name__=='__main__':run()