"""Post-hoc causal checks for the two notable holiday clusters and the 75% rules."""
from . import z3_holiday as h
from .z3_holiday import inp,p,d,x,g,z,src,q,BASE,OLD,HIGH,TR,REFS,SEED,read_json,catalog_lock,gate,cal,CASES,policy
from pathlib import Path
import numpy as np
RUN=inp.ROOT/'z3-holiday-check_20261219'
KEYS=[k for k,v in CASES.items() if v[1]==.75]


def run():
    parent=h.folder('expanded')
    proto=h.protocol('expanded')
    proto.update(strategy_id='z3-holiday-check',variants={k:CASES[k] for k in KEYS},
                 scoring='扩展窗事后归因：仅周末、仅工作日休市、仅核对原目标、分别及联合撤销两个关键休市段。完整重新递推，不参与选优。')
    proto['data_visibility'].update(parent=z.pool.shared.old.verified(parent),check=x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        source=read_json(src.TARGETS/'ledger.json')
        info=read_json(h.INPUT/'ledger.json')
        signals=read_json(src.align.SIGNAL)
        sl,dates,data=cal.calendar('expanded',source)
        orig=read_json(parent/'ledger.json')['paths']
        out={};history={}
        rows=['# 75% 休市机制的路径归因 v0.1.0','','|策略|成本|模式|相对51终值|逐日回撤|周末信号成交U|工作日休市信号成交U|','|---|---|---|---:|---:|---:|---:|']
        for cost,t in source['paths'].items():
            out[cost]={};history[cost]={}
            params=[np.asarray(info['paths'][cost][k])[sl] for k in ('coeff','hedge','vol')]
            w=np.array(t[HIGH]['target'])[sl]
            semi=np.array(t[HIGH]['semi'])[sl][:-1]
            base=orig[cost][HIGH]['nav'][-1]
            for k in KEYS:
                out[cost][k]={};history[cost][k]={}
                for label in ('both','weekend','holiday','repost','2024-08-02','2025-01-17','omit2'):
                    selection=label if label in ('weekend','holiday','repost') else 'both'
                    rule=policy(*CASES[k],*params,signals[cost],selector=selection)
                    def apply(i,*args):
                        if dates[i]==label or (label=='omit2' and dates[i] in ('2024-08-02','2025-01-17')):return None
                        return rule(i,*args)
                    a,b=cal.replay(data,dates,w,semi,x.Z1.FEES[cost],k,apply)
                    if label=='both':np.testing.assert_allclose(b['nav'],orig[cost][k]['nav'],rtol=1e-11)
                    a['relative']=b['nav'][-1]/base-1
                    out[cost][k][label]=a;history[cost][k][label]=b['nav']
                    rows.append(f"|{k}|{cost}|{label}|{a['relative']:+.2%}|{a['calendar_dd']:.2%}|{a['weekend']['filled']:.0f}|{a['holiday']['filled']:.0f}|")
        d.save(RUN,proto,dict(results=out),dict(dates=dates,paths=history),rows)


if __name__=='__main__':run()

