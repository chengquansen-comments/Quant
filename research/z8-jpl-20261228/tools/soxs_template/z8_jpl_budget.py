"""JPL18+: freeze normal-state reduced inputs with the same upstream bridge."""
from .z8_jpl_study_r2 import *
from . import z8_jmn_select as normal
N=folder('budget')
pathsC={'five': ['noRelative','noBreak'],'relOnly':['noBreak'],'volOnly':['noRelative'],'rebuild':[]}
def gen():
    seal(N,'budget',{f'JPL-C-{k}':v for k,v in pathsC.items()},dict(reason='验证JMS19重算后，以价格突破/中线持有/背离冷却/共同止险/BTC相对分位构成五项，分开检验两种单币约束。只作删项诊断。组合强平限制、币种周期、非正常档、HYPE和原上游保护保留。',source={str(f.relative_to(R)):verify(f)for f in [normal.O,normal.A,normal.G,normal.I]},fixed=normal.baseflags,active=[5,6,6,7]))
    data0=normal.data0()[0]
    for k,flags in pathsC.items():
        z=normal.kr.normal(data0,normal.baseflags+flags)
        plan=normal.paths(z)[1]
        for c in cost:
            w=normal.make(c,'directM',z,plan)
            if k=='rebuild':np.testing.assert_allclose(w[:,:4],coins(c,'dualM'),atol=1e-10,rtol=0)
            store(N/f'{c}-{k}.npz',w=w[:,:4]);print(k,c,flush=True)
    finish(N,dict(orders=False,forward=0));print(verified(N))
if __name__=='__main__':gen()

