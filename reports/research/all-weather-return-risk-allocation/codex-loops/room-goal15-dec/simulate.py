"""离线课程模拟。以 11 月已完成信号计算股数。原连续账本另表。"""
from pathlib import Path
import pandas as pd,numpy as np,sys,hashlib,json,argparse
from decimal import Decimal as D,getcontext
getcontext().prec=32
root=Path(__file__).resolve().parent
source=root.parent/'room-goal15'
if not source.is_dir():source=root/'room-goal15'
sys.path.insert(0,str(source))
import study as z
def calc(dest):
    dest.mkdir(exist_ok=True,parents=True)
    def save(name,rows):
        pd.DataFrame(rows).to_csv(dest/(name+'.csv'),encoding='utf-8-sig',index=False)
    cfg=json.loads((root/'protocol.json').read_text())
    data=root/'data'
    for f,h in cfg['sha256'].items():assert hashlib.sha256((data/f).read_bytes()).hexdigest()==h
    z.build();a=z.a;s=cfg['symbols'];assert z.SY==s
    last=len(a.cl)-1
    assert a.days[-1]==cfg['history_end']
    year=pd.read_csv(source/'annual_choices.csv')
    assert year[year.year==2026].selected.item()=='FIRST'
    old=pd.read_csv(data/'history_nav.csv',float_precision='round_trip')
    g=a.goals[-1];room=np.array([g['w_'+k]for k in s])
    np.testing.assert_allclose(room,cfg['room'],atol=1.e-12)
    first=a.target('FIRST',len(z.W),last,a.cl[-253:],a.ret[-210:])
    base=first[:6].copy();base[4]=first[7]
    # 保持历史仓位及禁止同腿连续延期的状态，补计最后一条尚未在历史样本内成交的信号。
    z.marks=np.r_[z.marks,last]
    z.W=np.vstack([z.W,base])
    z.covs=np.concatenate([z.covs,[a.st.covariance(a.ret[-210:],.25)*252]])
    a.limit=np.r_[a.limit,g['limit']]
    diagnostics=[]
    goals,nav=z.carry('L02c',diagnostics)
    assert abs(nav-old.L02c.values).max()<1.e-5
    assert diagnostics[-2]['active']==0
    assert diagnostics[-1]['signal']==cfg['history_end']
    regular=a.replay(goals[:-1],'regular',{})[0]
    prior=regular[-1,3:10];warm=goals[-1,:7]
    request=(prior[:6]-base).clip(min=0)*.5;request[4]=0
    assert request.sum()<1-base.sum()
    trial=a.st.protected(base+request,a.guard[last],.5)
    np.testing.assert_allclose(z.make(len(goals)-1,base+request)[:7],warm,atol=1.e-12)
    weights=[dict(asset=k,prior=prior[j],base=first[j],requested=trial[j],approved=warm[j],cold_start=first[j])for j,k in enumerate(s)]
    save('signal',weights)
    B=D(cfg['capital']);fee=D(str(cfg['fee']))
    px=pd.read_csv(data/'prices.csv',dtype=str)
    dates=sorted(px.date.unique());assert len(dates)==21 and dates[1:][::19]==cfg['window']
    events=json.loads((data/'distributions.json').read_text(),parse_float=D)
    bars={(r.date,r.symbol):(D(r.open),D(r.close))for r in px.itertuples()}
    def div(d,k):return sum((ev['rate'] for ev in events if ev['symbol']==k and ev['ex']==d),D(0))
    # 复权只用于商品均线和延续账户；整股模拟直接按市价加分配。
    guardlog=[];cum=a.cl[-1].copy();hist=list(a.cl[-120:,4]);grow=[]
    for i,d in enumerate(dates[1:],1):
        c=np.array([float(bars[d,k][1])for k in s])
        divs=np.array([float(div(d,k))for k in s])
        op=np.array([float(bars[d,k][0])for k in s])
        cp=np.array([float(bars[dates[i-1],k][1])for k in s])
        cum=cum*(c+divs)/cp
        grow.append((cum*op/c,cum.copy()))
        hist.append(cum[4])
        spread=np.mean(hist[-20:])/np.mean(hist[-120:])-1
        assert spread<0,'保护发生变化，需要按新状态成交'
        guardlog.append(dict(date=d,ratio_minus_one=spread,status='half'))
    save('guard',guardlog)
    refs=pd.read_csv(data/'course_checks.csv',index_col='date')
    accounts={'L02c':warm,'WALK':first[:7],'ROOM':room,'LEGACY':cfg['legacy'],'SPY':[1.,0,0,0,0,0,0],'60/40':[.6,0,.4,0,0,0,0]}
    ledger=[];holdings=[];comparison=[];income=[];quantities={}
    for key,w in accounts.items():
        sh=[int(B*D(str(v))/(bars[dates[0],k][1]*(1+fee)))for k,v in zip(s,w)]
        gross=lambda:sum(bars[dates[1],k][0]*n for k,n in zip(s,sh))
        if gross()*(1+fee)>B:
            ratio=B/(gross()*(1+fee));sh=[int(D(n)*ratio)for n in sh]
        quantities[key]=sh
        trades=gross();charge=trades*fee;cash=B-trades-charge
        assert cash>=0 and min(sh)>=0
        openw=np.array([float(n*bars[dates[1],k][0]/(B-charge)) for k,n in zip(s,sh)])
        dd=D(0);prev=peak=B;high=dates[0];values={}
        for d in dates[1:]:
            mv=sum(n*bars[d,k][1]for k,n in zip(s,sh))
            earned=paid=D(0)
            for ev in events:
                k=ev['symbol'];n=sh[s.index(k)]
                if dates[1]<ev['ex']<=d:
                    amt=ev['rate']*n
                    if d==ev['ex']:income.append(dict(key=key,asset=k,shares=n,rate=ev['rate'],ex=d,pay=ev['pay'],amount=amt))
                    earned+=amt
                    if ev['pay']<=d:paid+=amt
            val=cash+mv+earned;values[d]=val
            if val>=peak:peak=val;high=d
            drift=1-val/peak
            if drift>dd:dd=drift;trough=d;top=high
            ledger.append(dict(key=key,date=d,market=mv,cash=cash+paid,receivable=earned-paid,equity=val,pnl=val-B,daily=val/prev-1,total=val/B-1,drawdown=drift))
            if key in refs.columns and d in refs.index:assert abs(float(val)-refs.loc[d,key])<1.e-6
            prev=val
        pl=D(0)
        for j,(k,n) in enumerate(zip(s,sh)):
            price=bars[dates[1],k][0];end=bars[d,k][1];amount=n*price
            gain=n*(end-price);inc=n*sum(div(day,k)for day in dates[2:])
            pnl=gain+inc-amount*fee;pl+=pnl
            holdings.append(dict(key=key,asset=k,target=w[j],shares=n,opening=price,notional=amount,opening_weight=openw[j],closing=end,final_value=n*end,closing_weight=n*end/val,price_pnl=gain,dividends=inc,fee=amount*fee,net_pnl=pnl))
        assert val-B==pl
        comparison.append(dict(key=key,initial=B,invested=trades,fee=charge,unspent=cash,price_pnl=mv-trades,paid=paid,receivable=earned-paid,dividends=earned,net_pnl=pl,equity=val,total=val/B-1,mdd=dd,peak=top,trough=trough,dec11=values['2026-12-11'],dec28=values['2026-12-28'],last_day=val-values['2026-12-28']))
        if key=='L02c':
            exposure=openw.copy()
            metrics=dict(limit=g['limit'],raw_rc=a.rc(trial,z.covs[-1]),approved_rc=a.rc(warm,z.covs[-1]),actual_rc=a.rc(exposure,z.covs[-1]),idle_cash=float(cash))
            assert metrics['actual_rc']<=g['limit']+1.e-9
    assert quantities['L02c']==quantities['WALK']
    save('accounts',comparison);save('holdings',holdings);save('daily',ledger);save('distributions',income)
    # 从 11 月末已存在的原回测资产延续，只为比较资金时钟；不把它的收益计到12月新建课堂账户。
    carry=[]
    for key,targets,delta in [('L02c',goals[-1],regular),('WALK',first,a.replay(z.original['WALK'],'regular',{})[0])]:
        assert np.max(np.abs(delta[:,0]-old[key].values))<1.e-5
        lastval=delta[-1,0];pre=delta[-1,3:10]
        units=lastval*pre[:6]/a.cl[-1,:6]
        bill=lastval*pre[6];op=grow[0][0]
        bill*=op[-1]/a.cl[-1,-1]
        atopen=units@op[:6]+bill
        units,bill,turnover,cost=a.st.settle(units,bill,lastval*targets[:6]/a.cl[-1,:6],op[:6],.001)
        high=lastval
        for d,(opd,cd) in zip(dates[1:],grow):
            new=units@cd[:6]+bill*cd[-1]/op[-1]
            high=max(high,new)
            carry.append(dict(key=key,date=d,prior_nav=lastval,first_open_before_order=atopen,fee=cost,nav=new,total=new/lastval-1,drawdown=1-new/high))
    save('continuation',carry)
    (dest/'risk.json').write_text(json.dumps(metrics,indent=2),encoding='utf8')
    print('PASS',len(dates)-1,quantities['L02c'],metrics)
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',type=Path,default=root/'replay')
    calc(c.parse_args().out)

