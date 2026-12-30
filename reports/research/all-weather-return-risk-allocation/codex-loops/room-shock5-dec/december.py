"""SH5-DEC@1.0.0. Offline extension of the archived stock-lot classroom simulation."""
from pathlib import Path
import hashlib,json,sys,argparse
import numpy as np, pandas as pd
from decimal import Decimal as D
here=Path(__file__).resolve().parent
cfg=json.loads((here/'protocol.json').read_text())
f=here.parent/'room-shock5'; d=here.parent/'room-goal15-dec'
if not f.exists():f=here.parent/'room_shock5';d=here.parent/'goal15_dec'
for folder,files in [(d,['data/prices.csv','data/distributions.json','result/continuation.csv','result/signal.csv','result/daily.csv','result/risk.json','result/guard.csv']),
                     (f,['protect.py','evidence/nav.csv','evidence/states.csv.gz','evidence/ledger.csv.gz','parent/engine/data/etf_prices.csv','parent/engine/strategy.py','parent/experiment.py'])]:
    hashes=json.loads((folder/'manifest.sha256.json').read_text())
    for name in files:assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==hashes[name],name
sys.path.insert(0,str(f))
import protect as sh
a=sh.a
sy=sh.SY
cli=argparse.ArgumentParser()
cli.add_argument('--out',type=Path,default=here/'replay')
out=cli.parse_args().out
out.mkdir(parents=True,exist_ok=True)
def save(name,rows):pd.DataFrame(rows).to_csv(out/(name+'.csv'),encoding='utf-8-sig',index=False)
def read(p):return pd.read_csv(p,float_precision='round_trip')
sh.init(out)
prior=read(f/'evidence/nav.csv')
g=read(d/'result/signal.csv')
assert list(g.asset)==sy
feed=pd.read_csv(d/'data/prices.csv',dtype=str)
dates=sorted(feed.date.unique())
assert dates[0]==a.days[-1]==cfg['decision'] and dates[1]==cfg['entry'] and dates[-1]==cfg['archived_scenario_only']
piv=lambda field:feed.pivot(index='date',columns='symbol',values=field).loc[dates,sy].to_numpy().astype(float)
op=piv('open');cl=piv('close')
events=json.loads((d/'data/distributions.json').read_text(),parse_float=D)
div=np.zeros_like(cl)
for ev in events:div[dates.index(ev['ex']),sy.index(ev['symbol'])]+=float(ev['rate'])
cum=a.cl[-1]*np.cumprod((cl[1:]+div[1:])/cl[:-1],axis=0)
opadj=cum*op[1:]/cl[1:]
X=np.vstack([a.cl,cum]);R=a.st.returns(X)
guards=a.st.commodity_guard(X,(20,120))
assert all(guards[len(a.cl)-1:])
warm=g.approved.to_numpy()
core=warm[:6].copy();core[4]*=2
cap=json.loads((d/'result/risk.json').read_text())['limit']
assert abs(cap-a.goals[-1]['limit'])<1e-9
t0=len(a.cl)-1
sh.mon.add(t0);sh.which=np.r_[sh.which,np.full(len(cum),len(a.limit),int)];sh.which[t0]=len(a.limit)
sh.cov=np.concatenate([sh.cov[:t0],[a.st.covariance(R[t-209:t+1],.25)*252 for t in range(t0,len(X))]])
sh.raw['L02c']=np.vstack([sh.raw['L02c'],core])
a.limit=np.r_[a.limit,cap];a.guard=guards
# 独立重放未保护的原母本，逐日对照归档延续净值。
continuation=read(d/'result/continuation.csv').query("key=='L02c'")
old=read(f/'evidence/ledger.csv.gz')
def prior_book(k):
    q=old[old.key==k].iloc[-1];v=q.nav
    return v,v*q[sy[:6]].to_numpy(dtype=float)/X[t0,:6],v*q.BIL
def extend(k,plans):
    v0,book,bill=prior_book(k)
    v=peak=v0;ans=[]
    for i,dt in enumerate(dates[1:]):
        px=opadj[i];bill*=px[-1]/X[t0+i,-1];fee=0.
        if i in plans:
            goal=plans[i]
            book,bill,_,fee=a.st.settle(book,bill,v*goal[:6]/X[t0+i,:6],px[:6],.001)
        bill*=cum[i,-1]/px[-1]
        v=book@cum[i,:6]+bill;peak=max(v,peak)
        ans.append(dict(key=k,date=dt,initial=v0,fee=fee,equity=v,total=v/v0-1,dd=1-v/peak))
    return ans
base=extend('L02c',{0:warm})
np.testing.assert_allclose([z['equity'] for z in base],continuation.nav.values,atol=1e-6,rtol=0)
sh.series=np.r_[sh.series,continuation.nav.values/1e5]
hist=read(f/'evidence/states.csv.gz')
signals=[];plans={'L02c':{0:warm}};cont=base;targets=[]
for key in ['S01','P06']:
    st=dict(level=0,up=0,shock=0,clear=0,trough=0.)
    z=[sh.risk_step(key,t,None,None,st) for t in range(a.start-1,t0)]
    np.testing.assert_array_equal(z,hist.loc[hist.key==key,'new_level'])
    plans[key]={}
    for i,dt in enumerate(dates):
        t=t0+i;n=t-a.start+1
        before=st['level'];lvl=sh.risk_step(key,t,None,None,st)
        pct=1-lvl*.25
        trans=i==0 or before!=lvl
        signals.append(dict(key=key,date=dt,shadow=sh.series[n]*1e5,ret5=sh.series[n]/sh.series[n-5]-1,ret10=sh.series[n]/sh.series[n-10]-1,
                    previous=before,level=lvl,confirm=st['up'],risk_scale=pct,trade=dates[i+1] if trans and i+1<len(dates) else ''))
        if trans and i+1<len(dates):
            goal,raw=sh.allocation(key,t,pct,None,lvl,before)
            assert min(goal)>=0 and abs(goal.sum()-1)<1e-9 and sh.rc(t,goal)<=cap+1e-8 and goal[6]+goal[4]>=raw-1e-8
            plans[key][i]=goal
    cont.extend(extend(key,plans[key]))
save('signals',signals);save('continuation',cont)
# 课程模拟按实际未复权市价、整股及除息日的期初持仓。
B=D(str(cfg['capital']));rate=D(str(cfg['fee']))
prices={(x.date,x.symbol):(D(x.open),D(x.close)) for x in feed.itertuples()}
money=lambda vs:sum(vs,D(0))
journal=[];ledger=[];snapshot=[];summary=[]
for key,orders in plans.items():
    shares=[0]*7;cash=prev=peak=B;due={};cost=D(0);dd=D(0);flow=[D(0)]*7;income=[D(0)]*7
    for i,dt in enumerate(dates[1:]):
        signal=dates[i]
        for ev in events:
            if ev['ex']==dt:
                j=sy.index(ev['symbol']);amt=shares[j]*ev['rate'];income[j]+=amt
                due[ev['pay']]=due.get(ev['pay'],D(0))+amt
        cash+=due.pop(dt,D(0))
        if i in orders:
            w=orders[i]
            requested=[int(prev*D(str(v))/(prices[signal,k][1]*(1+rate)))for k,v in zip(sy,w)]
            price=[prices[dt,k][0] for k in sy]
            delta=[a-b for a,b in zip(requested,shares)]
            available=cash-money(min(j,0)*q*(1-rate) for j,q in zip(delta,price))
            buys=money(max(j,0)*q*(1+rate) for j,q in zip(delta,price))
            if buys>available:delta=[int(available*j/buys) if j>0 else j for j in delta]
            for j in sorted(range(7),key=lambda j:delta[j]):
                n=delta[j];val=price[j]*n;fee=abs(val)*rate
                cash-=val+fee;cost+=fee;flow[j]+=val+fee;shares[j]+=n
                assert cash>=0 and shares[j]>=0
                if n:journal.append(dict(key=key,signal=signal,execution=dt,asset=sy[j],qty=n,price=price[j],fee=fee,shares=shares[j]))
            values=np.array(shares)*op[i+1]
            actual=values/(values.sum()+float(cash+money(due.values())))
            targets.append(dict(key=key,signal=signal,trade=dt,stock_cap=cap,stock_rc=sh.rc(t0+i,w),actual_rc=sh.rc(t0+i,actual),**dict(zip(sy,w))))
        market=[shares[j]*prices[dt,k][1] for j,k in enumerate(sy)]
        v=money(market)+cash+money(due.values());pnl=[m+inc-x for m,inc,x in zip(market,income,flow)]
        assert v-B==money(pnl)
        peak=max(peak,v);dd=max(dd,1-v/peak)
        row=dict(key=key,date=dt,equity=v,pnl=v-B,total=v/B-1,dd=1-v/peak,mdd=dd,fees=cost,cash=cash,receivable=money(due.values()),**dict(zip(sy,shares)))
        ledger.append(row)
        if dt in (cfg['as_of'],dates[-1]):
            summary.append(row)
            for j,k in enumerate(sy):
                snapshot.append(dict(key=key,date=dt,asset=k,shares=shares[j],market=market[j],weight=market[j]/v,dividend=income[j],net_pnl=pnl[j]))
        prev=v
ref=read(d/'result/daily.csv')
np.testing.assert_allclose([float(x['equity'])for x in ledger if x['key']=='L02c'],ref[ref.key=='L02c'].equity,atol=1.e-7,rtol=0)
for k in ['ROOM','SPY','WALK']:
    g=ref[ref.key==k].copy()
    g['mdd']=g.drawdown.cummax()
    for x in g[g.date.isin([cfg['as_of'],dates[-1]])].itertuples():
        summary.append(dict(key=k,date=x.date,equity=x.equity,pnl=x.pnl,total=x.total,dd=x.drawdown,mdd=x.mdd))
for name,rows in [('daily',ledger),('trades',journal),('targets',targets),('holdings',snapshot),('summary',summary)]:save(name,rows)
print(pd.DataFrame(summary)[['key','date','equity','pnl','mdd','fees']].astype({'mdd':float}).to_string(index=False))
print(pd.DataFrame(targets).round(6).to_string(index=False))
