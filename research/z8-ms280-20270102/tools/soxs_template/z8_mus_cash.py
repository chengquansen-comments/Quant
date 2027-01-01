"""Paired net-leg attribution and trading feedback after withdrawing the BTC replacement."""
from .z8_mus_validation import *
from .z8_mus_run_r3 import setup,ok
from . import z8_mur_cash as ledger
from unittest.mock import patch
from concurrent.futures import ProcessPoolExecutor
from tools.quant_research_slots import reserve
from contextlib import nullcontext
import time
C=HOME/'05-leg'
def cash(job):
    c,k,ref,n,off=job
    scale,cap,btc,amp=models[k]
    if n:
        f=file(C,c,k,'remove'+str(n))
        if not f.exists():
            x,_=b.simulate(c,scale,cap,btc,amp=amp,off=off)
            z.store(f,nav=x['nav'],cal=x['cal'],goals=x['goal'],rows=x['rows'])
        out=get(f);r=normal(c,ref,'raw')
        return dict(cost=c,key=k,ref=ref,n=n,off=off,relative=growth0(out,r),cmDelta=calmar(out['nav'],cut,N)-calmar(r['nav'],cut,N))
    f=file(C,c,k,'cash')
    if not f.exists():
        old=ledger.intra.capture;events=[]
        def capture(y):
            ans=old(y);events.append(ans);return ans
        with patch.object(ledger.intra,'capture',capture):
            x,_=b.simulate(c,scale,cap,btc,minute=True,amp=amp)
        refx=normal(c,k,'raw')
        for q in ('nav','cal','core','goal','rows','order'):
            np.testing.assert_allclose(x[q],refx[q],atol=1.e-9,rtol=1.e-10)
        assert len(events)==1
        z.store(f,data=ledger.compute(c,x,events[0]))
    return None
def growth0(x,y):return x['nav'][-1]/x['nav'][cut]*y['nav'][cut]/y['nav'][-1]-1
def run():
    if (C/'results.json').exists():return seal(C)
    seal(D)
    pairs=[(B,F),(J,L)]
    jobs=[];raw={(c,k):normal(c,k,'raw')for c in costs for k in primary}
    for c in costs:
        for k in (B,L,J):jobs.append((c,k,F,0,[]))
        for k,ref in pairs:
            d=np.diff(np.log(raw[c,k]['nav']/raw[c,ref]['nav']))
            plus=sorted([(l,h)for l,h in breaks if l>=cut and d[l:h].sum()>1.e-10],key=lambda a:-d[a[0]:a[1]].sum())
            for n in [1,3]:
                if len(plus)>=n:jobs.append((c,k,ref,n,[(l-cut,h-cut)for l,h in plus[:n]]))
    freeze(C,[D,b.attrC],dict(target='补充归因，原始倍率逐币扣费及资金费。独立BTC与同杠杆对照，按正贡献段切回对应原轮换，只改该段BTC需求。重走审批、实际成交和反馈。不重排候选。',jobs=jobs))
    checks=[];pnl=[];costdetail=[]
    try:
        with reserve(maximum=5,startup_mib=1100,per_process_mib=695)as slots:
            n=slots['processes']-1
            if n==0:setup()
            with (ProcessPoolExecutor(max_workers=n,initializer=setup) if n else nullcontext(None))as pool:
                while jobs:
                    while not ok():time.sleep(5)
                    batch=jobs[:max(n,1)];jobs=jobs[len(batch):]
                    for row in (pool.map(cash,batch) if pool else map(cash,batch)):
                        if row is not None:checks.append(row)
                    print('cash remaining',len(jobs),flush=True)
        for c in costs:
            cash0={k:get(file(C,c,k,'cash') if k!=F else b.attrC/(c+'-'+k+'.npz'))['data']for k in primary}
            for k in primary:
                np.testing.assert_allclose(cash0[k][:,:,0].sum(1),raw[c,k]['rows'][cut:,0]*S,rtol=1.e-10,atol=1.e-5)
                for ph in ['actual','dual','post','late']:
                    l,h=phases[ph];ix=slice(l-cut,h-cut)
                    for leg,name in enumerate(['BTC','ETH','SOL','HYPE']):
                        net,buy,sell,fee,fund,gross=cash0[k][ix,leg,:].sum(0)
                        costdetail.append(dict(key=k,cost=c,phase=ph,leg=name,net=net,buy=buy,sell=sell,fee=fee,funding=fund,gross=gross))
                    for ref in ([F,L,B] if k==J else [F]):
                        btc,eth,sol,hype=(cash0[k][ix,:,0]-cash0[ref][ix,:,0]).sum(0)
                        semi,third=(raw[c,k]['rows'][l:h,1:3]-raw[c,ref]['rows'][l:h,1:3]).sum(0)*S
                        net=btc+eth+sol+hype+semi+third
                        pnl.append(dict(key=k,ref=ref,cost=c,phase=ph,btc=btc,eth=eth,sol=sol,hype=hype,semi=semi,third=third,net=net))
        csvout(C,'contributions',pnl);csvout(C,'leg',costdetail);csvout(C,'withdraw',checks)
        finish(C,replays=len(checks))
    except Exception:fail(C);raise
if __name__=='__main__':run()
