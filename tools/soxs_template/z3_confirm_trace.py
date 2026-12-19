"""Reconcile the April overlap against the archived return stream."""
from . import z3_confirm as s
import numpy as np


def run():
    panel=s.read_json(s.inp.PANEL)
    dates=panel['dates']
    ratio=np.asarray(panel['ratio'])
    old=s.read_json(s.s.OLD)
    tail=s.read_json(s.s.TAIL)['scenario']
    evidence=s.read_json(s.RUN/'ledger.json')
    for c,b in s.read_json(s.s.RUN/'ledger.json').items():
        ctx=s.g.reconstruct(b,c,old[c],tail[c],1)
        ref=s.p.replay(b,ctx,s.TABLE,s.SEED,s.STD)[:2]
        for name in (s.OLD,'Z3.22-p85@0.1.0'):
            v=s.simulate(ref,ratio,s.x.Z1.FEES[c],s.NAMES[name],'delay_stuck',{})
            np.testing.assert_allclose(v[0],evidence['paths'][c][name]['delay_stuck'])
            i=dates.index('2024-04-19')
            before=ref[0][i]/ref[0][i-1]+(v[1][i-1]-ref[1][i-1])@(ratio[i-1]-1)
            held=v[1][i-1]*ratio[i-1]/before
            print(c,name,dates[i],held.round(3),'peak',v[2][i].round(3),'end',v[1][i].round(3))
            print('target',ref[1][i-1].round(3),'preexisting pressure',s.g.stress(held[None],s.SH['severe110'],s.SEED,s.TABLE))
            print('unpriced V7 exits',[(dates[j],s.g.SYMS[a]) for j,a in panel['missing'] if '2024-02'<dates[j]<'2024-04-20'])


if __name__=='__main__':
    run()

