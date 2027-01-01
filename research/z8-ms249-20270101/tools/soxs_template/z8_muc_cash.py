"""Fill-by-fill attribution for the original 1.075 books. Include funding and both buy and sale charges."""
from .z8_muc_book_r2 import *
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
    c,k=job0;data=detail(c,k)
    z.store(attrC/(c+'-'+k+'.npz'),data=data)
    print(k,c,round(data[:,0,0].sum(),2),flush=True)
def run():
    if sealed(attrC):return
    assert all(sealed(q)for q in stages)
    freeze(attrC,[planC,*stages],dict(scope='原倍率逐笔重演，逐日核对BTC和成分币扣费及资金费后损益之和等于组合加密净额，母版净现金差按BTC、其余币、半导体、第三仓分列。只用于归因。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUC_N','3')))as pool:list(pool.map(worker,[(c,k)for k in subjects for c in costs]))
        rr=[];tracks=[]
        for c in costs:
            paths={k:raw(c,k)for k in subjects}
            values={k:load(attrC/(c+'-'+k+'.npz'))['data']for k in subjects}
            for k,x in paths.items():
                for ph in ('actual','dual','post','late','native94'):
                    l,h=phases[ph];sl=slice(l-cut,h-cut)
                    own=values[k][sl]
                    for g in dict.fromkeys([B,parent(k)]):
                        base=values[g][sl]
                        core=(x['rows'][l:h,1:3]-paths[g]['rows'][l:h,1:3]).sum(0)*S
                        coins=(own[:,:,0]-base[:,:,0]).sum(0)
                        net=sum(coins)+sum(core)
                        assert abs(net-(x['rows'][l:h,:3]-paths[g]['rows'][l:h,:3]).sum()*S)<1.e-4
                        rr.append(dict(key=k,cost=c,phase=ph,ref=g,btc=coins[0],alt=sum(coins[1:]),semi=core[0],third=core[1],net=net,btcPnl=own[:,0,0].sum(),btcBuy=own[:,0,1].sum(),btcSell=own[:,0,2].sum(),btcFees=own[:,0,3].sum(),btcFunding=own[:,0,4].sum(),btcGross=own[:,0,5].sum()))
                    if k not in variants:continue
                    f=x['btcUnit'][sl]
                    ix=np.where(f[:,0]>0)[0]
                    tracks.append(dict(cost=c,key=k,phase=ph,perm=len(ix),starts=sum(np.diff(np.r_[False,f[:,0]>0].astype(int))==1),orig=sum(f[:,6]>0),independent=sum((f[:,7]>0)&(f[:,6]==0)),overlap=sum((f[:,6]>0)&(f[:,7]>0)),applied=sum(f[:,19]>0),removed=sum((f[:,13]>0)&(f[:,19]<=1.e-10)),priority=sum(f[:,15]>1.e-10),approved=sum(x['goal'][sl,0]>1.e-10),held=sum(x['core'][sl,0]>1.e-10),avg=x['core'][sl,0].mean(),peak=x['core'][sl,0].max(),approval=x['goal'][sl,0].mean(),alt=x['core'][sl,1:4].sum(1).mean()))
        csvout(attrC,'cash',rr);csvout(attrC,'coverage',tracks);end(attrC,separate=True)
    except Exception:fail(attrC);raise
if __name__=='__main__':run()