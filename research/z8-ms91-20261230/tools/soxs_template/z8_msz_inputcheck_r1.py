"""Check the minimal BTC and feature construction upstream of the MS69 signal table."""
from .z8_msz_design import *
from .z8_msz_parity_r2 import P
from . import z8_msz_daily as daily
from .z8_jms93_cycle import regimes as oldcycle
F=H/'06-input'
def run():
    valid(I);valid(P)
    lock(F,'MS69-input',[I,P,levels.D,j.v.M],dict(note='对照已封存的MS69日级信号，另核对以一个市场状态代替牛市和深坑保护记忆，减少未用的5/20期上行波动和三档偏度。只验证同一输出，不计独立试验。',random=6910),names)
    q=read_json(j.v.M/'raw.json');floors=read_json(j.v.M/'floor.json')
    tape=[v for v in q['tape']if v[0]<=dates[-1]]
    bars=q['daily']|{j.a.H:q['hype']}
    members=[[r for r in bars[k]if r[0]<=dates[-1]]for k in j.t.assets]
    ds,opens=h.clocks(False)
    state,btc,feed=daily.inputs(tape,floors,members)
    assert state==oldcycle(tape,floors,dict(sma=True))
    out=[]
    for tag in ('02','03B','04B','05B'):
        result=np.stack([v for _,v in coins.decisions(ds,state,btc,feed,opens,**levels.args(tag))])
        np.testing.assert_array_equal(result,np.stack(list(levels.generate(tag).values())))
        out.append(dict(key=tag,n=len(result),states=len(state),maxError=0))
    rng=np.random.default_rng(6910)
    for vol in [0.,.01,.06,.15]:
        prices=np.exp(np.cumsum(rng.normal(0.,vol,5200)))
        sim=[(str(i),0,p)for i,p in enumerate(prices)]
        support={t:p*1.1 for t,_,p in sim if rng.random()<.18}
        assert daily.regimes(sim,support)==oldcycle(sim,support,dict(sma=True))
    tab(F/'check.csv',out);done(F,raw=len(state),synthetic=4*(5200-349))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(F,e);raise
