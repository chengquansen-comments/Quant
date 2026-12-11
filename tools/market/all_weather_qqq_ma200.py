"""Single-rule QQQ SMA200 sleeve diagnostic on the frozen A4 book."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awx1 as x1, all_weather_awx2 as x2
from tools.market.all_weather_dest1_analysis import STRESS,captures,paired_blocks,slices
from tools.market.all_weather_stage1r import csv,js,md,sha,years
from tools.market.all_weather_v21 import engine,metrics


ROOT=x2.ROOT
OUT=x2.REPORT/'qqq-ma200-diagnostic'
SOURCE='441161e9c7c8375a2c3b620117e539532224a9cb'
VERSION='AW-A4-QQQ-MA200-HALF@1.0.0'
IDS={'A4':'aw-x1-a4@1.0.0','MA200':VERSION,'STATIC':'AW-A4-QQQ-SLEEVE-MATCH@1.0.0'}
ASSETS=x1.ASSETS
FEE=x1.COSTS
MODES=x1.MODES


def freeze(out):
    spec=dict(version=VERSION,anchor='aw-x1-a4@1.0.0',source=SOURCE,comparators=IDS,
           dates=['2008-06-02','2026-11-30'],costs_bps=FEE,modes=MODES,
           signal='QQQ adjusted total-return close < trailing 200 completed regular closes including current close; equality carries the previous state. Restoration above the same average.',
           month_end='Preserve A4 with QQQ target multiplied by 0.5 below SMA and full above. Differences remain in BIL; same open calendar.',
           intramonth='On first below state, halve existing QQQ shares at the next regular open. On first above state, restore to the monthly full QQQ target if cash and stock cap permit. On joint events original DBC restoration is sized first; a simultaneous sale releases cash.',
           DBC='Preserve A4 DBC regime, original threshold, target and next-open execution. Same-day target is pooled with QQQ and filled once.',
           static='Monthly A4 proportional QQQ sleeve reduction funded into BIL. Use bisection on actual historical average stock-sleeve exposure at 10bp only. Keep frozen for all costs and delays. Hindsight matching diagnostic, not a proposed trading rule.',
           exposure='Raw outcomes, actual QQQ/BIL weights, equal realized volatility by excess returns over BIL (only de-risk).',
           events='QQQ protection windows start on first executable regular open and end before restoring at the next open. Benchmark differences use the same execution date windows. Daily accounting includes prior holding overnight. <=5-session episodes reported separately.',
           stats='63-session paired moving block, 2,000 draws, fixed seed inherited from X1. Seen history only. Single fixed window and cut; no production changes.')
    p=out/'protocol.json'
    if p.exists():
        assert json.loads(p.read_text('utf8'))==json.loads(json.dumps(spec))
    else:js(p,spec)


def variant(m,book,original,signal,bps,mode='regular',packets=None):
    cash=nav=engine.CAPITAL
    shares=np.zeros(6)
    last=None
    rate=bps/10000.
    holds=np.zeros(6)
    orders={}
    schedule={}
    logs=[]
    def target(t):
        nonlocal last
        if t in book:
            last=book[t]
            goal=last.copy()
            goal[4]*=.5 if original[t] else 1.
            goal[5]*=.5 if signal[t] else 1.
        else:
            g=original[t]!=original[t-1]
            q=signal[t]!=signal[t-1]
            if not (g or q):
                return
            goal=holds.copy()
            if q and signal[t]:
                goal[5]*=.5
            if g:
                if original[t]:
                    goal[4]=min(goal[4],last[4]*.5)
                else:
                    goal[4]+=max(0.,min(last[4]-goal[4],x1.CAPS[3]-goal[4],1.-goal.sum()))
            if q and not signal[t]:
                goal[5]+=max(0.,min(last[5]-goal[5],x1.CAPS[0]-goal[x1.EQ].sum(),1.-goal.sum()))
        assert goal.min()>=-1e-12 and goal.sum()<=1.+1e-10
        orders[t]=goal,nav*goal/m.closes[t]
        schedule[t+1]=t
    if mode=='regular':
        target(m.start-1)
    else:
        orders=packets
        schedule={t+2:t for t in packets}
    max_residual=0.
    for t in range(m.start,len(m.dates)):
        o,c=m.opens[t],m.closes[t]
        before=nav
        cash_ret=cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
        cash+=cash_ret
        pnl=shares*(o-m.closes[t-1])
        cost=notional=0.
        signal_date=''
        ddq=0.
        action=schedule.get(t)
        if action is not None:
            goal,desired=orders[action]
            signal_date=m.dates[action]
            if mode==MODES[2]:
                desired=before*goal/m.closes[t-1]
            bought,cash,notional,cost=engine.fill(shares,cash,desired,o,rate,rate,False)
            delt=(bought-shares)*o
            ddq=delt[5]
            assert abs(cost-(abs(delt).sum()+abs(delt.sum()))*rate)<5e-9
            shares=bought
        carry=cash*(m.bill_close[t]/m.bill_open[t]-1.)
        cash+=carry
        pnl+=shares*(c-o)
        nav=float(cash+shares@c)
        max_residual=max(max_residual,abs(nav-before-(pnl.sum()+cash_ret+carry-cost)))
        assert nav>0. and cash>=0. and shares.min()>=0. and max_residual<1e-7
        holds=shares*c/nav
        logs.append([m.dates[t],nav,cash,notional/before,cost,signal_date,ddq,*holds,cash/nav])
        if mode=='regular':
            target(t)
    f=pd.DataFrame(logs,columns=['date','nav','cash','turnover','cost','signal_date','QQQ_open_net_trade_USD',*['w_'+a for a in ASSETS]])
    np.testing.assert_allclose(f[['w_'+a for a in ASSETS]].sum(axis=1),1.,atol=3e-12,rtol=0.)
    return f,orders,max_residual


def cash_match(m,book,guard,target):
    def make(level):
        res={t:w.copy() for t,w in book.items()}
        for w in res.values():
            w[5]*=level
        return res
    lo,hi=0.,1.
    for _ in range(20):
        mid=(lo+hi)*.5
        f,*_=x1.replay(m,'STATIC',make(mid),guard,10)
        if f.w_QQQ.mean()<target:lo=mid
        else:hi=mid
    return make((lo+hi)*.5),(lo+hi)*.5


def execute(out):
    m,base,guard=x2.load_frozen()
    books,_,_=x1.construct(m,base.targets,guard)
    b=books['A4']
    q=pd.Series(m.closes[:,5])
    sma=q.rolling(200).mean()
    signal=pd.Series(np.where(q.lt(sma),1.,np.where(q.gt(sma),0.,np.nan))).ffill().fillna(0.).to_numpy(dtype=bool)
    assert np.isfinite(sma.iloc[m.start-1])
    v,_,_=variant(m,b,guard,signal,10)
    direct,fraction=cash_match(m,b,guard,v.w_QQQ.mean())
    comparisons={}
    reconciled=[]
    for fee in FEE:
        for k,book in [('A4',b),('STATIC',direct),('SPY',books['SPY'])]:
            f,_,packets,_=x1.replay(m,k,book,guard,fee)
            comparisons[k,fee,'regular']=f
            if k!='SPY':
                for mode in MODES[1:]:
                    comparisons[k,fee,mode]=x1.replay(m,k,book,guard,fee,mode,packets=packets)[0]
        f,packets,r=variant(m,b,guard,signal,fee)
        comparisons['MA200',fee,'regular']=f
        reconciled.append(dict(bps=fee,mode='regular',max_wealth_residual=r))
        for mode in MODES[1:]:
            f,_,r=variant(m,b,guard,signal,fee,mode,packets)
            comparisons['MA200',fee,mode]=f
            reconciled.append(dict(bps=fee,mode=mode,max_wealth_residual=r))
    original=pd.read_csv(x2.X1/'daily_ledger_10bp.csv.gz',usecols=['route','tier','mode','nav','cost','date'])
    rows=original.query('route == "A4" and tier == "Raw" and mode == "regular"').reset_index(drop=True)
    basecase=comparisons['A4',10,'regular']
    assert rows.date.equals(basecase.date)
    np.testing.assert_allclose(rows[['nav','cost']],basecase[['nav','cost']],rtol=0.,atol=5e-8)
    prefix=[]
    for cutoff in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(cutoff)+1
        keys=('dates','opens','closes','log_index','returns','bill_open','bill_close','cash_returns','elapsed')
        short=x2.replace(m,**{key:getattr(m,key)[:end] for key in keys},month_ends=tuple(t for t in m.month_ends if t<end))
        ref_short,_,_=x1.construct(short,base.targets,guard[:end])
        masked=pd.Series(short.closes[:,5])
        mean=masked.rolling(200).mean()
        short_signal=pd.Series(np.where(masked.lt(mean),1.,np.where(masked.gt(mean),0.,np.nan))).ffill().fillna(0.).to_numpy(dtype=bool)
        matched,_,_=variant(short,ref_short['A4'],guard[:end],short_signal,10)
        np.testing.assert_allclose(matched.nav,v.nav.iloc[:len(matched)],rtol=0.,atol=2e-7)
        prefix.append(dict(through=cutoff,days=len(matched)))
    js(out/'baseline_and_accounting_check.json',dict(status='PASS',sessions=len(rows),x1_A4_error_USD=float(abs(rows.nav-basecase.nav).max()),
        max_QQQ_match_residual=float(abs(comparisons['STATIC',10,'regular'].w_QQQ.mean()-v.w_QQQ.mean())),
        fixed_QQQ_fraction=fraction,capital_checks=reconciled,prefix_checks=prefix))
    csv(out/'signals.csv',pd.DataFrame(dict(date=m.dates,QQQ_close=q,QQQ_SMA200=sma,below=signal)).iloc[m.start-1:])
    return comparisons,m,signal,fraction


def analyse(out,runs,m,signal,frac):
    d,windows=slices(m)
    price=m.cash_returns[m.start:]
    rows=[]
    uncertainty=[]
    for fee in FEE:
        spy=metrics.returns(runs['SPY',fee,'regular'])
        for mode in MODES:
            returns={k:metrics.returns(runs[k,fee,mode]) for k in IDS}
            floor=min(returns,key=lambda k:returns[k].std(ddof=1))
            for k in IDS:
                r=returns[k]
                f=runs[k,fee,mode]
                _,scale,_=metrics.match_scales(r,returns[floor],price)
                equal=price+scale*(r-price)
                if fee==10 and mode=='regular' and k=='MA200':
                    for base in ('A4','STATIC'):
                        _,scale0,_=metrics.match_scales(returns[base],returns[floor],price)
                        x=price+scale0*(returns[base]-price)
                        for block in (21,63,126):
                            for metric,draws in paired_blocks(equal,x,block,years(d),details=True).items():
                                lo,hi=np.quantile(draws,[.025,.975])
                                uncertainty.append(dict(reference=base,block=block,metric=metric,lo=lo,hi=hi,draws=len(draws)))
                for label,(mask,_) in windows.items():
                    ans=metrics.risk_metrics(r[mask],price[mask],years(d[mask]))
                    scaled=metrics.risk_metrics(equal[mask],price[mask],years(d[mask]))
                    up,down=captures(d[mask],r[mask],spy[mask])
                    rows.append(dict(route=k,bps=fee,mode=mode,window=label,**ans,equal_cagr=scaled['cagr'],equal_mdd=scaled['max_drawdown'],
                                     equal_volatility=scaled['volatility'],QQQ=f.w_QQQ[mask].mean(),BIL=f.w_BIL[mask].mean(),
                                     turnover=f.turnover[mask].sum()/years(d[mask]),cost=f.cost[mask].sum(),up_capture=up,down_capture=down))
    result=pd.DataFrame(rows)
    main=result.query('window == "全期" and bps == 10 and mode == "regular"').set_index('route')
    csv(out/'comparison.csv',result)
    csv(out/'bootstrap.csv',uncertainty)
    ledger=pd.concat([runs[k,10,'regular'].assign(route=k) for k in IDS],ignore_index=True)
    csv(out/'daily_ledger_10bp.csv.gz',ledger)
    exposed=signal[m.start-1:-1]
    toggles=np.diff(np.r_[False,exposed,False].astype(int))
    events=[]
    r=metrics.returns(runs['MA200',10,'regular'])
    ref=metrics.returns(runs['A4',10,'regular'])
    raw=m.returns[m.start:,5]
    compound=lambda seq:float(np.prod(1.+seq)-1.)
    for start,end in zip(np.flatnonzero(toggles==1),np.flatnonzero(toggles==-1),strict=True):
        active=slice(start,end)
        events.append(dict(start=d.iloc[start],last_protection_day=d.iloc[end-1],
            restoration_day=d.iloc[end] if end<len(d) else '',sessions=end-start,
            short_whipsaw=end-start<=5,QQQ_price_total=compound(raw[active]),
            candidate_net=compound(r[active]),A4_net=compound(ref[active]),
            net_protection_delta=compound(r[active])-compound(ref[active]),
            QQQ_attribution_scope='same marked return window; no independent trade return'))
    events=pd.DataFrame(events)
    csv(out/'protection_events.csv',events)
    report=dict(version=VERSION,static_target_fraction=frac,signal_days=int(exposed.sum()),sessions=len(d),
         events=len(events),short_events=int(events.short_whipsaw.sum()),
         protection_windows_with_positive_delta=int(events.net_protection_delta.gt(0.).sum()),
         results=main[['cagr','max_drawdown','daily_es95','turnover','cost','QQQ','BIL','equal_cagr','equal_mdd','equal_volatility']].to_dict('index'))
    js(out/'result.json',report)
    md(out/'evidence_index.md','\n'.join([
        '# A4 × QQQ MA200 单规则诊断','',
        f'冻结策略版本 `{VERSION}`。等敞口固定对照按 QQQ 日均实际仓位配平。所有区间为已见历史。',
        '',f'继承 [X2 证据与离线复现包](https://github.com/chengquansen-comments/Quant/blob/{SOURCE}/reports/research/all-weather-excess-return/x2-feasibility/evidence_index.md)。',
        '','解压 X2 的离线复现包，将本提交同名工具复制到其 tools/market，再运行以下命令。','',
        '```sh','python -m tools.market.all_weather_qqq_ma200','```','',
        *[f'- [{name}]({name})' for name in ['protocol.json','result.json','comparison.csv','bootstrap.csv','daily_ledger_10bp.csv.gz',
          'signals.csv','protection_events.csv','baseline_and_accounting_check.json','manifest.sha256.json']],
        '- [诊断源码](../../../../tools/market/all_weather_qqq_ma200.py)']))
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',
        files={p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='manifest.sha256.json'},
        source={'tools/market/all_weather_qqq_ma200.py':sha(Path(__file__))}))
    print(json.dumps(report,ensure_ascii=False),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--freeze-only',action='store_true')
    args=p.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    freeze(out)
    if not args.freeze_only:
        analyse(out,*execute(out))

if __name__=='__main__':
    main()
