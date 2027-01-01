"""Constant formal volatility, separate by cost. Selection on unscaled annual returns and daily drawdown."""
from .z8_mug_book import *
from .z8_mug_parity import parityC
def calibration(job):
    c,k=job;goal=targetVol(c)
    x=raw(c,k);m=raw(c,k,True)
    if k in (B,G):
        old=priorC.fitC
        v=one(table(old,'fit'),key=k,cost=c)
        assert abs(float(v['goal'])-goal)<1.e-12
        if float(v['scale'])!=1.075:
            y,n=[load(fp(old,c,k,s)) for s in ('normal','normal-mm')]
            assert abs(vol(y,cut)-float(v['risk_vol']))<1.e-12
            storex(fitC,c,k,y,n)
        return {s:val if s in ('key','cost','steps')else float(val)for s,val in v.items()}
    trace=[(1.075,vol(x,cut)/goal-1.)]
    if k==T:assert abs(trace[0][1])<=.0024
    best=(abs(trace[0][1]),1.075,x,m)
    for _ in range(6):
        if best[0]<=.0024:break
        level,err=trace[-1];slope=.55*(1.+err)/level
        if len(trace)>1:
            u,g=trace[-2];slope=float(np.clip((err-g)/(level-u),.15,2.))
        next0=float(np.clip(level-err/slope,.8,1.25))
        if min(abs(next0-s0)for s0,_ in trace)<1.e-9:break
        y,n=sim(c,k,next0);gap=vol(y,cut)/goal-1.
        trace.append((next0,gap))
        if abs(gap)<best[0]:best=abs(gap),next0,y,n
    _,level,y,n=best
    if level!=1.075:storex(fitC,c,k,y,n)
    r0=evaluate(c,k,x,m);r1=evaluate(c,k,y,n)
    print('fit',k,c,round(level,6),round(r1['vol']/goal-1.,6),flush=True)
    return dict(key=k,cost=c,goal=goal,scale=level,steps=json.dumps(trace),gap=r1['vol']/goal-1.,match=int(best[0]<=.005),**{prefix+j:v for prefix,q in [('raw_',r0),('risk_',r1)]for j,v in q.items()if j not in ('key','cost')})
def rank(k,rows):
    rr=pick(rows,key=k)
    diffs=[(q['raw_cagr']-v['raw_cagr'],v['raw_dd']-q['raw_dd'])for q in rr for g in (B,T,G)for v in [one(rows,key=g,cost=q['cost'])]]
    return (-sum(t['raw_over']+t['risk_over']for t in rr),min(t['match']for t in rr),sum(a>=0 and d>=0 for a,d in diffs),min(a for a,_ in diffs),min(d for _,d in diffs),min(t['raw_cm']for t in rr),min(t['risk_cm']for t in rr))
def run():
    if sealed(fitC):return
    assert all(sealed(p)for p in [*stages,parityC])
    assert priorC.sealed(priorC.fitC)
    freeze(fitC,[planC,*stages,parityC,priorC.fitC],dict(official=ids[B],goal={c:targetVol(c)for c in costs},limit=[.8,1.25],tolerance=.005,stop=.0024,steps=6,rule='只调加密倍率，固定半导体倍率1.075，固定正式原倍率开发净收益年化波动。按预定原倍率年化和回撤排序，不论是否赢过正式版，融合与精简各锁定一项深入反证。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUG_N','5')))as pool:rows=list(pool.map(calibration,[(c,k)for k in subjects for c in costs]))
        leaders=[max(g,key=lambda k:rank(k,rows))for g in (variants[:4],variants[4:])]
        csvout(fitC,'fit',rows);csvout(fitC,'rank',[dict(key=k,parent=parent(k),rank=str(rank(k,rows)))for k in subjects])
        end(fitC,leaders=leaders,formalIncluded=max([*variants,B],key=lambda k:rank(k,rows)))
    except Exception:fail(fitC);raise
def leadersC():return read(fitC/'results.json')['results']['leaders']
@lru_cache(None)
def scale(c,k,mode):return 1.075 if mode=='raw'else float(one(table(fitC,'fit'),cost=c,key=k)['scale'])
def book(c,k,mode='risk',mm=False):return raw(c,k,mm) if scale(c,k,mode)==1.075 else load(fp(fitC,c,k,'normal-mm' if mm else 'normal'))
if __name__=='__main__':run()