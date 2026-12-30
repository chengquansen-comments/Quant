"""仅按日末持仓与开盘成交独立验算。"""
from pathlib import Path
import numpy as np,pandas as pd,json,sys,argparse
root=Path(__file__).resolve().parent
src=root.parent/'room-goal15'
if not src.exists():src=root.parent/'room_goal15'
def read(f):return pd.read_csv(f,float_precision='round_trip')
def main(e):
    s='SPY TLT IEF GLD DBC QQQ BIL'.split()
    quotes=read(src/'parent/engine/data/etf_prices.csv')
    weights=read(e/'targets.csv')
    tx=read(e/'orders.csv')
    ledger=read(e/'ledger.csv.gz')
    r=read(e/'returns.csv.gz')
    n=len(r);ix=len(quotes)-n
    op=quotes[['open_'+k for k in s]].values
    cl=quotes[['close_'+k for k in s]].values
    nights=op[ix:]/cl[ix-1:-1];intra=cl[ix:]/op[ix:]
    returns=cl[1:]/cl[:-1]-1
    err=0.
    for k,book in ledger.groupby('key'):
        assert (book.date.values==r.date.values).all()
        pre=np.vstack([np.eye(7)[-1]*1e5,book[s].values[:-1]*book.nav.values[:-1,None]])
        orders=tx[tx.key==k]
        assert orders.execution.is_unique
        assert np.max(abs(orders[orders.monthly==0][['SPY','TLT','IEF','GLD','QQQ']].values))<1e-10
        assert np.max(abs(orders[s].sum(axis=1)))<1e-6
        assert (orders.signal.map(dict(zip(quotes.date,quotes.date.shift(-1))))==orders.execution).all()
        fills=orders.set_index('execution').reindex(r.date).fillna(0.)
        fee=np.abs(fills[s].values).sum(1)*.001
        np.testing.assert_allclose(fee,book.fee,atol=1.e-7,rtol=0)
        actual=pre*nights+fills[s].values
        actual[:,-1]-=fee
        assert actual.min()>-1.e-6
        end=actual*intra
        assert np.max(abs(end-book[s].values*book.nav.values[:,None]))<1e-5
        raw=np.r_[1.e5,end.sum(1)]
        err=max(err,np.max(abs(raw[1:]-book.nav.values)))
        for m in ['regular','low','high','shares','weight']:
            x=r[k+'_'+m].values
            v=np.r_[1.,np.cumprod(1+x)]
            t=read(e/'metrics.csv')
            row=t[(t.key==k)&(t['mode']==m)].iloc[0]
            years=((pd.Timestamp(str(r.date.iloc[-1]))-pd.Timestamp(str(r.date.iloc[0]))).days+1)/365.2425
            assert abs((1-v/np.maximum.accumulate(v)).max()-row.max_drawdown)<1.e-9
            assert abs(v[-1]**(1/years)-1-row.cagr)<1.e-9
    for d,g in weights.groupby('signal'):
        j=quotes.date.tolist().index(d)
        mat=np.cov(returns[j-210:j].T)*252
        mat=.75*mat+.25*np.diag(mat.diagonal())
        w=g[s].values;v=w*(w@mat);rc=(v[:,0]+v[:,5])/v[:,:6].sum(1)
        assert np.max(abs(w.sum(1)-1))<1e-10 and w.min()>-1.e-9
        assert (rc-g.limit).max()<2.e-9 and np.max(abs(rc-g.rc))<1e-9
        assert (g.BIL+g.DBC-g.restore_cap).min()>-1e-8
    for k,group in read(e/'december_positions.csv').groupby('key'):
        v=read(e/'december.csv').set_index('key').loc[k]
        assert abs(group.pnl.sum()-v.pnl)<1e-7
        assert abs(group.capital.sum()+group.cost.sum()+v.cash-1e5)<1.e-7
        assert v.open_rc<=v.rc+2.e-9 or v.open_rc<=weights.limit.iloc[-1]+2.e-9
    assert err<1e-5
    print('PASS',len(ledger),'account days',len(tx),'trades',len(weights),'monthly targets including December',err,'USD')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=root/'evidence')
    main(p.parse_args().out)

