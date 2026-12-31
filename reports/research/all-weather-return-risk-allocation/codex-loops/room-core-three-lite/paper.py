"""December: original lot rules, independent shadow and protected DBC throughout."""
import optimize as opt
from optimize import *
from decimal import Decimal as D
import csv
def csvrows(path):
    with path.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
folder_prev=prev
def paper(out):
    check_files();sh.init(out)
    px={(r['date'],r['symbol']):(D(r['open']),D(r['close'])) for r in csvrows(course/'data/prices.csv')}
    action=json.loads((close/'actions.json').read_text())
    assert len(action)==7 and not any(any(q['events'].values()) for q in action)
    for q in csvrows(close/'closes.csv'):
        px['2026-12-30',q['symbol']]=(D(q['open_30']),D(q['close_30']))
    dates=sorted({d for d,s in px})
    assert len(dates)==22 and dates[0]==a.days[-1] and dates[-1]=='2026-12-30'
    dividends=json.loads((course/'data/distributions.json').read_text(),parse_float=D)
    def entitlement(d,s):return sum((q['rate'] for q in dividends if q['ex']==d and q['symbol']==s),D(0))
    hist=[a.cl[-1]]
    for yesterday,d in zip(dates,dates[1:]):
        hist.append(hist[-1]*np.array([float(px[d,s][1]+entitlement(d,s)) for s in SY])/np.array([float(px[yesterday,s][1])for s in SY]))
    prices=np.vstack([a.cl,hist[1:]])
    g=a.st.commodity_guard(prices[:,4],(20,120))
    t0=len(a.cl)-1
    assert g[t0:].all() and not g[t0-1]
    a.guard=g
    rets=a.st.returns(prices)
    sh.cov=np.concatenate([sh.cov[:t0],[a.st.covariance(rets[t-209:t+1],.25)*252 for t in range(t0,len(prices))]])
    cap=a.goals[-1]['limit']
    sh.which=np.r_[sh.which[:t0],np.full(len(dates),len(a.limit),int)]
    a.limit=np.r_[a.limit,cap]
    sig=read(dec/'result/signals.csv')
    shadow=sig[sig.key=='S01']
    assert list(shadow.date)==dates[:-1]
    sh.series=np.r_[sh.series,shadow.shadow.values[1:]/1.e5]
    sh.X=prices;a.ret=rets;sh.mon.add(t0)
    warm=read(course/'result/signal.csv')
    assert list(warm.asset)==SY
    core=warm.approved.values[:6].copy();core[4]*=2
    sh.raw['L02c']=np.vstack([sh.raw['L02c'],core])
    sh.raw['WALK']=np.vstack([sh.raw['WALK'],core])
    init_months(t0)
    # The archived WALK and FIRST converge in 2026. Reconstruct its raw pre-guard DBC sleeve.
    np.testing.assert_allclose(a.st.protected(opt.first_raw[-1],True,.5),warm['base'].values,atol=1e-10,rtol=0)
    sh.raw['WALK'][-1]=opt.first_raw[-1]
    raw_open=np.array([[float(px[d,s][0]) for s in SY]for d in dates[1:]])
    raw_close=np.array([[float(px[d,s][1]) for s in SY]for d in dates[1:]])
    extension=(prices[t0+1:]*raw_open/raw_close,prices[t0+1:])
    archive=csvrows(folder_prev/'evidence/dec_daily.csv')
    all_days=list(a.days)+dates[1:]
    daily=[];accounts=[];legs=[];trades=[];actions=[];dec_states=[]
    B=D('100000');fee=D('.001')
    for k,version in versions.items():
        cfg=V.loc[k]
        prepare(k)
        path=shadow_path(k,extension)
        assert len(path)==len(sh.series)
        obs=profile(k,all_days,path,a.start-1)[-len(dates)+1:]
        assert [z[1] for z in obs]==dates[:-1]
        src={z[1]:z[6] for z in obs if z[-1]}
        dec_states.extend([[k]+list(z) for z in obs])
        shrs=[0]*7;cash=prev=peak=B;owed={};dd=D(0);high=dates[0]
        gross=[D(0)]*7;inc=[D(0)]*7;fees=[D(0)]*7
        for i,d in enumerate(dates[1:]):
            signal=dates[i];t=t0+i
            for q in dividends:
                if q['ex']==d:
                    j=SY.index(q['symbol']);amt=shrs[j]*q['rate'];inc[j]+=amt
                    owed[q['pay']]=owed.get(q['pay'],D(0))+amt
            cash+=owed.pop(d,D(0))
            if signal in src:
                target,rawdbc,log=target_at(t,k,src[signal])
                assert target[6]+target[4]>=rawdbc-1e-9
                assert rc(t,target)<=cap+1e-8 and target.min()>=0 and abs(target.sum()-1)<1e-10
                requested=[int(prev*D(str(v))/(px[signal,s][1]*(1+fee))) for v,s in zip(target,SY)]
                delta=[n-m for n,m in zip(requested,shrs)]
                sold=-sum(min(n,0)*px[d,s][0] for s,n in zip(SY,delta))
                buys=sum(max(n,0)*px[d,s][0] for s,n in zip(SY,delta))
                cashmax=cash+sold*(1-fee)
                if buys*(1+fee)>cashmax:
                    delta=[int(n*cashmax/(buys*(1+fee)))if n>0 else n for n in delta]
                for j in sorted(range(7),key=lambda j:delta[j]):
                    s=SY[j];q=delta[j];v=q*px[d,s][0];commission=abs(v)*fee
                    shrs[j]+=q;cash-=v+commission;fees[j]+=commission;gross[j]+=v
                    assert shrs[j]>=0 and cash>=0
                    if q:trades.append(dict(key=k,signal=signal,execution=d,asset=s,qty=q,price=px[d,s][0],fee=commission,shares=shrs[j]))
                v=np.array([float(px[d,s][0]*n)for s,n in zip(SY,shrs)])
                actual=v/(v.sum()+float(cash+sum(owed.values())))
                actions.append(dict(key=k,signal=signal,trade=d,**dict(zip(SY,target)),scale=src[signal],
                       target_rc=rc(t,target),actual_rc=rc(t,actual),cap=cap,**log))
            if k!='S01':assert shrs[4]==0
            market=[px[d,s][1]*n for n,s in zip(shrs,SY)]
            nav=cash+sum(market)+sum(owed.values())
            if nav>=peak:peak=nav;high=d
            if 1-nav/peak>dd:dd=1-nav/peak;top=high;bottom=d
            assert nav-B==sum(market)+sum(inc)-sum(gross)-sum(fees)
            row=dict(key=k,date=d,equity=nav,day_pnl=nav-prev,total=nav/B-1,dd=1-nav/peak,mdd=dd,
                     cash=cash,receivable=sum(owed.values()),fees=sum(fees),**dict(zip(SY,shrs)))
            if k in ['S01','X1']:
                old=next(x for x in archive if x['key']==k and x['date']==d)
                for col in ['equity','cash','receivable','fees']+SY:assert D(old[col])==row[col],(k,d,col)
            daily.append(row);prev=nav
        accounts.append(dict(key=k,version=version,nav=nav,net=nav-B,total=nav/B-1,max_drawdown=dd,peak=top,trough=bottom,fees=sum(fees),income=sum(inc),cash=cash,receivable=sum(owed.values())))
        for j,s in enumerate(SY):
            legs.append(dict(key=k,symbol=s,shares=shrs[j],net_cost=gross[j],market=market[j],dividend=inc[j],fee=fees[j],pnl=market[j]-gross[j]+inc[j]-fees[j]))
    for name,table in [('dec_summary',accounts),('dec_daily',daily),('dec_legs',legs),('dec_trades',trades),('dec_targets',actions)]:
        save(out/(name+'.csv'),table)
    save(out/'dec_states.csv',pd.DataFrame(dec_states,columns='key t decision dd acute confirmations shadow scale rebalance'.split()))
    print(pd.DataFrame(accounts)[['key','nav','max_drawdown']].to_string(index=False))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=base/'replay')
    out=parser.parse_args().out;out.mkdir(exist_ok=True,parents=True);paper(out)

