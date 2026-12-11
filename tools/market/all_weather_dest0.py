"""DEST-0. Replay only explicitly archived routes and reconcile their actual paths."""
import argparse
from dataclasses import asdict, replace
from pathlib import Path
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import BASELINE, capture, csv, ev, js, s, sha, years
from tools.market.all_weather_v21 import engine, metrics, pipe_a

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/research/all-weather-duration-capital-destination'
S0=s.FROZEN
S1=s.OUT
REPORT=S0.parent
VERSION='AW-NG-DEST@1.0.0'
R1='e56aee0e01f7821ebf1567b5612b653063c6a7a7'
TIME='9578556a82036894a997bc5bee50297958a4492e'
TIME_CLOSED='f586971d78b0876d0180384b59f6dd19f4d52b93'
STAGE1_PIN='23c615af40a6d3562d9a0ab378cb73d95a206f73'
BASE0='74c87553eb82c3f0ee76da07819216d2618554c5'
I0='2c2e2e46ecda5581205ee1f0048167856803c4f7'
ASSETS=s.old.ASSETS
ROUTES={'D0':'G0','D1':'S0','ARCH-FIX-IEF5':'FIX-IEF5','ARCH-FIX-BIL5':'FIX-BIL5',
        'ARCH-S-CASH':'S-CASH','ARCH-S-CASH-WF':'S-CASH-WF'}
GUARD={'DBC':('MA',.50)}
P=s.old.PARAMS
RP=s.archive.frozen


def protocol(out):
    js(out/'protocol.json',dict(version=VERSION,stage='DEST-0',research_chain='all-weather-duration-capital-destination',
        time0_evidence=TIME,time0_closed=TIME_CLOSED,baseline=BASELINE,baseline_evidence=R1,
        stage1_original=STAGE1_PIN,window=[s.old.START,s.old.END],history='already seen',
        parameters=asdict(P),risk_budget=dict(zip(ASSETS[:-1],RP.BUDGET,strict=True)),
        assets=ASSETS,cost_bps=s.FEES,original_windows=s.old.WINDOWS,
        parent_spec='keep source data and original policy, next XNYS regular open',
        finite_archive_routes=ROUTES,missing_routes=['D2','D3'],
        scope='Replicate fixed prior paths only. Never build or execute D2 or D3, and no other size or allocation change.',
        expected_node='after original base momentum and capital caps; before RV10',
        common_dose='Reuse each actual D1 transfer of TLT (capped by 5pp, TLT availability and GLD room) in any future D2/D3 protocol. Do not simulate here.',
        causal_boundary='Marginal PnL is bookkeeping on archived paths. Additional IEF and proportional cash are contextual, not valid matches.',
        historical_dates='fixed windows from Stage 0, grouped nominal/real 21-session and D21 state from frozen MacroRisk archive; no new signals',
        risk_method='Daily actual held weights × 210-day diagonal-shrink covariance (includes BIL), Euler w_i(Cw)_i. Static 15/7/0.14 duration scale from v3 checked only as proxy.',
        fee_model='5, 10 and 20bp archived, annual gross turnover includes BIL financing where charged',
        future_scope='Only D0–D3 for separately authorized DEST-1',new_candidate_replays=False,new_market_data=False))


def inputs():
    expected=json.loads((REPORT/'stage1-recovery/frozen_input_receipt.json').read_text('utf8'))['files']
    routes=[S0/'all_variants_daily_nav.csv.gz',S0/'normalized_total_return_panel.csv.gz',
            S1/'all_daily_nav.csv.gz',S1/'orders_fills.csv.gz',S1/'gold_signals.csv',
            S1/'comparison.csv',S0/'regimes_daily.csv',REPORT/'macro-risk/macro_regime_daily.csv']
    for f in routes:
        assert sha(f)==expected[f.relative_to(ROOT).as_posix()]['sha256'],f
    return pd.read_csv(routes[0]),pd.read_csv(routes[2]),pd.read_csv(routes[3]),pd.read_csv(routes[4])


def market_books(m,base,guard,orders,archive_gold):
    d0=s.tuning.build(m,{'NO-GOLD':replace(P,gold_shift=0.)})['NO-GOLD'][0]
    raw={}
    gold={}
    dose={}
    extra={}
    shifted={}
    for t in m.month_ends:
        cov=pipe_a.estimate(m.returns,t)
        sign=np.sign(m.log_index[t-21]-m.log_index[t-210])
        core=RP.cap_weights(RP.risk_parity(cov))
        raw[t]=RP.cap_weights(core*(1.+P.momentum*sign))
        gold[t]=s.leg.stress.transfer(raw[t],'TLT',{'GLD':1.},P.gold_shift)
        dose[t]=float(raw[t][1]-gold[t][1])
        expected=archive_gold[(archive_gold.case=='G50')&(archive_gold.date==m.dates[t])].actual.iloc[0]
        np.testing.assert_allclose(dose[t],expected,atol=2e-11,rtol=0.)
        assert abs(dose[t]-min(.05,raw[t][1],max(0.,.30-raw[t][3])))<1e-11
        q=base.targets[t].copy()
        extra[t]=min(.05,q[1])
        q[1]-=extra[t]
        q[2]+=extra[t]
        shifted[t]=q
    ctx='ARCH-FIX-IEF5'
    ief=s.leg.build_protected(m,ctx,shifted,{'MA':guard},GUARD)
    zero=np.zeros(len(m.dates),dtype='int8')
    full=np.ones(len(m.dates))
    # Extract the old multiplier from the already-published target packet, without refitting.
    wanted=orders[(orders.case=='S-CASH')&(orders.bps==10)&(orders.delay==0)]
    first=wanted[wanted.signal_date.eq(m.dates[m.start-1])].iloc[0]
    inferred=1.-first.target_BIL
    step=.30/(2**14)
    cash=.70+round((inferred-.70)/step)*step
    assert abs(cash-inferred)<1e-11
    # The original WF rule changes its scale annually. Recover each original year's
    # scale from one month-end target packet, not from any new candidate cash fitting.
    wf=orders[(orders.case=='S-CASH-WF')&(orders.bps==10)&(orders.delay==0)].set_index('signal_date')
    yearscale={}
    for t in m.month_ends:
        date=m.dates[t]
        if date not in wf.index:
            continue
        v=base.targets[t].copy()
        if guard[t,4]:
            v[4]*=1.-P.dbc_cut
        ratio=(1.-float(wf.loc[date,'target_BIL']))/float(v.sum())
        if date[:4] in yearscale:
            assert abs(yearscale[date[:4]]-ratio)<2e-10
        else:
            yearscale[date[:4]]=ratio
    scale={'ARCH-FIX-BIL5':full*.95,'ARCH-S-CASH':full*cash,'ARCH-S-CASH-WF':s.scale_monthly(
             m,{t:yearscale[m.dates[t][:4]] for t in m.month_ends})}
    books={'D0':replace(d0,case='D0'),'D1':replace(base,case='D1'),ctx:ief}
    books.update({k:s.overlay(m,base,zero,scales,k) for k,scales in scale.items()})
    return books,raw,gold,dose,extra,scale,cash,yearscale


def replay_existing(m,books,old,stage,order_archive):
    paths,summary={},[]
    for cost in s.FEES:
        for route,spec in books.items():
            f,orders=s.replay(m,spec,cost,audit=True)
            name=ROUTES[route]
            exact=stage[f'{name}_{cost}_0'].to_numpy()
            d=float(np.max(abs(f.nav-exact)))
            assert f.date.equals(stage.date) and d<2e-5,(route,cost,d)
            if route=='D0':
                np.testing.assert_allclose(f.nav,old[f'NO-GOLD_{cost}bp'],atol=2e-7,rtol=0.)
            if route=='D1':
                np.testing.assert_allclose(f.nav,old[f'{s.old.BASE}_{cost}bp'],atol=2e-7,rtol=0.)
                np.testing.assert_allclose(f.nav,stage[f'G50_{cost}_0'],atol=2e-7,rtol=0.)
            checked=pd.DataFrame(orders)
            prior=order_archive.query("case == @name and bps == @cost and delay == 0").reset_index(drop=True)
            assert checked.signal_date.equals(prior.signal_date) and checked.execution_date.equals(prior.execution_date)
            np.testing.assert_allclose(checked[['target_'+a for a in ASSETS]],prior[['target_'+a for a in ASSETS]],atol=3e-10,rtol=0.)
            np.testing.assert_allclose(checked.cost,prior.cost,atol=5e-7,rtol=1e-9)
            paths[route,cost]=(f,checked)
            summary.append(dict(route=route,archive_case=name,bps=cost,orders=len(checked),
                      max_nav_error_usd=d,verified_targets=True,sessions=len(f),
                      cagr=metrics.cagr(metrics.returns(f),years(f.date)),turnover_annual=f.turnover.sum()/years(f.date),
                      total_cost=f.cost.sum()))
    return paths,summary


def nominal(raw,gold,base,books,guards,scale,k,t,guard_t=None):
    node=raw[t] if k=='D0' else gold[t]
    rv=books['D0'].targets[t] if k=='D0' else base.targets[t]
    post=books[k].targets[t].copy()
    if guards[t if guard_t is None else guard_t,4]:
        post[4]*=(1.-P.dbc_cut)
    # This is a reference for local target attribution, not midmonth actual orders.
    if k in scale:
        post*=scale[k][t]
    return [s.old.cash_weight(w) for w in (raw[t],node,rv,post)]


def path_audit(out,m,base,books,raw,gold,dose,extra,scale,guard,paths):
    targets,execution=[],[]
    latest=np.array(m.month_ends)
    rows=np.arange(m.start,len(m.dates))
    formal=latest[np.searchsorted(latest,rows,side='left')-1]
    refs={}
    # Stage w is based on the last decision that could have reached that open.
    for k,_ in books.items():
        refs[k]=np.stack([nominal(raw,gold,base,books,guard,scale,k,int(t),int(obs)-1) for t,obs in zip(formal,rows,strict=True)])
        f,o=paths[k,10]
        by=o.set_index('signal_date')
        for t in m.month_ends:
            date=m.dates[t]
            levels=nominal(raw,gold,base,books,guard,scale,k,t)
            good=t+1<len(m.dates)
            if good:
                trade=by.loc[date]
                assert trade.execution_date==m.dates[t+1]
                obs=f.iloc[t+1-m.start]
                close=np.array([obs['w_'+a] for a in ASSETS])
                equity_close=obs.nav
                shares=close[:-1]*equity_close/m.closes[t+1]
                open_assets=shares*m.opens[t+1]
                open_cash=obs.cash*m.bill_open[t+1]/m.bill_close[t+1]
                open_weights=np.r_[open_assets,open_cash]/(open_assets.sum()+open_cash)
                np.testing.assert_allclose(levels[3],trade[['target_'+a for a in ASSETS]].to_numpy(float),atol=2e-10,rtol=0.)
            else:
                trade=None
                close=open_weights=np.full(len(ASSETS),np.nan)
            held=f.loc[f.t.eq(t)]
            pre=np.r_[np.zeros(5),1.] if held.empty else held[['w_'+a for a in ASSETS]].iloc[0].to_numpy()
            for i,a in enumerate(ASSETS):
                targets.append(dict(route=k,decision_date=date,asset=a,original_gold_transfer_source='TLT',
                  original_gold_transfer_cap=.05 if k!='D0' else 0.,
                  pre_transfer_TLT=raw[t][1],pre_node_weight=levels[0][i],post_node_weight=levels[1][i],
                  same_node_actual_TLT_to_GLD=0. if k=='D0' else dose[t],
                  extra_TLT_to_IEF_after_RV10=extra[t] if k=='ARCH-FIX-IEF5' else 0.,
                  cash_overlay_risk_scalar=scale[k][t] if k in scale else 1.,
                  context_extra_node=('after RV10, before DBC protection' if k=='ARCH-FIX-IEF5' else
                                      'after full original DBC-adjusted risk target' if k in scale else 'none'),
                  post_RV10_before_extra_and_DBC_weight=levels[2][i],
                  RV10_weight_delta=levels[2][i]-levels[1][i],final_decision_target=levels[3][i],
                  final_post_RV10_overlay_change=levels[3][i]-levels[2][i],
                  held_at_signal_close=pre[i],actual_next_open_weight=open_weights[i],held_next_close=close[i],
                  executed_minus_target=open_weights[i]-levels[3][i],
                  position_drift_through_next_close=close[i]-open_weights[i],
                  execution_date=trade.execution_date if good else '',
                  status='archived regular next-open execution' if good else 'outside frozen ledger'))
            if good:
                execution.append(dict(route=k,signal_date=date,execution_date=trade.execution_date,
                   gross_turnover_usd=trade.notional,fee_usd=trade.cost,
                   funding_leg_gross_turnover=float(trade.notional-sum(abs(trade['shares_delta_'+a])*m.opens[t+1,j]
                                                            for j,a in enumerate(ASSETS[:-1])))))
    csv(out/'transfer_path_audit.csv',targets)
    csv(out/'monthly_execution_reconciliation.csv',execution)
    return refs


def inventories(out):
    hist=ROOT/'data/local/market_research/classic_all_weather'
    src=[
      ('D0','Stage 0 NO-GOLD / Stage 1 G0','stage0@1.0.0 / AW-NG-stage1@1.2.0',S0/'protocol.json','tools/market/all_weather_stage0.py:96',
       '关闭转移','零','基础动量之后、RV10之前','保留；RV10经原权重重新作用','已存NAV和目标，按原代码复现'),
      ('D1','ERC100-M4375 / G50','ERC100-M4375@1.2.0',S0/'protocol.json','tools/market/all_weather_p0_dynamic_tuning.py:76',
       'TLT→GLD','5pp上限、TLT与GLD容量','基础动量之后、RV10之前','保留','已存原持仓和净值；验证'),
      ('R1','R1-GOLD63','R1-GOLD63@1.2.0',S1/'candidate_verdicts.md','tools/market/all_weather_stage1.py:240',
       '动态TLT→GLD','旧机制0/2.5/5pp受限','基础动量之后、RV10之前','保留','既有逐日净值与账本可查；动态分支已拒绝，未再运行'),
      ('context','FIX-IEF5','AW-NG-stage1@1.2.0',S1/'comparison.csv','tools/market/all_weather_stage1.py:315',
       'TLT→GLD 先保留，再额外 TLT→IEF','第二次上限5pp且按RV10后的TLT额度','黄金在前节点，额外转移在RV10后','保护存在；额外移仓不反馈RV10','已有净值与成交；原规则复现'),
      ('context','FIX-BIL5','AW-NG-stage1@1.2.0',S1/'comparison.csv','tools/market/all_weather_stage1.py:311',
       '所有非现金风险腿→现金','剩余风险资金×5%','完整原金债、RV10、DBC目标之后','原规则保留且资金整体缩放','已存逐日NAV和成交；复现'),
      ('context','S-CASH','AW-NG-stage1@1.2.0',S1/'match_residuals.csv','tools/market/all_weather_stage1.py:297',
       '所有非现金风险腿→现金','按R2实际BIL匹配，冻结历史系数','原模块末端整体缩放','原金债机制保留','已存逐日账本和净值；复现'),
      ('context','S-CASH-WF','AW-NG-stage1@1.2.0',S1/'orders_fills.csv.gz','tools/market/all_weather_stage1.py:306',
       '所有非现金风险腿→现金','此前历年BIL和基线持仓反推，原发布目标反解','原模块末端整体缩放','原金债机制保留','已存逐日NAV和成交；复现'),
      ('context','S-RISK','AW-NG-stage1@1.2.0',S1/'comparison.csv','tools/market/all_weather_stage1.py:312',
       '全组合降风险至现金','252日波动估计的事前8%逻辑','原模块末端','非单腿','存既有净值，仅作库存'),
      ('context','Stage 1R cash+delay','AW-NG-stage1R@1.0.0',REPORT/'stage1-recovery/stage1r_index.md','tools/market/all_weather_stage1r_recovery.py',
       '组合保护/固定现金','既有分档与匹配','原全套策略后','因保护模块改变','既有已验证，不是TLT→BIL'),
      ('context','v3 固定/条件久期','v3.0.0',hist/'risk-parity-v3_0_0/duration.md','tools/market/all_weather_v30/duration.py:40',
       '基于B3旧配置的TLT→IEF、BIL','v3 D1一半TLT及其他规则','旧B3目标生成后','底仓信号与现行M4375不同','旧窗日账本与汇总存在；没有原节点同量比较'),
      ('context','旧B3大回撤去向','v1.0.0',hist/'drawdown_attribution_v1_0_0/report.md','tools/market/all_weather_drawdown_attribution.py:88',
       'B3的TLT向IEF、GLD、DBC或BIL','旧压力对照固定或分档','B3已发布目标再转移','旧基线','档案已覆盖部分经济问题，不可替代'),
      ('context','旧B3去TLT','v1.0.0',hist/'remove-tlt-v1_0_0/report.md','tools/market/all_weather_remove_tlt.py',
       '取消TLT或改债券分组','全额或另定预算','旧底仓','改资产风险结构','旧档案；不可等同5pp同节点'),
      ('context','旧B3单腿对照','v1.0.0',hist/'leg_protection_v1_0_0/report.md','tools/market/all_weather_leg_protection.py:99',
       'B3的TLT向IEF/BIL/GLD；单腿保护叠加','有5pp名义剂量但起点不同','B3目标层','不同原始底仓、战术与DBC状态','既有对照列入，非本轮四组'),
      ('context','BASE-0','AW-NG-BASE@1.0.0',ROOT/'reports/research/all-weather-base-architecture/evidence_index.md','tools/market/all_weather_base0.py',
       '辨识模块目标和实仓','冻结原黄金转移','已验收快照','无新增配置','已存风险配置诊断与原对照'),
      ('context','I0','AW-NG-INSTRUMENT@1.0.0',ROOT/'reports/research/all-weather-instrument-selection/evidence_index.md','tools/market/all_weather_instrument_i0.py',
       '载体可行性与旧固定久期','不改策略','不适用','只核数据与工具','已有来源与查重，无合格新路径'),
      ('context','TIME-0','AW-NG-TIME@1.0.0',ROOT/'reports/research/all-weather-decision-timescale/evidence_index.md','tools/market/all_weather_time0.py',
       '核实黄金转移在动量后RV10前','5pp上限','陈述原时钟','无新资金去向','既有快照与净额诊断，不生成新路径'),
    ]
    evidence=[]
    for k,case,version,f,code,source,amount,node,other,availability in src:
        digest=sha(f) if f.is_file() else ''
        if f.is_relative_to(REPORT):
            head=STAGE1_PIN if not (f.is_relative_to(REPORT/'stage1-recovery')) else R1
        elif '/all-weather-base-architecture/' in f.as_posix(): head=BASE0
        elif '/all-weather-instrument-selection/' in f.as_posix(): head=I0
        elif '/all-weather-decision-timescale/' in f.as_posix(): head=TIME
        else: head='local historical archive'
        full=f.relative_to(ROOT).as_posix()
        evidence.append(dict(route=k,archive_case=case,version=version,archive_path=full,source_commit=head,
           original_code=code,sha256=digest,transfer_source=source,transfer_size=amount,decision_node=node,
           other_modules=other,actual_clock='original close to next regular open' if 'context'!=k or head==STAGE1_PIN else 'source-specific',
           fees_bps='5/10/20' if f.is_relative_to(REPORT) else 'see archive',
           history=s.old.START+'..'+s.old.END if f.is_relative_to(REPORT) else 'see archived study',
           original_holdings_and_nav=availability))
    x=pd.DataFrame(evidence)
    csv(out/'prior_research_inventory.csv',x)
    desired=[
      ('D0','已复现','NO-GOLD/G0','零转移；单独无释放对照','有'),
      ('D1','已复现','S0/G50','原节点 TLT→GLD；每月实际剂量为未来匹配锚','有'),
      ('D2','尚未运行','无合格既有路径','FIX-IEF5 在原 GLD 之上额外从 RV10 后 TLT 转给 IEF','空缺'),
      ('D3','尚未运行','无合格既有路径','FIX-BIL5 和 S-CASH 从全组合风险资产供资，且保留 GLD','空缺'),
      ('ARCH-FIX-IEF5','已有但不可比，已复现','FIX-IEF5','额外长债转中债，处于不同节点','有，单列'),
      ('ARCH-FIX-BIL5','已有但不可比，已复现','FIX-BIL5','按比例缩减全部风险资产，保留原黄金转移','有，单列'),
      ('ARCH-S-CASH','已有但不可比，已复现','S-CASH','按R2的BIL实际暴露拟合的全组合现金','有，单列'),
      ('ARCH-S-CASH-WF','已有但不可比，已复现','S-CASH-WF','原基线全风险按过去BIL年度匹配缩放','有，单列')]
    csv(out/'existing_comparator_registry.csv',pd.DataFrame(desired,columns=['id','status','existing_version','reason','actual_path']))
    return x


def exposure(m,paths):
    start=m.start
    w=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.diagonal_shrink(np.cov(w[i-209:i+1],rowvar=False,ddof=1)) for i in range(start,len(m.dates))])
    rows=[]
    day={}
    for (k,bps),(f,_) in paths.items():
        a=f[['w_'+z for z in ASSETS]].to_numpy()
        marginal=np.einsum('tij,tj->ti',cov,a)
        var=np.einsum('ti,ti->t',a,marginal)
        exposure=a*marginal/var[:,None]
        sd=a*marginal/np.sqrt(var[:,None])*np.sqrt(252.)
        np.testing.assert_allclose(exposure.sum(axis=1),1.,atol=1e-12,rtol=0.)
        day[k,bps]=exposure
        dur=a[:,1]*15+a[:,2]*7+a[:,5]*.14
        for label,(lo,hi) in s.W.items():
            ok=f.date.between(lo,hi).to_numpy()
            for i,sym in enumerate(ASSETS):
                rows.append(dict(route=k,bps=bps,window=label,asset=sym,days=int(ok.sum()),
                      avg_funding=float(a[ok,i].mean()),avg_daily_variance_contribution=float(exposure[ok,i].mean()),
                      avg_annual_vol_euler_contribution=float(sd[ok,i].mean()),
                      avg_static_portfolio_duration_proxy=float(dur[ok].mean()),
                      min_funding=float(a[ok,i].min()),max_funding=float(a[ok,i].max())))
    return pd.DataFrame(rows),day


def parts(m,paths,refs,route,bps):
    names=['D0',route]
    daily={}
    lifted=np.c_[m.returns[m.start:],m.cash_returns[m.start:]]
    for k in names:
        f=paths[k,bps][0]
        prev=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
        holdings=f[['w_'+x for x in ASSETS]].to_numpy()
        held_prev=np.vstack([np.r_[np.zeros(5),1.],holdings[:-1]])
        econ=f[['pnl_'+x for x in ASSETS[:-1]]].to_numpy()
        p=np.c_[econ,f.reserve_pnl.to_numpy()]/prev[:,None]
        c=f.cost.to_numpy()/prev
        actual=metrics.returns(f)
        np.testing.assert_allclose(p.sum(axis=1)-c,actual,atol=1e-12)
        daily[k]=(p,c,held_prev,actual)
    a,b=(daily[k] for k in names)
    # Do not label the observed original TLT exposure difference as a common
    # causal effect for D2 or D3. It is the local released-TLT leg of D1.
    delta=refs[route]-refs['D0']
    node=delta[:,1]-delta[:,0]
    rv=delta[:,2]-delta[:,1]
    after=delta[:,3]-delta[:,2]
    pre=a[2]
    holdings=b[2]-pre
    mark=(b[0]-a[0])-holdings*lifted
    tlt=node[:,1]*lifted[:,1]
    dest=np.sum(node*lifted,axis=1)-tlt
    rr={
       'released_TLT_local_node_mark':tlt,
       'recipient_local_node_mark':dest,
       'RV10_local_interaction_mark':np.sum(rv*lifted,axis=1),
       'protection_extra_and_cash_overlay_mark':np.sum(after*lifted,axis=1),
       'held_drift_vs_final_reference_mark':np.sum((holdings-delta[:,3])*lifted,axis=1),
       'overnight_open_trade_and_reserve_bridge':mark.sum(axis=1),
       'fee_effect':a[1]-b[1],
    }
    rr['unexplained_daily_residual']=b[3]-a[3]-np.stack(list(rr.values())).sum(axis=0)
    assert max(abs(rr['unexplained_daily_residual']))<1e-12
    return rr, a,b


def paired_outputs(m,paths,refs):
    result=[]
    attributes=[]
    prior=pd.read_csv(S1/'all_daily_nav.csv.gz')
    for k,bps in paths:
        f=paths[k,bps][0]
        returns=metrics.returns(f)
        baseline=paths['D1',bps][0]
        cb=m.cash_returns[m.start:]
        spy=pd.DataFrame(dict(date=f.date,nav=prior[f'SPY_{bps}_0']))
        if k!='D0':
            pairs,no,observed=parts(m,paths,refs,k,bps)
        for tag,(start,end) in s.W.items():
            mask=f.date.between(start,end).to_numpy()
            z=f[mask]
            n=years(z.date)
            y,b=returns[mask],metrics.returns(baseline)[mask]
            a=metrics.risk_metrics(y,cb[mask],n)
            window_sy=pd.Series(1.+y,index=z.date.str[:7]).groupby(level=0).prod()-1.
            r_spy=metrics.returns(spy)[mask]
            window_b=pd.Series(1.+r_spy,index=z.date.str[:7]).groupby(level=0).prod()-1.
            u,d=int(window_b.gt(0).sum()),int(window_b.lt(0).sum())
            up=s.spy.capture(window_sy,window_b,lambda x:x>0.)[0] if u else np.nan
            down=s.spy.capture(window_sy,window_b,lambda x:x<0.)[0] if d else np.nan
            _,_,eq=ev.paired_state(y,b,cb[mask],n)
            ref=metrics.risk_metrics(b,cb[mask],n)
            result.append(dict(route=k,bps=bps,window=tag,start=z.date.iloc[0],end=z.date.iloc[-1],
                sessions=len(z),**a,**eq,return_D1=ref['return_total'],mdd_D1=ref['max_drawdown'],
                ES95_D1=ref['daily_es95'],up_capture=up,down_capture=down,up_months=u,down_months=d,
                average_turnover_annual=z.turnover.sum()/n,cost_usd=z.cost.sum(),
                BIL_actual_pnl_usd=z.reserve_pnl.sum(),**{'avg_'+j:z['w_'+j].mean() for j in ASSETS}))
            if k=='D0':
                continue
            r1,r0=observed[3][mask],no[3][mask]
            before=np.r_[1.,np.cumprod(1.+r0[:-1])]
            after=np.r_[np.cumprod(1.+r1[:0:-1])[::-1],1.]
            bridge=before*after
            linked={key:float(np.dot(val[mask],bridge)) for key,val in pairs.items()}
            direct={key:float(val[mask].sum()) for key,val in pairs.items()}
            y1,y0=np.expm1(np.log1p(r1).sum()),np.expm1(np.log1p(r0).sum())
            np.testing.assert_allclose(sum(linked.values()),y1-y0,atol=1e-11,rtol=0.)
            sleeves=np.sum((observed[0][mask]-no[0][mask])*bridge[:,None],axis=0)
            net_fee=np.dot(no[1][mask]-observed[1][mask],bridge)
            np.testing.assert_allclose(sleeves.sum()+net_fee,y1-y0,atol=1e-11,rtol=0.)
            attributes.append(dict(comparison=k+' minus D0',route=k,window=tag,bps=bps,sessions=len(z),
                     route_actual_return=y1,D0_actual_return=y0,return_difference=y1-y0,
                     **direct,compounding_cross_term=y1-y0-sum(direct.values()),
                     **{'linked_'+a:v for a,v in linked.items()},
                     **{'linked_actual_'+a:v for a,v in zip(ASSETS,sleeves,strict=True)},
                     linked_actual_net_fee=net_fee,
                     sum_check=y1-y0-sum(linked.values())))
    return pd.DataFrame(result),pd.DataFrame(attributes)


def environments(m,paths,refs,window_table):
    meta=pd.read_csv(REPORT/'macro-risk/macro_regime_daily.csv',usecols=['date','info_delay','nominal21','real21','D21'])
    meta=meta[meta.info_delay.eq(0)].drop(columns='info_delay').set_index('date')
    daily=pd.read_csv(S0/'regimes_daily.csv').set_index('date')
    dates=m.dates[m.start:]
    assert meta.index.is_unique and daily.index.is_unique
    frame=daily.loc[dates].join(meta,how='left').reset_index()
    label={
       '金融危机':('增长冲击/信用流动性','冻结事件窗口'),
       '2013利率冲击':('利率上行','冻结事件窗口'),
       '商品弱势':('商品通缩与需求弱势','冻结事件窗口'),
       '2018调整':('风险资产调整','冻结事件窗口'),
       '疫情急跌':('增长和流动性冲击','冻结事件窗口'),
       '疫情反弹':('恢复阶段','冻结事件窗口'),
       '2022股债双跌':('通胀、利率与同步下跌','冻结事件窗口'),
       '近期股票强势':('股票强势','冻结事件窗口'),
       '早段':('固定分段','冻结历史分段'),
       '中段':('固定分段','冻结历史分段'),
       '后段':('固定分段','冻结历史分段'),
       '全期':('完整冻结历史','冻结历史总窗')}
    starts=window_table.copy()
    starts.insert(3,'scope',starts.window.map(lambda a:label[a][1]))
    starts.insert(4,'environment',starts.window.map(lambda a:label[a][0]))
    rows=[]
    filters=[
        ('名义利率21交易日上升',frame.nominal21.gt(0)),
        ('名义利率21交易日下降',frame.nominal21.lt(0)),
        ('实际利率21交易日上升',frame.real21.gt(0)),
        ('实际利率21交易日下降',frame.real21.lt(0)),
        ('股债21日同步下跌',frame.D21.eq(1)),
        ('实际利率变化未知',frame.real21.isna()),
        ('同步下跌标签未知',frame.D21.isna())]
    for k,grp in frame.groupby('state'):
        filters.append(('Stage0日环境 '+str(k),frame.state.eq(k)))
    for k in ROUTES:
        f=paths[k,10][0]
        prev=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
        returns=metrics.returns(f)
        base=metrics.returns(paths['D1',10][0])
        for name,qual in filters:
            mask=qual.to_numpy()
            n=int(mask.sum())
            if not n:
                continue
            z=f[mask]
            r=returns[mask]
            losses=np.sort(r)[:max(1,int(np.ceil(.05*n)))]
            row=dict(route=k,bps=10,window=name,scope='frozen daily context, disjoint days allowed',
                     environment='宏观事后归因',sessions=n,observed_start=z.date.iloc[0],observed_end=z.date.iloc[-1],
                     mean_daily_return_bp=r.mean()*10000.,
                     mean_daily_delta_to_D1_bp=(r-base[mask]).mean()*10000.,
                     observed_tail_loss_daily=-losses.mean(),cash_income_bp=(f.reserve_pnl.to_numpy()[mask]/prev[mask]).mean()*10000.,
                     avg_TLT=z.w_TLT.mean(),avg_IEF=z.w_IEF.mean(),avg_GLD=z.w_GLD.mean(),
                     avg_BIL=z.w_BIL.mean())
            for a in ASSETS[:-1]:
                row['actual_PnL_'+a+'_daily_bp']=(f['pnl_'+a].to_numpy()[mask]/prev[mask]).mean()*10000.
            rows.append(row)
    return pd.concat([starts,pd.DataFrame(rows)],ignore_index=True)


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    protocol(out)
    a=inventories(out)
    m,base,guard,_,_=s.frozen()
    old,stage,order_archive,archive_gold=inputs()
    books,raw,gold,dose,extra,scale,cash,wf=market_books(m,base,guard,order_archive,archive_gold)
    paths,audit=replay_existing(m,books,old,stage,order_archive)
    js(out/'baseline_reproduction.json',dict(result='PASSED',version=VERSION,archived_cases=ROUTES,
       dataset_start=s.old.START,dataset_end=s.old.END,verified_sessions=len(old),
       same_books_registered_month_ends=len(m.month_ends),route_replays=audit,
       fixed_cash_scalar_recovered=cash,walk_forward_scalars_recovered=wf,
       G0_equals_NO_GOLD=True,G50_equals_S0=True,D2_executed=False,D3_executed=False))
    print(f'{len(audit)} archived route-cost replays verified. No D2/D3 strategy was constructed.',flush=True)
    refs=path_audit(out,m,base,books,raw,gold,dose,extra,scale,guard,paths)
    exp,risk=exposure(m,paths)
    csv(out/'actual_exposure_comparison.csv',exp)
    csv(out/'existing_daily_paths_10bp.csv.gz',pd.concat([paths[k,10][0].assign(route=k,**{
        'variance_share_'+a:risk[k,10][:,i] for i,a in enumerate(ASSETS)})
        for k in ROUTES],ignore_index=True))
    targets,attr=paired_outputs(m,paths,refs)
    csv(out/'existing_return_risk_comparison.csv',targets)
    csv(out/'return_risk_attribution.csv',attr)
    boot=pd.read_csv(S0/'bootstrap.csv').query("case == 'NO-GOLD'")
    csv(out/'inherited_stage0_uncertainty.csv',boot.assign(method='original Stage 0 publication; do not interpret as a four-route paired test'))
    csv(out/'regime_attribution.csv',environments(m,paths,refs,targets))
    observed=np.array(list(dose.values()))
    plus=np.array(list(extra.values()))
    tests=[
      ('D0','NO-GOLD/G0','same original node; zero transfer','VERIFIED_NO_TRANSFER_ANCHOR',0.,True),
      ('D1','S0/G50','original TLT→GLD, caps constrain actual dose','VERIFIED_BASELINE_ANCHOR',observed.mean(),True),
      ('D2','FIX-IEF5','keeps D1 before RV10 and adds separate TLT→IEF after RV10','MISSING_MATCHED_PATH',None,False),
      ('D3','FIX-BIL5','preserves gold, scales all risk assets; not a one-leg source','MISSING_MATCHED_PATH',None,False),
      ('ARCH-FIX-IEF5','FIX-IEF5','old path already shifts to GLD; additional path not matched','ARCHIVAL_CONTEXT_ONLY',plus.mean(),False),
      ('ARCH-FIX-BIL5','FIX-BIL5','entire post-DBC risk target scaled by .95','ARCHIVAL_CONTEXT_ONLY',None,False),
      ('ARCH-S-CASH','S-CASH','entire risk target scaled to archived R2 reserve mean','ARCHIVAL_CONTEXT_ONLY',None,False),
      ('ARCH-S-CASH-WF','S-CASH-WF','historical yearly proportional risk matching, not TLT-only','ARCHIVAL_CONTEXT_ONLY',None,False)]
    cmp=pd.DataFrame(tests,columns=['route','archive_case','comparison_node_result','status',
                 'mean_tlt_amount_at_relevant_observed_step','included_in_valid_route_set'])
    cmp['compatible_four_way_economics_proven']=False
    cmp['new_route_executed']=False
    csv(out/'comparator_compatibility.csv',cmp)
    rows=targets.query("bps == 10 and window == '全期'")
    stats={x.route:{name:getattr(x,name) for name in ('cagr','volatility','sharpe','calmar','max_drawdown','daily_es95',
           'up_capture','down_capture','average_turnover_annual','cost_usd','avg_TLT','avg_IEF','avg_GLD','avg_BIL','equal_delta')
           } for x in rows.itertuples()}
    vv=attr.query("route == 'D1' and bps == 10 and window == '全期'").iloc[0]
    q=exp.query("window == '全期' and bps == 10 and asset == 'TLT'")
    q0=exp.query("window == '全期' and bps == 10 and asset == 'GLD'")
    result=dict(version=VERSION,stage='DEST-0',time0_archive=TIME_CLOSED,source_paths_replayed=len(books),
       replays=len(audit),fixed_month_ends=len(dose),actual_original_dose_mean=float(observed.mean()),
       actual_original_full_5pp_months=int(np.isclose(observed,.05,atol=1e-10).sum()),
       actual_original_zero_months=int(np.isclose(observed,0.,atol=1e-10).sum()),
       actual_original_cap_limited_months=int(np.sum(observed<.05-1e-10)),
       after_RV10_extra_IEF_mean=float(plus.mean()),after_RV10_amount_diff_months=int(np.sum(abs(observed-plus)>1e-10)),
       comparator_results_10bp=stats,actual_D1_minus_D0_return=float(vv.return_difference),
       D1_minus_D0_components={k:float(vv[k]) for k in (
         'released_TLT_local_node_mark','recipient_local_node_mark','RV10_local_interaction_mark',
         'protection_extra_and_cash_overlay_mark','held_drift_vs_final_reference_mark','overnight_open_trade_and_reserve_bridge',
         'fee_effect','compounding_cross_term','sum_check')},
       D1_minus_D0_linked_actual={k:float(vv['linked_actual_'+k]) for k in ASSETS},
       duration_proxy={x.route:x.avg_static_portfolio_duration_proxy for x in q.itertuples()},
       TLT_risk_share={x.route:x.avg_daily_variance_contribution for x in q.itertuples()},
       GLD_risk_share={x.route:x.avg_daily_variance_contribution for x in q0.itertuples()},
       identical_four_route_evidence=False,main_candidate=None,conditional_proposal='Consider four-route same-actual-dose DEST-1 only after Planning approval',
       D2_executed=False,D3_executed=False,production_changed=False,new_data=False)
    js(out/'diagnostic_summary.json',result)
    print('DEST-0 audit complete. D0/D1 verified; D2/D3 matched paths absent. Existing cash and duration contexts only.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=OUT)
    run(p.parse_args().out)
