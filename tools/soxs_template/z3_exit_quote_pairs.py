"""Price-only decomposition on the exact Z3.20 exit orders. No NAV extrapolation."""
import numpy as np
from . import z3_exit_quotes as q


def paired():
    q.z.pool.shared.old.verified(q.RUN)
    book=q.read_json(q.RUN/'ledger.json')
    meta=q.read_json(q.prev.MAN)
    assert q.x.Z1.digest(q.prev.TAPE)==meta['minute_tape_sha256']
    panel=q.read_json(q.inp.PANEL)
    dates=panel['dates']
    clocks=q.x.PH.F.schedule(dates[0],dates[-1])
    tail=[q.long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
    a0,_,terms,*_=q.prev.native_inputs(panel,meta,clocks,tail)
    tape=a0.transpose(1,0,2)
    filters=[meta['filters'][n] for n in book['symbols']]
    out={}
    for cost,t in book['paths'].items():
        share=.01 if cost=='main' else .005
        out[cost]={}
        for tag in ('normal','delay'):
            base=t[q.OLD][tag]
            lines=out[cost][tag]={}
            for k,(m,rate) in q.NAMES.items():
                if m not in (0,26,27) or k==q.BASE:continue
                total=amount=0.
                upgrades=0
                for i,j,red,qty,notional,left,value,count,mult,stages in base['orders']:
                    if not red:continue
                    a=tape[j]
                    anchor=notional/abs(qty)
                    lot=float(filters[j]['LOT_SIZE']['stepSize'])
                    tick=float(filters[j]['PRICE_FILTER']['tickSize'])
                    new_mult=1-rate*(min(1.,base['signal'][i]/.85) if m==27 else 1.)
                    remaining=abs(qty)
                    for n,(start,stop,prior) in enumerate(stages):
                        dep=.005 if n else terms[i][4][j]
                        limit=prior if not m else q.long.j.passive_price(anchor,a[start,0],qty>0,dep*new_mult,tick)
                        data=a[start+1:stop-1]
                        vol=np.where(data[:,1]<limit,data[:,4]-data[:,5],0.) if qty>0 else np.where(data[:,2]>limit,data[:,5],0.)
                        remaining=max(0.,remaining-np.floor(vol*share/lot).sum()*lot)
                    if not m:assert abs(remaining*anchor-left)<1e-5
                    total+=notional
                    amount+=notional-remaining*anchor
                    upgrades+=int(remaining*anchor<left-1e-5)
                lines[k]=(amount/total,upgrades)
    return out


if __name__=='__main__':
    print(paired())

