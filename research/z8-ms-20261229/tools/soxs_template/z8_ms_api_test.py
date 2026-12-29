"""Daily interface parity on both warm-up lengths, including prefix effects."""
from .z8_ms_study import *
from . import z8_ms_daily as daily

def test():
    q=read_json(j.v.M/'raw.json')
    bars0=q['daily']|{j.a.H:q['hype']}
    tape=[r for r in q['tape']if r[0]<=dates[-1]]
    bars=[[r for r in bars0[k]if r[0]<=dates[-1]]for k in j.t.assets]
    floors=read_json(j.v.M/'floor.json')
    for k in daily.MODES:
        for extended in (False,True):
            ds,op=h.clocks(extended)
            x=dict(daily.targets(tape,floors,ds,bars,op,k))
            original=generate(k[2:],extended)
            np.testing.assert_array_equal(np.stack(list(x.values())),np.stack(list(original.values())))
            assert list(x)==list(original)
            print(k,extended,len(x))
    for c in COST:
        np.testing.assert_array_equal(daily.v7_retention(h.market(c)['x'][:,0]),1.-h.security(c,'07-47')[1])
if __name__=='__main__':test()
