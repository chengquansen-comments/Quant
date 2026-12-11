"""Fixed-budget AW-X equity research using the frozen all-weather input panel."""
import argparse
from dataclasses import replace
import gzip
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from tools.market import all_weather_dest0 as dest0
from tools.market.all_weather_stage1r import csv,js,md,s,sha
from tools.market.all_weather_v21 import engine,metrics,pipe_a
from tools.market.all_weather_v30.core import erc


ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/research/all-weather-excess-return/x1-qqq'
SOURCE=ROOT/'data/local/ai_all_weather/market/raw/QQQ.json.gz'
FROZEN='d16b1de86f664205d8efbaa2387141f277ffab94'
PARENT='8b842ead8213883e41ecd462268eede9e873d518'
VERSION='AW-X@1.0.0'
BASE='ERC100-M4375@1.2.0'
ASSETS=(*engine.SYMBOLS,'QQQ','BIL')
EQ=[0,5]
GROUPS=np.array([0,1,1,2,3,0])
CAPS=s.leg.CAPS
COSTS=(5,10,20)
CANDIDATES=tuple(f'A{i}' for i in range(7))
BENCHMARKS=('SPY','QQQ','BAL50','SPY10','QQQ10','SPY40')
MATCHES=tuple(f'{kind}-{k}' for k in CANDIDATES[1:] for kind in ('CAP','RC'))
IDS={k:(BASE if k=='A0' else f'aw-x1-{k.lower()}@1.0.0') for k in (*CANDIDATES,*BENCHMARKS,*MATCHES)}
MODES=('regular','delay_frozen_shares','delay_resize_frozen_target')
CORE=np.array([.25,.15,.10,.25,.25])
SEED=20261211


def freeze_data(out,original,path):
    normalized=out/'qqq_normalized_panel.csv.gz'
    summary=out/'data_manifest.json'
    if not path.is_file():
        z=json.loads(summary.read_text('utf-8'))
        assert sha(normalized)==z['qqq_normalized_sha256']
        return pd.read_csv(normalized,float_precision='round_trip')
    source=json.loads(gzip.decompress(path.read_bytes()))['chart']['result'][0]
    assert source['meta']['symbol']=='QQQ' and source['meta']['instrumentType']=='ETF'
    days=pd.to_datetime(source['timestamp'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
    q=source['indicators']['quote'][0]
    adj=np.array(source['indicators']['adjclose'][0]['adjclose'],dtype=float)
    frame=pd.DataFrame(dict(date=days,**q,adjusted=adj)).set_index('date')
    assert frame.index.is_unique
    dates=original.dates
    cal=xc.get_calendar('XNYS')
    assert cal.sessions_in_range(dates[0],dates[-1]).strftime('%Y-%m-%d').tolist()==list(dates)
    row=frame.reindex(dates)
    fields=row[['low','open','close','high','adjusted','volume']]
    bad=~np.isfinite(fields).all(axis=1)|(fields<=0).any(axis=1)|row.low.gt(row[['open','close']].min(axis=1))|row.high.lt(row[['open','close']].max(axis=1))
    if bad.any():
        raise ValueError('X1-QQQ missing or invalid raw XNYS rows: '+str(row.index[bad].to_list()))
    if original.start<211:
        raise ValueError('insufficient common covariance and momentum warm-up')
    factor=row.adjusted/row.close
    panel=pd.DataFrame(dict(date=dates,open_index=row.open.to_numpy()*factor.to_numpy()/row.adjusted.iloc[0],
                           close_index=row.adjusted.to_numpy()/row.adjusted.iloc[0]))
    events=[]
    for kind,items in source.get('events',{}).items():
        for obj in items.values():
            date=pd.Timestamp(obj['date'],unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
            events.append(dict(date=date,event=kind,amount=obj.get('amount'),ratio=obj.get('splitRatio'),used_as_reconciliation=True))
    action=pd.DataFrame(events).sort_values(['date','event'])
    active=action[action.date.isin(dates)]
    assert len(active[active.event.eq('splits')])==0,'split inside common panel requires explicit reconciliation'
    # In the vendor series the ratio is piecewise-constant up to storage precision.
    jumps=factor.pct_change()
    jump_dates=set(jumps.index[jumps.abs()>1e-5])
    source_events=set(active[active.event.isin(['dividends','capitalGains'])].date)
    assert jump_dates<=source_events,(jump_dates-source_events)
    common=pd.read_csv(ROOT/'data/local/ai_all_weather/market/prices.csv',usecols=['date','symbol','open','close'])
    companion=common[common.symbol.eq('QQQ')].set_index('date').reindex(dates)
    np.testing.assert_allclose(companion.close,row.adjusted,atol=2e-4,rtol=2e-7)
    np.testing.assert_allclose(companion.open,row.open*factor,atol=2e-4,rtol=2e-7)
    csv(out/'qqq_corporate_actions.csv',action)
    csv(normalized,panel)
    data=dict(status='PASS',assets=ASSETS,market_source=path.relative_to(ROOT).as_posix(),local_receipt_sha256=sha(path),
       qqq_normalized_sha256=sha(normalized),original_panel_sha256=sha(s.FROZEN/'normalized_total_return_panel.csv.gz'),
       raw_date_range=[frame.index.min(),frame.index.max()],raw_rows=len(frame),common_panel=[dates[0],dates[-1]],
       warmup_sessions=original.start,comparison_dates=[dates[original.start],dates[-1]],comparison_sessions=len(dates)-original.start,
       duplicate_dates=0,missing_or_invalid=0,corporate_actions_in_common=active.event.value_counts().to_dict(),
       split_events_before_common=sum(action.event.eq('splits')&action.date.lt(dates[0])),
       adjustment_step_without_distribution=len(jump_dates-source_events),
       formula='Yahoo split-adjusted quoted open times dividend total-return close/quoted close. Normalize both by first adjusted close. Distributions and splits reconcile factors; do not add a second cash distribution.',
       visibility='Exchange local XNYS dates. Relative returns of observed bars only. Restated total-return estimates and synthetic adjusted share units, with previous close signal and next real regular open ratio.',
       raw_local_used_only=True)
    js(summary,data)
    return pd.read_csv(normalized,float_precision='round_trip')


def prepare(out,source):
    old,baseline,guard,_,_=s.frozen()
    stage0,stage1,orders,_=dest0.inputs()
    anchors,results=dest0.replay_existing(old,{'D1':baseline},stage0,stage1,orders)
    q=freeze_data(out,old,source)
    assert q.date.tolist()==old.dates
    before=old.month_ends[0]
    assert before==old.start-1
    op=np.c_[old.opens,q.open_index]
    cl=np.c_[old.closes,q.close_index]
    m=replace(old,symbols=ASSETS[:-1],opens=op,closes=cl,log_index=np.log(cl),
              returns=np.r_[np.zeros((1,6)),cl[1:]/cl[:-1]-1.])
    js(out/'baseline_reproduction.json',dict(status='PASS',baseline=BASE,source=FROZEN,sessions=4654,targets=223,checks=results))
    return m,old,baseline,guard[:,4],anchors


def freeze_protocol(out):
    strategy=dict(A0='原冻结基线',A1='QQQ替代SPY',A2='外层股票组，SPY与QQQ固定各半',A3='外层股票组，SPY与QQQ内层ERC',
       A4='A2外层，组内相对动量',A5='SPY和QQQ独立入池，各12.5%风险预算',
       A6='SPY和QQQ独立入池，各20%风险预算',SPY='SPY买入持有',QQQ='QQQ买入持有',
       BAL50='SPY/QQQ固定50/50，每月再平衡',SPY10='90%旧目标+10pp SPY',
       QQQ10='90%旧目标+10pp QQQ',SPY40='只用SPY，40%股票目标风险预算')
    strategy.update({k:('用SPY替换QQQ并匹配'+('目标股票资金' if k.startswith('CAP') else '目标股票Euler风险份额')) for k in MATCHES})
    cap_prose='目标和风控保持原50%股票、65%国债、30%黄金、30%商品组上限。50/50及单资产买入持有为外部基准。固定10pp两组使用共同可行额度min(10pp,(50%-原股票权重)/(1-原股票权重))并同比例融资。实际交易漂移单独记录。'
    p=dict(version=VERSION,stage='X1-QQQ',baseline=BASE,past_closure=PARENT,frozen_input=FROZEN,
      history=['2008-06-02','2026-11-30'],costs_bps=COSTS,mode=MODES,assets=ASSETS,
      windows=s.old.WINDOWS,variants=IDS,descriptions=strategy,seed=SEED,bootstrap_blocks=[63,21,126],bootstrap_draws=2000,
      budget_A5=[.125,.15,.10,.25,.25,.125],budget_A6=[.20,.12,.08,.20,.20,.20],
      original_parameters=dict(covariance_days=210,diagonal_shrink=.25,base_momentum=.4375,momentum_end_lag=21,
              momentum_start_lag=210,TLT_GLD_cap=.05,RV_reference_days=126,RV_vol_days=63,RV_max=.10,DBC_MA=[20,120],DBC_cut=.5),
      A4='用210日至21日相对累计收益决定较强一腿。相对较强资产乘1.4375，较弱乘0.5625，归一为1。双正或双负按二者相对排序，完全相等时50/50。A2外层完全保持，A4组内零和。',
      hierarchy='仅作外层输入的股票组影子总回报。到达新月首个常规开盘先标记旧持仓隔夜变动，再按昨收确定的内层目标换仓，此后按持仓漂移计价。预热首期50/50，A3满210日后才允许按过去协方差/等预算更新。它不依赖外层资金或未来信息。实际组合逐腿支付费用。',
      RV10='原126日超BIL、63日样本波动，同时前2且为正，稳定排序按原五腿顺序并在尾部加QQQ。按同样10pp上限、同组资本约束和未选腿融资。组内版本仍只排名五组。',
      cap=cap_prose,capital_control='每个候选的月度目标按同样股票总资金与其他资产组合构造SPY对照。此前组合实际漂移不做同日反向拟合。实际平均及逐日偏离均登记。',
      rc_control='候选当时210日收缩协方差含BIL。SPY对照保持非股资产组相对比例和BIL目标，用可行资本范围内的SPY权重求解当月股票Euler份额。若无解，报告最接近可行端点和残差。',
      risk='事后通过BIL降风险到共同最小实现波动，不用杠杆。事前各组用自身常规成交影子252日已知净收益估波，仅向下缩放以8%为限，按月重算实际净值和费用，预热不足不缩放。',
      buy_hold='沿用冻结Stage 0买入持有强基准：前收盘冻结满仓目标，首个常规开盘按可用现金及当时开盘价下单，从实际成交扣除交易和BIL费用。QQQ使用同法，其后持有不调仓。仅机械股数按开盘转换，候选和其他组合均保持前收盘股数。',
      execution='正常时冻结月末收盘目标和委托股数，下一常规开盘成交。延迟一开盘分别冻结原股数及按延迟前收盘重算原目标股数。月中DBC变动只交易所需增减，费用按原含BIL账本。',
      comparison='一级按SPY持有及最大回撤15.7748%、20bp、两分段、尾部风险；二级至少0.30pp、同资金SPY正增益、20bp、两分段、两类延迟、剔除最大收益年。63日同风险CAGR区间跨零最多PROVISIONAL。',
      no_optimization=True,no_new_assets_beyond_QQQ=True,no_leverage=True,history_class='已见历史')
    file=out/'protocol.json'
    if file.is_file():assert json.loads(file.read_text('utf-8'))==json.loads(json.dumps(p,default=lambda x:x.item()))
    else:js(file,p)
    csv(out/'strategy_matrix.csv',[dict(route=k,version=IDS[k],definition=v) for k,v in strategy.items()])
    return p


def month_ends(dates):
    return [j for j in range(len(dates)-1) if dates[j][:7]!=dates[j+1][:7]]


def inner_mix(m):
    fixed={j:np.array([.5,.5]) for j in month_ends(m.dates)}
    risk={j:(erc(pipe_a.estimate(m.returns[:,EQ],j),[.5,.5]) if j>=210 else w) for j,w in fixed.items()}
    signal={}
    for j in m.month_ends:
        trend=m.log_index[j-21,EQ]-m.log_index[j-210,EQ]
        skew=.4375*np.sign(trend[0]-trend[1])
        signal[j]=np.array([.5*(1.+skew),.5*(1.-skew)])
    return fixed,risk,signal


def sleeve_market(m,weights):
    o,c=m.opens[:,EQ],m.closes[:,EQ]
    opens=np.empty(len(o))
    closes=np.empty(len(o))
    shares=.5/c[0]
    opens[0]=closes[0]=1.
    for j in range(1,len(o)):
        opens[j]=shares@o[j]
        if j-1 in weights:
            shares=opens[j]*weights[j-1]/o[j]
        closes[j]=shares@c[j]
    series=np.c_[closes,m.closes[:,1:5]]
    return replace(m,opens=np.c_[opens,m.opens[:,1:5]],closes=series,log_index=np.log(series),
                   returns=np.r_[np.zeros((1,5)),series[1:]/series[:-1]-1.],symbols=engine.SYMBOLS)


def expand(w,split):
    return np.r_[w[0]*split[0],w[1:5],w[0]*split[1]]


def capped(w):
    group=np.bincount(GROUPS,weights=w,minlength=4)
    out=np.zeros(4)
    left=np.ones(4,dtype=bool)
    while left.any():
        proposal=group[left]*(1.-out.sum())/group[left].sum()
        binds=np.flatnonzero(left)[proposal>CAPS[left]]
        if not len(binds):
            out[left]=proposal
            break
        out[binds]=CAPS[binds]
        left[binds]=False
    return w*(out/group)[GROUPS]


def tilt_six(w,eligible):
    funding=w[~eligible].sum()
    if not eligible.any() or funding<=0.:
        return w.copy()
    add=eligible*np.minimum(.1,funding)/eligible.sum()
    for g in np.unique(GROUPS[eligible]):
        selected=GROUPS==g
        want=add[selected].sum()
        if want>0.:
            add[selected]*=min(1.,max(0.,CAPS[g]-w[selected].sum())/want)
    result=w+add
    result[~eligible]*=1.-add.sum()/funding
    return result


def relative_book(m,budget,guard):
    steps={}
    obs=s.rv.observations(m,126)
    for t in m.month_ends:
        cov=pipe_a.estimate(m.returns,t)
        parity=erc(cov,budget)
        cap_weights=capped if len(budget)==6 else dest0.RP.cap_weights
        core=cap_weights(parity)
        trend=np.sign(m.log_index[t-21]-m.log_index[t-210])
        mom=cap_weights(core*(1.+.4375*trend))
        after=mom.copy()
        shift=min(.05,after[1],max(0.,.30-after[3]))
        after[1]-=shift
        after[3]+=shift
        elig=s.rv.candidates(obs[t],'relative_high_vol')
        elig[4]&=not guard[t]
        target=(tilt_six(after,elig) if len(budget)==6 else s.rv.tilt(after,elig,.10))
        steps[t]=(np.stack((core,mom,after,target)),elig,obs[t])
    return steps


def rc(w,c):
    product=w*(c@w)
    return product/product.sum()


def capital_control(w):
    target=w.copy()
    target[0]+=target[5]
    target[5]=0.
    return target


def risk_control(w,covar):
    desired=rc(np.r_[w,1.-w.sum()],covar)[EQ].sum()
    other=w[1:5]
    available=w.sum()
    total=other.sum()
    assert total>0.
    groups=np.array([other[:2].sum(),other[2],other[3]])/total
    lower=max(0.,available-np.min(CAPS[1:]/groups))
    upper=min(available,CAPS[0])
    def target(x):
        return np.r_[x,other*(available-x)/total,0.]
    def distance(x):
        z=target(x)
        return rc(np.r_[z,1.-z.sum()],covar)[0]-desired
    a,b=distance(lower),distance(upper)
    if a*b<0.:
        for _ in range(48):
            mid=(lower+upper)*.5
            if distance(mid)*a>0.:
                lower=mid
            else:
                upper=mid
        x=(lower+upper)*.5
    else:
        x=lower if abs(a)<abs(b) else upper
    return target(x),desired,distance(x)


def construct(m,baseline,guard):
    fixed,inner,signal=inner_mix(m)
    markets={'A0':replace(m,returns=m.returns[:,:5],log_index=m.log_index[:,:5]),
             'A1':replace(m,returns=m.returns[:,[5,1,2,3,4]],log_index=m.log_index[:,[5,1,2,3,4]]),
             'A2':sleeve_market(m,fixed),'A3':sleeve_market(m,inner),'A5':m,'A6':m,'SPY40':m}
    markets['A4']=markets['A2']
    books={}
    decision=[]
    covariances={t:pipe_a.estimate(np.c_[m.returns,m.cash_returns],t) for t in m.month_ends}
    for key,mm in markets.items():
        budgets={'A5':np.array([.125,.15,.10,.25,.25,.125]),'A6':np.array([.20,.12,.08,.20,.20,.20])}
        kmarket=markets['A0'] if key=='SPY40' else mm
        steps=relative_book(kmarket,budgets.get(key,CORE if key!='SPY40' else CORE*np.array([1.6,.8,.8,.8,.8])),guard)
        book={}
        for t,(layers,eligible,obs) in steps.items():
            q={'A0':np.array([1.,0.]),'A1':np.array([0.,1.]),'A2':fixed.get(t,np.array([.5,.5])),
               'A3':inner.get(t,erc(pipe_a.estimate(m.returns[:,EQ],t),[.5,.5])),
               'A4':signal[t],'SPY40':np.array([1.,0.])}.get(key)
            w=np.stack([expand(x,q) for x in layers]) if q is not None else layers
            if key=='A0':
                np.testing.assert_allclose(w[-1,:5],baseline[t],atol=3e-13,rtol=0.)
            book[t]=w[-1]
            after=w[-1].copy()
            after[4]*=.5 if guard[t] else 1.
            tags=(('SPY','QQQ')[key=='A1'],*ASSETS[1:5]) if key in ('A0','A1','SPY40') else (
                   ('Equity',*ASSETS[1:5]) if key in ('A2','A3','A4') else ASSETS[:-1])
            decision.append(dict(route=key,date=m.dates[t],group_return_basis='shadow_monthly' if key in ('A2','A3','A4') else 'individual_etf',
               inner_SPY=float(q[0]) if q is not None else after[0]/(after[0]+after[5]),target_equity=after[EQ].sum(),
               target_equity_risk_share=rc(np.r_[after,1.-after.sum()],covariances[t])[EQ].sum(),
               RV10_eligible='|'.join(np.array(tags)[eligible]),RV10_winners=int(eligible.sum()),
               **{f'rank_momentum_{a}':int(obs[2][j]) for j,a in enumerate(tags)},
               **{f'rank_vol_{a}':int(obs[3][j]) for j,a in enumerate(tags)},
               **{f'{phase}_{a}':x[j] for phase,x in zip(('erc','momentum','gold','rv10','dbc'),[*w,after],strict=True)
                  for j,a in enumerate(ASSETS[:-1])}))
        books[key]=book
    for k in ('SPY','QQQ','BAL50','SPY10','QQQ10'):
        result={}
        for t in m.month_ends:
            if k in ('SPY','QQQ') and t!=m.start-1:
                continue
            w=np.zeros(6)
            if k in ('SPY','QQQ','BAL50'):
                w[EQ]={'SPY':[1.,0.],'QQQ':[0.,1.],'BAL50':[.5,.5]}[k]
            else:
                original=books['A0'][t]
                size=min(.1,max(0.,(.50-original[0])/(1.-original[0])))
                w=original*(1.-size)
                w[0 if k=='SPY10' else 5]+=size
            result[t]=w
        books[k]=result
    matches=[]
    for case in CANDIDATES[1:]:
        books['CAP-'+case]={t:capital_control(w) for t,w in books[case].items()}
        adjusted={}
        for t,w in books[case].items():
            x=w.copy()
            x[4]*=.5 if guard[t] else 1.
            z,desired,residual=risk_control(x,covariances[t])
            z[4]*=2. if guard[t] else 1.
            adjusted[t]=z
            matches.append(dict(route=case,date=m.dates[t],before_drift_stock_budget=w[EQ].sum(),
                equity_target_Euler=desired,target_Euler_residual=residual,RC_equity_target=z[0]))
        books['RC-'+case]=adjusted
    for name,book in books.items():
        for t,w in book.items():
            c=w.copy()
            if guard[t]:
                c[4]*=.5
            if name not in ('SPY','QQQ','BAL50'):
                assert np.all(np.bincount(GROUPS,weights=c,minlength=4)<=CAPS+1e-10),(name,t,w)
            assert (c>=0.).all() and c.sum()<=1.+1e-10,(name,t,w)
    return books,pd.DataFrame(decision),pd.DataFrame(matches)


def replay(m,k,book,guard,fee,mode='regular',packets=None,scale=None):
    rate=fee/1e4
    units=np.zeros(6)
    wallet=previous=engine.CAPITAL
    pending={}
    opening=None
    history=[]
    fills=[]
    targets={}
    hold=np.zeros(6)
    def enqueue(t):
        nonlocal opening
        if t in book:
            multiplier=scale.get(t,1.) if scale is not None else 1.
            opening=book[t]*multiplier
            w=opening.copy()
            if guard[t]:
                w[4]*=.5
        elif guard[t]!=guard[t-1] and opening[4]>0.:
            w=hold.copy()
            if guard[t]:
                w[4]=min(w[4],opening[4]*.5)
            else:
                w[4]+=max(0.,min(opening[4]-w[4],CAPS[3]-w[4],1.-w.sum()))
        else:
            return
        assert np.isfinite(w).all() and w.min()>=-1e-10 and w.sum()<=1.+1e-9
        targets[t]=(w,previous*w/m.closes[t])
        pending[t+1]=t
    if mode=='regular':
        enqueue(m.start-1)
    else:
        pending={t+2:t for t in packets}
        targets=packets
    residual=0.
    for t in range(m.start,len(m.dates)):
        o=m.opens[t]
        c=m.closes[t]
        cash_pnl=wallet*(m.bill_open[t]/m.bill_close[t-1]-1.)
        wallet+=cash_pnl
        pnl=units*(o-m.closes[t-1])
        charge=notional=0.
        tick=pending.get(t)
        if tick is not None:
            goal,desired=targets[tick]
            if mode=='regular' and scale is None and k in ('SPY','QQQ'):
                desired=wallet*goal/o
                targets[tick]=(goal,desired)
            if mode==MODES[2]:
                desired=previous*goal/m.closes[t-1]
            new,wallet,notional,charge=engine.fill(units,wallet,desired,o,rate,rate,False)
            trades=(new-units)*o
            np.testing.assert_allclose(charge,(np.abs(trades).sum()+abs(trades.sum()))*rate,atol=5e-9,rtol=0.)
            fills.append((m.dates[tick],m.dates[t],charge,notional,*goal,*desired,*(new-units)))
            units=new
        inner=wallet*(m.bill_close[t]/m.bill_open[t]-1.)
        wallet+=inner
        cash_pnl+=inner
        pnl+=units*(c-o)
        equity=float(wallet+units@c)
        residual=max(residual,abs(equity-previous-pnl.sum()-cash_pnl+charge))
        assert wallet>=0. and equity>0. and units.min()>=0. and residual<1e-7
        hold=units*c/equity
        history.append((m.dates[t],t,equity,charge,notional/previous,wallet,cash_pnl,
                    m.dates[tick] if tick is not None else '',*hold,wallet/equity,*pnl))
        previous=equity
        if mode=='regular':
            enqueue(t)
    nav=pd.DataFrame(history,columns=['date','t','nav','cost','turnover','cash','reserve_pnl','signal_date',
                                       *['w_'+a for a in ASSETS],*['pnl_'+a for a in ASSETS[:-1]]])
    named=[f'{x}_{a}' for x in ('target','planned_shares','shares_delta') for a in ASSETS[:-1]]
    executions=pd.DataFrame(fills,columns=['signal_date','execution_date','fee','notional',*named])
    assert executions.execution_date.is_unique and nav.cash.min()>=0.
    np.testing.assert_allclose(nav[['w_'+a for a in ASSETS]].sum(axis=1),1.,rtol=0.,atol=3e-12)
    assert abs(executions.fee.sum()-nav.cost.sum())<1e-7
    picks={d:t for t,d in enumerate(m.dates)}
    assert (executions.execution_date.map(picks)-executions.signal_date.map(picks)==(1 if mode=='regular' else 2)).all()
    return nav,executions,targets,residual


def scenarios(m,books,guard,anchors):
    data={}
    ledger=[]
    forecast=[]
    archived_spy=pd.read_csv(dest0.S1/'all_daily_nav.csv.gz')
    for k,b in books.items():
        for fee in COSTS:
            raw,orders,packets,res=replay(m,k,b,guard,fee)
            data[k,fee,'Raw','regular']=(raw,orders,res)
            if k=='A0':
                frozen,old_orders=anchors['D1',fee]
                np.testing.assert_allclose(raw.nav,frozen.nav,atol=2e-7,rtol=0.)
                np.testing.assert_allclose(raw.cost,frozen.cost,atol=5e-9,rtol=0.)
                assert raw.signal_date.equals(frozen.signal_date)
                assert orders.signal_date.equals(old_orders.signal_date)
            if k=='SPY':
                np.testing.assert_allclose(raw.nav,archived_spy[f'SPY_{fee}_0'],atol=2e-7,rtol=0.)
            rv=s.series_from_frame(raw,m)*np.sqrt(252.)
            scale={t:min(1.,.08/rv[t]) if np.isfinite(rv[t]) and rv[t]>0. else 1. for t in m.month_ends}
            book=b if k not in ('SPY','QQQ') else {t:next(iter(b.values())) for t in m.month_ends}
            ante,ante_orders,ante_packets,ante_res=replay(m,k,book,guard,fee,scale=scale)
            data[k,fee,'ExAnte8','regular']=(ante,ante_orders,ante_res)
            for t,x in scale.items():
                forecast.append(dict(route=k,bps=fee,date=m.dates[t],trailing252_annualized=rv[t],risk_cap_scalar=x))
            for mode in MODES[1:]:
                for tier,pp in [('Raw',packets),('ExAnte8',ante_packets)]:
                    x,y,_,q=replay(m,k,book,guard,fee,mode,packets=pp)
                    data[k,fee,tier,mode]=(x,y,q)
        print('Ledger verified',k,flush=True)
    for (k,bps,tier,mode),(f,o,res) in data.items():
        ledger.append(dict(route=k,bps=bps,tier=tier,mode=mode,session_count=len(f),fills=len(o),cash_min=f.cash.min(),
                           max_residual_usd=res,total_fees=f.cost.sum(),fees_reconciled=True))
    return data,pd.DataFrame(ledger),pd.DataFrame(forecast)


def prefix_checks(m,baseline,guard,data):
    results=[]
    for day in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(day)+1
        fields=('dates','opens','closes','log_index','returns','bill_open','bill_close','cash_returns','elapsed')
        part=replace(m,**{key:getattr(m,key)[:end] for key in fields},month_ends=tuple(t for t in m.month_ends if t<end))
        books,_,_=construct(part,baseline,guard[:end])
        for k,b in books.items():
            raw,_,signal,_=replay(part,k,b,guard,10)
            for mode in MODES:
                f=raw if mode=='regular' else replay(part,k,b,guard,10,mode,packets=signal)[0]
                target=data[k,10,'Raw',mode][0].iloc[:len(f)]
                np.testing.assert_allclose(f.nav,target.nav,atol=2e-7,rtol=0.)
                assert f.signal_date.equals(target.signal_date)
                results.append(dict(route=k,mode=mode,through=day,days=len(f),max_nav_residual_usd=float(abs(f.nav-target.nav).max())))
    return results


def register_priors(out):
    if (out/'prior_research_inventory.csv').is_file() and not SOURCE.is_file():
        return
    prior=[
      ('v3战略风险预算','data/local/market_research/classic_all_weather/risk-parity-v3_0_0/equity_budget.md','单SPY预算梯度、收益风险平衡；不含SPY/QQQ同组与同敞口'),
      ('v5风险收益前沿','data/local/market_research/classic_all_weather/risk-parity-v5_0_0/conclusions.md','原五条风险腿优化与SPY/BIL；本次不是同一ETF池'),
      ('I0工具筛选','reports/research/all-weather-instrument-selection/prior_research_inventory.csv','保留本地真实QQQ及成长风格冲突；旧IGV→QQQ起于2021且原组合不同'),
      ('AI旧替换','data/local/ai_all_weather/runs/v0.1.0/marginal.csv','IGV→QQQ在2021窗口，不可替代固定六腿基准的SPY→QQQ'),
      ('Z2收益理念','docs/策略数学引擎.md','复用可见性及风险管理层级，研究时钟、资产和母本不同'),
      ('QQQ SOXS研究','tools/soxs_template/weather_qqq_confirm2.py','科技股信号驱动半导体ETF；不同资产池、不同执行和目标'),
      ('Stage 0 SPY10','reports/research/all-weather-next-generation/stage0/protocol.json','原SPY10可复用其资金来源及结构；同一股票组约束下一并记录容量不足'),
      ('DEST-1 定稿','reports/research/all-weather-duration-capital-destination/dest-1/baseline_reproduction.json',
       '六腿原样、三档成本逐日复现；先复用冻结证据，再确认通用账本一致'),
    ]
    rows=[]
    for tag,path,detail in prior:
        file=ROOT/path
        if file.is_file() and path.endswith('marginal.csv'):
            assert pd.read_csv(file).astype(str).apply(lambda v:v.str.contains('SUB-IGV-QQQ',regex=False)).any().any()
        rows.append(dict(study=tag,path=path,sha256=sha(file) if file.is_file() else '',status='FOUND' if file.is_file() else 'MISSING_PATH',
                         comparison=detail))
    csv(out/'prior_research_inventory.csv',rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--source',type=Path,default=SOURCE)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    register_priors(out)
    protocol=freeze_protocol(out)
    m,old,baseline,guard,anchors=prepare(out,args.source)
    print('QQQ and A0 covered 4,654 common sessions',flush=True)
    if args.prepare:
        return
    books,detail,match=construct(m,baseline.targets,guard)
    csv(out/'hierarchical_allocation_audit.csv',detail)
    csv(out/'target_matching_audit.csv',match)
    data,audits,forecast=scenarios(m,books,guard,anchors)
    csv(out/'ledger_checks.csv',audits)
    csv(out/'ante_risk_signal.csv',forecast)
    csv(out/'prefix_checks.csv',prefix_checks(m,baseline.targets,guard,data))
    print('Prefix checks passed',flush=True)
    from tools.market import all_weather_awx1_analysis as analysis

    analysis.run(out,m,books,guard,data,detail,match,protocol)


if __name__=='__main__':
    main()
