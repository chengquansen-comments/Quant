"""Additional decomposition of the locked reallocation. No new selection."""
from .z8_jms108_test import *
Z=home/'03c-decompose'
def run():
    if (Z/'results.json').exists():return check(Z)
    for q in [I,P,V]:check(q)
    key=lockinfo()['reps'][0];assert key.startswith('F')
    name='Z8.JMS108-cash-'+key+'@1.0.0'
    a.a.m.d.locally(freeze,ids=ids|{'cash-'+key:name})(Z,'cash',[I,P,V],dict(method='开发锁定后补充归因。只在锁定固定方案移出ALT的同等金额改为留现，维持原生BTC。分解减ALT和配BTC。该路径不参与参数入选，收益标明事后机制反证。',key=key),__file__)
    result=[]
    for c in costs:
        w=pack(c)[key].copy();w[:,0]=pack(c)[B][:,0]
        np.testing.assert_allclose((pack(c)[B]-w).sum(1),pack(c)[key][:,0]-w[:,0],atol=1e-12)
        x=ensure(Z,c,'cash',w,minute=False)[0]
        b=host(c);y=mainpath(c,key)
        for ph,(l,h)in segments.items():
            a0=a.metric(x,b,l,h);a1=a.metric(y,x,l,h);a2=a.metric(y,b,l,h)
            assert abs((1+a0['relative'])*(1+a1['relative'])-1-a2['relative'])<1e-9
            result.append(dict(phase=ph,key=key,cost=c,version=name,deRisk=a0['relative'],bitcoin=a1['relative'],total=a2['relative'],
                  cashCM=a0['calmar'],cashDD=a0['dd'],cashCAGR=a0['cagr'],cashTurn=a0['turn'],btcCM=a1['calmar'],btcDD=a1['dd']))
        print(c,key,result[-len(segments)],flush=True)
    csvout(Z,'decomposition',result);done(Z,comparison=name)
if __name__=='__main__':
    try:run()
    except Exception:fail(Z);raise
