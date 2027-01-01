"""Constant formal volatility, separate by cost. Selection on unscaled annual returns and daily drawdown."""
from .z8_muq_book import *
parityC=home/'00-parity'
def calibration(job):
    c,k=job;goal=targetVol(c)
    x=raw(c,k);m=raw(c,k,True)
    if k in anchors:
        old=priorC.fitC
        v=one(table(old,'fit'),key=k,cost=c)
        assert abs(float(v['goal'])-goal)<1.e-12
        if float(v['scale'])!=1.075:
            y,n=[load(fp(old,c,k,s)) for s in ('normal','normal-mm')]
            assert abs(vol(y,cut)-float(v['risk_vol']))<1.e-12
            storex(fitC,c,k,y,n)
        return {s:val if s in ('key','cost','steps')else float(val)for s,val in v.items()}
    trace=[(1.075,vol(x,cut)/goal-1.)]
    best=(abs(trace[0][1]),1.075,x,m)
    # When the raw path exactly reproduces the training segment, repeat the parent's frozen calibration at its locked scale.
    if np.array_equal(x['nav'][cut:train+1],raw(c,G)['nav'][cut:train+1]):
        target=priorC.scale(c,G,'risk')
        aligned,ticks=sim(c,k,target);error=vol(aligned,cut)/goal-1.
        trace.append((target,error))
        if abs(error)<best[0]:best=(abs(error),target,aligned,ticks)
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
def retain(k,rows):
    def ok(q,b):
        return min(q[t+'_cagr']-b[t+'_cagr'] for t in ('raw','risk'))>=0. and max(q[t+'_dd']-b[t+'_dd']for t in ('raw','risk'))<=0. and not q['raw_over'] and not q['risk_over'] and q['match']
    return all(ok(one(rows,key=k,cost=c),one(rows,key=G,cost=c))for c in costs)
def rank(k,rows):
    rr=pick(rows,key=k)
    depth={A:1,U:2,X:3,V:4,Y:5}.get(k,0)
    return (retain(k,rows),depth,min(t['raw_cm']for t in rr),-max(sum(raw(c,k)['turn'][cut:train])for c in costs))
def run():
    if sealed(fitC):return
    assert all(sealed(p)for p in [*stages,parityC])
    assert priorC.sealed(priorC.fitC)
    freeze(fitC,[planC,*stages,parityC,priorC.fitC],dict(official=ids[B],goal={c:targetVol(c)for c in costs},limit=[.8,1.25],tolerance=.005,stop=.0024,steps=6,rule='只调加密倍率，固定半导体倍率1.075，固定正式原倍率开发净收益年化波动。按预定原倍率年化和回撤排序，不论是否赢过正式版，双成本原与配平年化不降、回撤不升。严格达标中优先进一步删减。开发净值相同只复算母版锁定倍率。'))
    try:
        rows=list(serial(calibration,[(c,k)for k in subjects for c in costs]))
        leaders=[max([G,*variants],key=lambda k:rank(k,rows))]
        csvout(fitC,'fit',rows);csvout(fitC,'rank',[dict(key=k,parent=parent(k),rank=str(rank(k,rows)))for k in subjects])
        end(fitC,leaders=leaders,formalIncluded=max(subjects,key=lambda k:rank(k,rows)))
    except Exception:fail(fitC);raise
def leadersC():return read(fitC/'results.json')['results']['leaders']
@lru_cache(None)
def scale(c,k,mode):return 1.075 if mode=='raw'else float(one(table(fitC,'fit'),cost=c,key=k)['scale'])
def book(c,k,mode='risk',mm=False):return raw(c,k,mm) if scale(c,k,mode)==1.075 else load(fp(fitC,c,k,'normal-mm' if mm else 'normal'))
if __name__=='__main__':run()
