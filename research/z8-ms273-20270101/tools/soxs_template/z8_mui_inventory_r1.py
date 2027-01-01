"""Audit the largest observed delayed buy-first stress, retaining all original positions."""
from .z8_mui_fit import *
from .z8_mui_pressure_r1 import sim,pressC
from . import z8_msupr_intraday as intraday
detailC=home/'18-inventory'
def solve(task):
    from .z8_wx06_water import du
    from .z8_msu_plan import guard
    import datetime
    c,k=task
    copied=[];old=intraday.capture
    def observe(y):
        data=old(y);copied.append(data);return data
    with patch.object(intraday,'capture',observe):x,m=sim(c,k,sc='single',minute=True)
    a0=load(fp(pressC,c,k,'single-raw'))
    for field in ('nav','cal','rows','goal','core','order'):np.testing.assert_allclose(x[field],a0[field],atol=1.e-8,rtol=1.e-10)
    daily=m['peak_buy_first']
    np.testing.assert_allclose(daily,a0['parts'][:,2],atol=1.e-9)
    i=int(daily.argmax())
    assert i>0
    bars,_,terms,_,lot,_,_,_,origin=du.market
    t,submit,_,e,_=terms[i]
    tape=copied[-1];lot=np.asarray(lot[:4])
    prior=tape['holdings'][t];fills=tape['fills']
    basis=bars[t:e,:4,3];adds=np.zeros_like(basis);sells=np.zeros_like(basis)
    for stamp,leg,amount,px in fills[slice(*np.searchsorted(fills[:,0],[t,e]))]:
        if amount>0.:adds[int(stamp)-t,int(leg)]+=amount
        else:sells[int(stamp)-t,int(leg)]-=amount
    cum=adds.cumsum(0);exit0=sells.cumsum(0);held=np.rint((prior+cum-exit0)/lot)*lot
    np.testing.assert_allclose(held[-1],tape['holdings'][e],atol=1.e-8)
    v=x['goal'][i,4:];debt=x['decision'][i,22]
    def pressure(q):
        return guard.pressures(np.column_stack((q*basis/S,np.broadcast_to(v,(len(held),3)))),debt,1.3,.45,.15)
    stressed=pressure(prior+cum);j0=int(stressed.argmax())
    assert abs(float(stressed[j0])-daily[i])<1.e-8
    actual=pressure(held);noEntry=pressure(prior)
    def value(q):return float(np.sum(q*basis[j0]))
    res=dict(key=k,cost=c,date=dates[i+cut],end=dates[i+cut+1],stamp=int(origin+(t+j0+1)*60000),openingAtPeak=value(prior),buysAtPeak=value(cum[j0]),salesAtPeak=value(exit0[j0]),actualAtPeak=value(held[j0]),preStress=noEntry[j0],addStress=stressed[j0]-noEntry[j0],stress=stressed[j0],withSales=actual[j0],equityPeak=a0['parts'][i,0],pendingPeak=a0['parts'][i,1],tiePeak=a0['parts'][i,3],semi=abs(v).sum(),third=debt,discount=x['stockTest'][i,:,23].sum()if k in variants else 0.,originSOL=prior[2]*basis[j0,2])
    print(res['key'],res['cost'],res['date'],res['preStress'],res['stress'],flush=True)
    return res
def run():
    if sealed(detailC):return
    assert sealed(fitC)
    deps={fp(pressC,c,k,'single-raw').name:digest(fp(pressC,c,k,'single-raw'))for k in (G,'242F','243J','244L')for c in costs}
    freeze(detailC,[fitC,planC],dict(scope='事后诊断。原倍率延迟一期买入先成峰值，保持同一时刻标记价、当期半导体目标及第三仓义务不变，拆开场数量、买入量与卖出量。固定执行本金。核对原始分钟峰值，未改变策略。',scenarios=deps))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUI_N','3')))as pool:rows=list(pool.map(solve,[(c,k)for k in (G,'242F','243J','244L')for c in costs]))
        csvout(detailC,'inventory',rows);end(detailC,diagnostic=True)
    except Exception:fail(detailC);raise
if __name__=='__main__':run()