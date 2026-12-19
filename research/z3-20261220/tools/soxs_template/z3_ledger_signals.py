"""Rebuild the protected daily crypto intentions. No fill-derived orders."""
from .z3_ledger import d,x,s,inp,read_json,p
import numpy as np
src=s.src
ROOT=inp.ROOT/'z3-ledger-signals_20261219'


def layer(marks,target,fee):
    old=units=1.
    idle=0.
    values={};mult={}
    for t,(px,gross) in sorted(marks.items()):
        capital=units*px
        if t in target and target[t]!=old:
            old=target[t]
            capital,idle,_,_=x.r.D.CLOCK.fund(capital,idle,old,gross,fee)
            units=capital/px
        mult[t]=capital/(capital+idle)
        values[t]=capital+idle,gross*mult[t]
    return values,mult


def run():
    ROOT.mkdir(exist_ok=True)
    ctx,plans,prices,_=src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
    snapshot=read_json(x.b.RUN/'ledger.json')
    anchor=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    days=x.r.days_between(x.r.FIRST,src.LAST)
    clocks=x.PH.F.schedule(min(snapshot['clocks']),src.LAST)
    basket,checks,levels=src.setup_week(prices,days)
    make=src.rebind(x.r.fixed_pair,LAST=src.LAST)
    result={}
    for cost in ('main','stress'):
        parent=plans[cost][x.PARENT]
        native=src.replay(ctx[cost],parent,x.BASE)
        raw=anchor[cost]|{'crypto_hour':native['hourly']}
        v7=read_json(src.RUN/'v7_extension.json')['books'][cost]
        pair=make(cost,raw,sorted(clocks),clocks,v7,prices,raw['v7_existing'])
        cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
        week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
        def at(t):return tuple(native['hourly'][(t-x.PH.CRYPTO_START)//x.PH.HOUR])
        marks={x.r.closes(day):at(x.r.closes(day)) for day in days}
        marks.update({t:at(t) if t>=x.PH.CRYPTO_START else raw['crypto'][day] for day,(_,t) in clocks.items()})
        first,a=layer(marks,cash,x.Z1.FEES[cost])
        second,b=layer(first,week,x.Z1.FEES[cost])
        check=read_json(src.RUN/'ledger.json')[cost][x.BASE]['crypto']
        np.testing.assert_allclose([second[x.r.closes(v['date'])] for v in check],[[v['equity'],v['gross']] for v in check],rtol=1e-10)
        goals=read_json(d.g.p.INPUT/f'{cost}.json')
        out=result[cost]={}
        for day,goal in goals.items():
            t=x.r.closes(day)
            out[day]=dict(mult=float(a[t]*b[t]),gross=float(second[t][1]),signal=[float(goal.get(n,0)*a[t]*b[t]) for n in s.CRYPTO])
        for day in ('2024-08-02','2025-08-21','2025-05-08'):
            print(cost,day,out[day],flush=True)
    p.jm8_v11.write_frozen(ROOT/'signal.json',result)


if __name__=='__main__':
    run()

