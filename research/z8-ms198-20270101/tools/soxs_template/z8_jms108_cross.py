"""Paired old-account and same-host comparison with JMS103. No selection uses it."""
from .z8_jms108_test import *
from . import z8_mx_engine as mx
Y=home/'03b-legacy'
MX=R/'z8-mx01-20_20261229/03-replay-r1'
@lru_cache(2)
def legacy(c):
    x=load(MX/f'joint-{c}-01.npz')
    orig=load(JP/f'{c}-normal-relClip.npz')
    np.testing.assert_allclose(x['nav'][cut:]/x['nav'][cut],orig['nav']/S,rtol=1.e-10)
    row=next(r for r in table(JA,'metrics') if r['phase']=='primary'and r['cost']==c and r['key']==J)
    v=a.metric(x,x,0,N)
    for item in ['cagr','calmar','turn','multiple','dd']:assert abs(float(row[item])-v[item])<1.e-8
    return x
def oldscaled(c,s):
    y=mx.post(c,'01',scale=s)
    g=legacy(c)
    nav=np.r_[g['nav'][:cut],g['nav'][cut]*y['nav']/S]
    cal=np.r_[g['cal'][:days[cut]],g['nav'][cut]*y['cal']/S]
    np.testing.assert_allclose(nav,cal[days],rtol=1.e-10)
    return dict(nav=nav,cal=cal,turn=np.r_[g['turn'][:cut],y['book'][:,10]],rows=np.r_[g['rows'][:cut],np.c_[a.a.m.money(y),y['book'][:,[8,6,7,5,4]]]/S])
def cost_pair(c):
    jj=legacy(c);record=[]
    for k in [B,C,*lockinfo()['reps']]:
        b=mainpath(c,k)
        ref=jj
        for style in ['raw','risk']:
            high=k if a.vol(b)>=a.vol(ref)else J
            target=min(a.vol(b),a.vol(ref))
            s=1.075;gap=max(a.vol(b),a.vol(ref))/target-1
            trace=[[s,gap]];best=(gap,s,None)
            if style=='risk':
                for j in range(4):
                    if best[0]<=.005:break
                    slope=(1.+gap)/s
                    if j:
                        s0,g0=trace[-2];slope=float(np.clip((gap-g0)/(s-s0),.15,2.))
                    s=float(np.clip(s-gap/slope,.8,1.075))
                    if min(abs(s-w[0])for w in trace)<1e-9:break
                    x=oldscaled(c,s) if high==J else replay(c,pack(c)[k],scale=s,minute=False)[0]
                    gap=a.vol(x)/target-1
                    trace.append([s,gap])
                    if abs(gap)<best[0]:best=abs(gap),s,x
            err,chosen,new=best
            if new is not None:store(Y,c,k,new,None)
            x=new if new is not None and high==k else b
            y=new if new is not None and high==J else ref
            for ph,(l,r)in segments.items():
                other=a.metric(y,y,l,r)
                record.append(dict(key=k,cost=c,model=style,phase=ph,high=high,alpha=chosen,error=err,trace=str(trace),
                     refCM=other['calmar'],refYear=other['cagr'],refDD=other['dd'],refTurn=other['turn'],drift=a.vol(x,l,r)/a.vol(y,l,r)-1,**a.metric(x,y,l,r)))
        print('vs103',c,k,round(chosen,6),round(err,6),flush=True)
    return record
def run():
    if (Y/'results.json').exists():return check(Y)
    for p in [P,V]:check(p)
    freeze(Y,'legacy',[MX,JP,JA,P,V],dict(method='补充配对，不参加重选。分别将两种训练代表、正式母版、103信号置于185EM与原103三仓对比。只降训练期波动率较高侧，最多四步，配平误差0.5%，保持109期历史接缝。旧103按MX01同值归档和原103双核对。'),__file__)
    rows=[]
    for c in costs:rows.extend(cost_pair(c))
    csvout(Y,'paired',rows);done(Y,active=lockinfo()['reps'])
if __name__=='__main__':
    try:run()
    except Exception:fail(Y);raise
