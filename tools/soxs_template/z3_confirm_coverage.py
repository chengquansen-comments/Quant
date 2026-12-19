"""Verify native conditional release coverage against the frozen expiry book."""
from . import z3_confirm as study
from .z3_confirm import prev,expiry,inp,g,p,read_json,x,s,TABLE,SH
import numpy as np


def run():
    panel=read_json(inp.PANEL)
    dates=panel['dates']
    clocks=x.PH.F.schedule(dates[0],dates[-1])
    tail=[prev.long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
    minutes=prev.native_inputs(panel,read_json(prev.MAN),clocks,tail)
    old=read_json(s.OLD)
    ext=read_json(s.TAIL)['scenario']
    frozen=read_json(expiry.RUN/'results.json')['results']
    original=prev.fraction
    try:
        for c,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,c,old[c],ext[c],1)
            w=p.replay(b,ctx,TABLE,study.SEED,study.STD)[1][-95:]
            for lag in (1,2):
                pressure=[]
                def observe(h,add,red,case,eq):
                    pressure.append(g.stress((h+add)[None],g.SEVERE,eq,TABLE)[0])
                    return original(h,add,red,case,eq)
                prev.fraction=observe
                a=expiry.native(minutes,w,(20,.7),c,lag)
                assert a['blocked']==0 and len(pressure)==94
                assert abs(frozen[c][study.STD][str(lag)]['total']-a['total'])<1e-12
                print(c,lag,max(pressure),a['total'])
    finally:
        prev.fraction=original


if __name__=='__main__':
    run()

