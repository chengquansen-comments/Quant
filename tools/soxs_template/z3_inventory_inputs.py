"""Freeze common close mark and funding inputs for Z3 inventory diagnostics."""
import numpy as np
from . import z3_increment as p
from .backtest_catalog import read_json

s=p.z.pool.source
ROOT=p.g.ROOT
PANEL=ROOT/'z3-quantity-inputs_20261219'/'marks.json'


def run():
    b=read_json(s.RUN/'ledger.json')['main']
    dates=b['dates']
    clk=p.x.PH.F.schedule(dates[0],dates[-1])
    times=[clk[d][1] for d in dates]
    ctx=s.src.targets_and_prices(read_json(s.src.RUN/'hype_extension.json'))[0]['main']
    old=read_json(s.OLD)['main']['market']|read_json(s.TAIL)['scenario']['main']['market']
    prices=np.ones((len(dates),7))
    funding=[]
    missing=[]
    for j,a in enumerate(s.ASSETS):
        if j<4:
            rows={r[0]:r for u in (4,5) for r in ctx[u].get(a,[])}
            for i,t in enumerate(times):
                if t-3600000 in rows:
                    prices[i,j]=rows[t-3600000][5]
                else:
                    assert j==3 and not np.any(np.array(b['signed'][i])[:,j])
            funding.extend((t,j,r[6],r[7]) for t,r in rows.items() if r[6] and times[-95]<=t<times[-1])
        else:
            for i,d in enumerate(dates):
                q=old[d]['close_signed_quantity'][a]
                if q:
                    prices[i,j]=old[d]['close_signed_notional'][a]/q
                elif i:
                    prices[i,j]=prices[i-1,j]
                    if old[dates[i-1]]['close_signed_quantity'][a]:
                        missing.append([i,j])
    ratio=prices[1:]/prices[:-1]
    for j,a in enumerate(s.ASSETS):
        if j>=4:
            for i,d in enumerate(dates[:-1]):
                if not old[d]['close_signed_quantity'][a]:
                    ratio[i,j]=1.
        elif j==3:
            ratio[prices[:-1,j]==1.,j]=1.
        print(a,np.percentile(ratio[:,j],[0,100]))
    print('Missing exits',len(missing))
    assert np.min(prices)>0
    PANEL.parent.mkdir(exist_ok=True)
    p.jm8_v11.write_frozen(PANEL,dict(dates=dates,prices=prices.tolist(),ratio=ratio.tolist(),funding=sorted(funding),missing=missing))


if __name__=='__main__':
    run()

