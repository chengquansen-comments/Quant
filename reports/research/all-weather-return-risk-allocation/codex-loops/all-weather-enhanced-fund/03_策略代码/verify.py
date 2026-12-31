"""按净成交重建七腿份额和余额，再以冻结账本逐日比对。"""
import hashlib,sys,json,csv
from pathlib import Path
import numpy as np,pandas as pd
from decimal import Decimal as D
base=Path(__file__).resolve().parent
r=Path(sys.argv[1]) if len(sys.argv)>1 else base/'replay'
def read(k):return pd.read_csv(r/(k+'.csv'),float_precision='round_trip')
def rows(f):
    with f.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
sym=['SPY','TLT','IEF','GLD','DBC','QQQ','BIL']
px=pd.read_csv(base/'data/etf_prices.csv',float_precision='round_trip').set_index('date')
dates=read('holdings').date;ix=px.index.get_indexer(dates)
op=px[['open_'+s for s in sym]].to_numpy()
cl=px[['close_'+s for s in sym]].to_numpy()
trade=read('orders')
t=px.index.get_indexer(trade.execution)
assert np.array_equal(t,px.index.get_indexer(trade.signal)+1) and trade.signal.is_unique
flows=np.zeros_like(op);flows[t]=trade[sym].values
np.testing.assert_allclose(flows.sum(1),0,atol=1e-6)
cost=np.abs(flows).sum(1)*.001
np.testing.assert_allclose(cost[t],trade.fee,atol=1e-6)
flows[:,-1]-=cost
shares=(flows/op).cumsum(axis=0)
shares[:,-1]+=100000/cl[ix[0]-1,-1]
values=shares[ix]*cl[ix]
assert values.min()>-1.e-6
daily=values.sum(1)
np.testing.assert_allclose(values/daily[:,None],read('holdings')[sym],atol=1e-9,rtol=0)
targets=read('targets')
assert (targets.stock_rc<=targets.limit+2e-9).all() and targets.monthly.sum()==222
assert (targets.loc[targets.guard==1,'DBC']==0).all()
frozen=pd.read_csv(base/'data/control.csv',float_precision='round_trip')
assert dates.tolist()==frozen.date.tolist()
gap=max(abs(daily-frozen.equity))
assert gap<1e-5 and max(abs(daily-read('nav')['全天候增强基金']))<1e-5
assert abs(read('holdings').filter(regex='^pnl_').values.sum()-cost.sum()+100000-daily[-1])<1e-5
marks={(x['date'],x['symbol']):D(x['close']) for x in rows(base/'data/prices.csv')}
for x in rows(base/'data/closes.csv'):marks['2026-12-30',x['symbol']]=D(x['close_30'])
trades=rows(r/'paper_orders.csv')
divs=json.loads((base/'data/distributions.json').read_text(),parse_float=D)
ref={q['date']:D(q['equity']) for q in rows(base/'data/control_dec.csv')}
accounts=rows(r/'paper_daily.csv')
for row in accounts:
    dt=row['date']; nav=D(100000)
    for s in sym:
        sub=[x for x in trades if x['key']==row['key'] and x['symbol']==s and x['trade']<=dt]
        qty=sum(int(x['qty']) for x in sub)
        assert qty==int(row[s]) and qty>=0
        nav+=qty*marks[dt,s]-sum(int(x['qty'])*D(x['price'])+D(x['fee']) for x in sub)
        nav+=sum(ev['rate']*sum(int(x['qty']) for x in sub if x['trade']<ev['ex']) for ev in divs if ev['symbol']==s and ev['ex']<=dt)
    assert nav==D(row['equity'])
    if row['key']=='全天候增强基金':assert nav==ref[dt]
assert len(accounts)==63 and len(ref)==21
print('复算通过。历史交易日',len(daily),'成交批次',len(trade),'净值最大误差',gap,'美元。模拟账户日',len(accounts))
