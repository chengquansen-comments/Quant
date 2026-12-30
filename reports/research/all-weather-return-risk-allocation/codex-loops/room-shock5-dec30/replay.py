"""Offline audit, no network or trading. Run python replay.py --out replay."""
from decimal import Decimal as D
from pathlib import Path
import argparse,csv,hashlib,json
root=Path(__file__).resolve().parent
cli=argparse.ArgumentParser()
cli.add_argument('--out',type=Path,default=root/'replay')
out=cli.parse_args().out
out.mkdir(parents=True,exist_ok=True)
def csvrows(f):
    with f.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
def write(f,rows):
    with (out/f).open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def read(f):return json.loads(f.read_bytes(),parse_float=D)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def folder(name,fallback):
    f=root.parent/name
    return f if f.is_dir() else root.parent/fallback
old=folder('room-shock5-dec','room_shock5_dec')
course=folder('room-goal15-dec','goal15_dec')
cfg=read(root/'protocol.json')
for path,fs in [(old,['result/trades.csv','result/holdings.csv','result/signals.csv','result/daily.csv','result/summary.csv']),
                (course,['result/holdings.csv','result/daily.csv','result/guard.csv','data/distributions.json','data/prices.csv'])]:
    digest=read(path/'manifest.sha256.json')
    for f in fs:assert sha(path/f)==digest[f],f
start,prior,end=cfg['entry'],cfg['prior'],cfg['end']
init=D(cfg['capital'])
closes={r['symbol']:r for r in csvrows(root/'closes.csv')}
symbols=list(closes)
assert len(symbols)==7
raw={(r['date'],r['symbol']):(D(r['open']),D(r['close'])) for r in csvrows(course/'data/prices.csv')}
assert max(dt for dt,k in raw)==prior
actions=read(root/'actions.json')
assert sorted(x['symbol'] for x in actions)==sorted(symbols)
for rec in actions:
    k=rec['symbol'];r=closes[k]
    assert rec['dates']==[prior,end] and rec['closes']==[r['close_29'],r['close_30']] and not any(rec['events'].values())
    assert D(r['close_29'])==raw[prior,k][1]
    raw[end,k]=D(r['open_30']),D(r['close_30'])
days=sorted({dt for dt,k in raw if start<=dt<=end})
assert len(days)==21 and days[-2:]==[prior,end]
# Check decisions and eligibility before using any stock-lot data.
signals=csvrows(old/'result/signals.csv')
for k in ['S01','P06']:
    s=[r for r in signals if r['key']==k]
    assert s[-1]['date']==prior and s[-1]['level']==s[-1]['previous']=='0'
    assert D(s[-1]['ret5'])>=D('-.03') and not s[-1]['trade']
guard=csvrows(course/'result/guard.csv')
assert guard[-1]['date']==prior and guard[-1]['status']==guard[-2]['status']=='half'
div=read(course/'data/distributions.json')
assert not any(q['ex']==end or q['pay']==end for q in div)
book=[];accounts=[];legs=[]
for k,version in cfg['versions'].items():
    direct=k in ['ROOM','SPY']
    path=course if direct else old
    history={x['date']:x for x in csvrows(path/'result/daily.csv') if x['key']==k}
    lot={x['asset']:x for x in csvrows(path/'result/holdings.csv') if x['key']==k and (direct or x['date']==prior)}
    assert list(history)==days[:-1] and len(lot)==7
    if direct:
        orders=[(start,s,int(x['shares']),D(x['opening']),D(x['fee'])) for s,x in lot.items() if int(x['shares'])]
    else:
        orders=[(x['execution'],x['asset'],int(x['qty']),D(x['price']),D(x['fee'])) for x in csvrows(old/'result/trades.csv') if x['key']==k]
    assert max(x[0] for x in orders)<=prior
    position={s:0 for s in symbols};flow={s:D(0) for s in symbols};inc=flow.copy();cost=flow.copy()
    cash=prev=high=init;due={};mdd=D(0);peak='start'
    for dt in days:
        for q in div:
            if dt==q['ex']:
                s=q['symbol'];income=position[s]*q['rate'];inc[s]+=income
                due[q['pay']]=due.get(q['pay'],D(0))+income
        cash+=due.pop(dt,D(0))
        for t,s,n,price,fee in orders:
            if t!=dt:continue
            assert price==raw[t,s][0] and fee==abs(price*n)/1000
            flow[s]+=price*n;cost[s]+=fee;cash-=n*price+fee;position[s]+=n
            assert cash>=0 and position[s]>=0
        mv=sum(position[s]*raw[dt,s][1] for s in symbols)
        receivable=sum(due.values(),D(0));nav=mv+cash+receivable
        assert nav-init==mv-sum(flow.values())+sum(inc.values())-sum(cost.values())
        if nav>=high:peak=dt;high=nav
        dd=1-nav/high
        if dd>mdd:mdd=dd;top=peak;bottom=dt
        row=dict(key=k,date=dt,market=mv,cash=cash,receivable=receivable,fees=sum(cost.values()),equity=nav,
                 day_pnl=nav-prev,day_return=nav/prev-1,net_pnl=nav-init,total=nav/init-1,drawdown=dd,mdd=mdd,**position)
        book.append(row)
        if dt!=end:
            for field in ['cash','receivable','equity']:assert D(history[dt][field])==row[field],(k,dt,field)
        else:
            assert all(position[s]==int(lot[s]['shares']) for s in symbols)
            prev=D(history[prior]['equity'])
            assert cash==D(history[prior]['cash']) and receivable==D(history[prior]['receivable'])
            assert abs(mdd-D(next(r['mdd'] for r in csvrows(old/'result/summary.csv') if r['key']==k and r['date']==prior)))<D('1e-14')
            for s,n in position.items():
                opening,closing=raw[end,s];last=raw[prior,s][1]
                change=n*(closing-last)
                net=n*closing-flow[s]+inc[s]-cost[s]
                assert net==D(lot[s]['net_pnl'])+change
                legs.append(dict(key=k,symbol=s,shares=n,close_29=last,open_30=opening,close_30=closing,
                    overnight=n*(opening-last),intraday=n*(closing-opening),day_pnl=change,
                    value=n*closing,weight=n*closing/nav,price_pnl=n*closing-flow[s],dividends=inc[s],fees=cost[s],net_pnl=net))
            assert sum(z['day_pnl'] for z in legs if z['key']==k)==nav-prev
            assert sum(z['net_pnl'] for z in legs if z['key']==k)==nav-init
            accounts.append(dict(key=k,version=version,prev=prev,day_pnl=nav-prev,day_return=nav/prev-1,equity=nav,
                net_pnl=nav-init,total=nav/init-1,mdd=mdd,peak_date=top,trough=bottom,dd=dd,fees=sum(cost.values()),
                market=mv,cash=cash,receivable=receivable,dividends=sum(inc.values())))
        prev=nav
write('summary.csv',accounts);write('legs.csv',legs);write('daily.csv',book)
print('PASS',len(book),'daily balances',len(legs),'leg attributions')
