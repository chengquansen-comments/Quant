"""Read only self checks from the published ledgers. No use of strategy functions."""
from pathlib import Path
from datetime import date
import numpy as np, pandas as pd
import json,hashlib,argparse
here=Path(__file__).resolve().parent
def main(root):
    source=here/'manifest.sha256.json'
    if source.is_file():
        for f,h in json.loads(source.read_text('utf8')).items():
            assert hashlib.sha256((here/f).read_bytes()).hexdigest()==h,f
    def read(k):return pd.read_csv(root/(k+'.csv'),float_precision='round_trip')
    nav=read('nav')
    l=pd.read_csv(root/'ledger.csv.gz',float_precision='round_trip')
    summary=read('screen').set_index('key')
    syms='SPY TLT IEF GLD DBC QQQ BIL'.split()
    n=len(nav)
    assert n==4654 and len(summary)==24
    goals=read('targets')
    orders=read('orders')
    px=pd.read_csv(here/'engine/data/etf_prices.csv',float_precision='round_trip')
    all_dates=px.date.tolist()
    dt=nav.date.values
    years=((date.fromisoformat(dt[-1])-date.fromisoformat(dt[0])).days+1)/365.2425
    c=px[['close_'+s for s in syms]].values
    r=c[1:]/c[:-1]-1
    orderdate=dict(zip(all_dates[:-1],all_dates[1:]))
    assert orders.signal.map(orderdate).equals(orders.execution)
    assert np.max(abs(orders[syms].abs().sum(axis=1)-orders.turnover_usd))<1e-6
    assert np.max(abs(orders.turnover_usd*.001-orders.fee))<1e-8
    assert not orders.loc[orders.monthly==0,['SPY','TLT','IEF','GLD','QQQ']].values.any()
    for sig,a in goals.groupby('date'):
        t=all_dates.index(sig)
        assert len(a)==24 and t>=252
        q=np.cov(r[t-210:t].T)
        q=.75*q+.25*np.diag(np.diag(q))
        w=a[syms].values
        assert np.max(abs(w.sum(1)-1))<1e-9 and w.min()>=-1e-12
        assert np.max(w[:,0]+w[:,5])<=.65000001 and np.max(w[:,1]+w[:,2])<=.65000001
        assert np.max(w[:,3])<=.30000001 and np.max(a.raw_DBC)<=.30000001
        z=w*(w@q)
        frac=(z[:,0]+z[:,5])/z[:,:6].sum(axis=1)
        assert np.max(abs(frac-a.stock_rc))<1e-9 and np.max(frac-a.limit)<2e-9
    for k,b in l.groupby('key'):
        assert np.array_equal(dt,b.date)
        assert np.max(abs(nav[k].values-b.nav.values))<1e-6
        assert np.max(abs(b[syms].sum(axis=1)-1))<1e-10 and np.min(b[syms].values)>-1e-10
        a=np.r_[100000,b.nav.to_numpy()]
        assert np.max(abs(np.diff(a)-b[['pnl_'+s for s in syms]].sum(axis=1).values+b.fee.values))<1e-7
        assert abs(b.fee.sum()-orders[orders.key==k].fee.sum())<1e-6
        dd=np.max(1-a/np.maximum.accumulate(a))
        assert abs(dd-summary.loc[k,'max_drawdown'])<1e-10
        assert abs((a[-1]/a[0])**(1/years)-1-summary.loc[k,'cagr'])<1e-10
    best=summary[summary.max_drawdown<=summary.loc['ROOM','max_drawdown']].cagr.idxmax()
    assert best=='FIRST'
    mask=~nav.date.str.startswith('2022').to_numpy()
    def x(k):
        e=np.r_[1e5,nav[k]]
        return (e[1:]/e[:-1])[mask].prod()
    assert x('FIRST')<x('ROOM')
    print('PASS',len(goals),'targets',len(orders),'orders',len(l),'account days. Ex-2022 relative wealth:',x('FIRST')/x('ROOM')-1)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=here/'evidence')
    main(ap.parse_args().out)

