"""Independent cash, fills, entitlement and drawdown checks on the exported book."""
import csv,json,sys
from pathlib import Path
from decimal import Decimal as D
root=Path(__file__).resolve().parent
source=root.parent/'room-goal15-dec'
if not source.exists(): source=root.parent/'goal15_dec'
e=Path(sys.argv[1]) if len(sys.argv)>1 else root/'result'
def read(f):
    with f.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
px={(x['date'],x['symbol']):x for x in read(source/'data/prices.csv')}
dv=json.loads((source/'data/distributions.json').read_text(),parse_float=D)
tx=read(e/'trades.csv')
daily=read(e/'daily.csv')
for key in ['S01','P06','L02c']:
    cash=peak=D(100000)
    shares={s:0 for s in 'SPY QQQ GLD TLT IEF DBC BIL'.split()}
    charges=D(0);mdd=D(0)
    for r in [r for r in daily if r['key']==key]:
        d=r['date']
        cash+=sum(ev['rate']*shares[ev['symbol']] for ev in dv if ev['ex']==d)
        for row in [x for x in tx if x['key']==key and x['execution']==d]:
            s=row['asset'];q=int(row['qty']);amount=q*D(px[d,s]['open'])
            charges+=abs(amount)/1000;cash-=amount+abs(amount)/1000
            shares[s]+=q
            assert shares[s]==int(row['shares']) and shares[s]>=0
        val=cash+sum(q*D(px[d,s]['close'])for s,q in shares.items())
        peak=max(peak,val);mdd=max(mdd,1-val/peak)
        assert val==D(r['equity']) and charges==D(r['fees']) and mdd==D(r['mdd'])
        assert cash==D(r['cash'])+D(r['receivable']) and D(r['cash'])>=0
        assert all(int(r[s])==q for s,q in shares.items())
assert len(daily)==60
print('PASS',len(daily),'account days',len(tx),'fills')
