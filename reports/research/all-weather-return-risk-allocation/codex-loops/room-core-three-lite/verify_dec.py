"""Independently mark December stock lots from gross fills and dividend entitlements."""
import sys,csv,json
from decimal import Decimal as D
from pathlib import Path
root=Path(__file__).resolve().parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'replay'
def at(x,y):return root.parent/x if (root.parent/x).exists() else root.parent/y
def read(f):
    with f.open(encoding='utf-8-sig') as a:return list(csv.DictReader(a))
course=at('room-goal15-dec','goal15_dec')
last=at('room-shock5-dec30','room_shock5_dec30')
px={(x['date'],x['symbol']):x for x in read(course/'data/prices.csv')}
for row in read(last/'closes.csv'):
    px['2026-12-30',row['symbol']]=dict(open=row['open_30'],close=row['close_30'])
div=json.loads((course/'data/distributions.json').read_text(),parse_float=D)
orders=read(out/'dec_trades.csv');daily=read(out/'dec_daily.csv');legs=read(out/'dec_legs.csv')
for k in [x['key'] for x in read(root/'versions.csv')]:
    book=[x for x in daily if x['key']==k]
    orders_k=[x for x in orders if x['key']==k]
    assert len(book)==21
    peak=D('100000');dd=D(0)
    for row in book:
        day=row['date'];nav=D('100000');remainder=nav
        for s in 'SPY TLT IEF GLD DBC QQQ BIL'.split():
            fills=[x for x in orders_k if x['asset']==s and x['execution']<=day]
            n=sum(int(z['qty']) for z in fills);assert n==int(row[s])
            if k.startswith('X') and s=='DBC':assert n==0 and not fills
            cost=sum(D(px[z['execution'],s]['open'])*int(z['qty'])+D(z['fee']) for z in fills)
            income=sum(y['rate']*sum(int(z['qty']) for z in fills if z['execution']<y['ex']) for y in div if y['symbol']==s and y['ex']<=day)
            earned=n*D(px[day,s]['close'])+income-cost
            nav+=earned;remainder+=income-cost
            if day=='2026-12-30':
                assert earned==D(next(x['pnl'] for x in legs if x['key']==k and x['symbol']==s))
        peak=max(peak,nav);dd=max(dd,1-nav/peak)
        assert nav==D(row['equity']) and dd==D(row['mdd']) and remainder==D(row['cash'])+D(row['receivable'])
print('PASS',len(daily),'days',len(legs),'legs',len(orders),'fills')




