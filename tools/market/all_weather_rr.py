"""AW-RR RR-0: audited fixed anchors and return/risk snapshots."""
from argparse import ArgumentParser
from dataclasses import replace
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from tools.market import all_weather_awx1 as awx
from tools.market.all_weather_stage1r import csv,js,sha,s,capture,years
from tools.market.all_weather_v21 import metrics,pipe_a


ROOT=awx.ROOT
NAME='all-weather-return-risk-allocation'
OUT=ROOT/'reports/research'/NAME
PROTOCOL='89b80201a712f501c66d8a1d5444264d6d503b9f'
X1='cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be'
AWX=awx.OUT
VERSION='AW-RR@1.1.0'
ASSETS=awx.ASSETS
STOCK=(0,5)
NAMES=(*ASSETS[:-1],'Equity50')
BIL=6
RR_LOOKBACKS=(63,252,756)
ANCHORS={'RR-B0':'A0','RR-B1':'A2','RR-B2':'A5'}
V5='data/local/market_research/classic_all_weather/risk-parity-v5_0_0'
REPO='https://github.com/chengquansen-comments/Quant'
STAGE='reports/research/all-weather-next-generation'
STRESS={k:v for k,v in s.old.WINDOWS.items() if k not in ('全期','早段','中段','后段')}


def inputs(out):
    locked=json.loads((AWX/'manifest.sha256.json').read_text('utf8'))['files']
    xfiles=('qqq_normalized_panel.csv.gz','data_manifest.json','qqq_corporate_actions.csv','hierarchical_allocation_audit.csv',
            'stock_style_regression.csv','strategy_matrix.csv','full_comparison.csv')
    for name in xfiles:
        assert sha(AWX/name)==locked[name],name
    old,base,guard,_,_=s.frozen()
    stage0,stage1,orders,_=awx.dest0.inputs()
    checks,receipt=awx.dest0.replay_existing(old,{'D1':base},stage0,stage1,orders)
    f=checks['D1',10][0]
    spy=pd.DataFrame(dict(date=f.date,nav=stage1['SPY_10_0']))
    values=metrics.risk_metrics(metrics.returns(f),old.cash_returns[old.start:],years(f.date))|capture(f,spy)
    target=(.074406,.157748,.081913,.7591,.4717,.381590,.202291)
    keys=('cagr','max_drawdown','volatility','sharpe','calmar','up_capture','down_capture')
    np.testing.assert_allclose([values[k] for k in keys],target,rtol=0.,atol=5.1e-5)
    q=pd.read_csv(AWX/xfiles[0],float_precision='round_trip')
    assert q.date.tolist()==old.dates==xc.get_calendar('XNYS').sessions_in_range(old.dates[0],old.dates[-1]).strftime('%Y-%m-%d').tolist()
    valid=q[['open_index','close_index']].to_numpy()
    assert np.isfinite(valid).all() and valid.min()>0. and abs(q.close_index.iloc[0]-1.)<1e-12
    remote=json.loads((AWX/xfiles[1]).read_text('utf8'))
    act=pd.read_csv(AWX/xfiles[2])
    assert remote['qqq_normalized_sha256']==sha(AWX/xfiles[0]) and remote['original_panel_sha256']==sha(s.FROZEN/'normalized_total_return_panel.csv.gz')
    assert remote['corporate_actions_in_common']=={'dividends':81}
    assert act.loc[act.date.isin(old.dates),'event'].value_counts().to_dict()=={'dividends':81}
    assert remote['adjustment_step_without_distribution']==0 and remote['split_events_before_common']==1
    assert len(f)==4654 and len(old.month_ends)==223 and old.start==254
    np.testing.assert_allclose(old.bill_close[1:]/old.bill_close[:-1]-1.,old.cash_returns[1:],atol=2e-14,rtol=0.)
    op,cl=np.c_[old.opens,q.open_index],np.c_[old.closes,q.close_index]
    r=np.vstack([np.zeros(6),cl[1:]/cl[:-1]-1.])
    np.testing.assert_allclose(r[:,0:5],old.returns,atol=2e-14,rtol=0.)
    m=replace(old,symbols=ASSETS[:-1],opens=op,closes=cl,log_index=np.log(cl),returns=r)
    eq=awx.sleeve_market(m,awx.inner_mix(m)[0])
    market=dict(open=np.c_[op,eq.opens[:,0]],close=np.c_[cl,eq.closes[:,0]],r=np.c_[r,eq.returns[:,0]],rf=old.cash_returns,
                dbc_guard=guard[:,4])
    js(out/'baseline_reproduction.json',dict(status='PASS',version=VERSION,baseline=awx.BASE,sessions=len(f),targets=len(m.month_ends),
           reproduction=receipt,baseline_10bp=values,same_window_SPY_10bp_CAGR=metrics.cagr(metrics.returns(spy),years(spy.date))))
    js(out/'data_manifest.json',dict(status='PASS',awx_commit=X1,assets=ASSETS,data_version='same frozen Stage 0 + X1',
       raw_market_window=remote['raw_date_range'],frozen_common=[old.dates[0],old.dates[-1]],original_window=[f.date.iloc[0],f.date.iloc[-1]],
       decision_dates=[m.dates[m.month_ends[0]],m.dates[m.month_ends[-1]]],prewarm=old.start,missing_or_duplicate=0,
       warmup_ready={str(w):m.dates[w] for w in RR_LOOKBACKS},sources={k:locked[k] for k in xfiles},
       corporate_actions=dict(dividends_common=81,split_before_common=1,local_raw_receipt_sha256=remote['local_receipt_sha256']),
       original_panel_sha256=remote['original_panel_sha256'],qqq_normalized_sha256=remote['qqq_normalized_sha256'],
       cash='BIL收盘总回报计超额。快照和基线保留BIL合成开盘、收盘及现金逐段计息。累计标签与基线执行沿已冻结开盘。',
       calendar='XNYS，逐日期、正有限开收盘、0 缺口。复用AW-X分红/拆分核对及归一化总回报，无重复支付分红。',
       visibility='历史供应商总回报序列；采用已知价格比率。无供应商逐日首次接收快照，继续标为已见历史。'))
    return m,market


def anchors(out,m):
    audit=pd.read_csv(AWX/'hierarchical_allocation_audit.csv')
    count=[]
    result={}
    for name,a in ANCHORS.items():
        z=audit[audit.route.eq(a)]
        assert z.date.to_list()==[m.dates[t] for t in m.month_ends]
        array=z[['dbc_'+k for k in ASSETS[:-1]]].to_numpy()
        result[name]=np.c_[array,1.-array.sum(axis=1)]
        np.testing.assert_allclose(result[name].sum(axis=1),1.,rtol=0.,atol=1e-12)
        count.append(dict(anchor=name,version='ERC100-M4375@1.2.0' if a=='A0' else f'aw-rr-b{name[-1]}@1.1.0',
          reused_awx_route=a,source=X1,snapshot_count=len(z),average_equity_capital=z.target_equity.mean(),
          average_equity_euler=z.target_equity_risk_share.mean(),cash_fee_model='内层影子收益费前，外层原对照逐腿成交费用',
          scope='冻结目标和风险快照；本轮只回放六资产原基线'))
    csv(out/'evaluation_anchor_registry.csv',count)
    return result


def quality_rows(m,market):
    r=market['r']
    b=market['rf']
    rows=[]
    for t in m.month_ends:
        for n in RR_LOOKBACKS:
            if t<n:
                continue
            z=r[t-n+1:t+1]
            cash=b[t-n+1:t+1]
            for j,a in enumerate(NAMES):
                d=z[:,j]
                stats=metrics.risk_metrics(d,cash,n/252.)
                excess=d-cash
                ann=float(excess.mean()*252.)
                rows.append(dict(date=m.dates[t],t=t,asset=a,lookback=n,observations=n,
                   annual_arithmetic=d.mean()*252.,compounded_excess=np.prod(1.+d)-np.prod(1.+cash),
                   excess_ann_arith=ann,excess_ann_over_scaled_es=ann/(stats['daily_es95']*np.sqrt(252.)),
                   positive_fraction=(d>0.).mean(),positive_excess_fraction=(excess>0.).mean(),
                   negative_daily_cutoff=-.02,extreme_loss_fraction=(d<-.02).mean(),
                   downside_deviation=np.sqrt(np.mean(np.minimum(excess,0.)**2))*np.sqrt(252.),
                   tail_days=int(np.ceil(.05*n)),**stats))
    return pd.DataFrame(rows)


def ladders(out,m,market,q):
    csv(out/'asset_return_risk_evaluation.csv',q.merge(q.groupby(['asset','lookback']).date.min().rename('first_available'),on=['asset','lookback']))
    z=q.copy()
    z['sharpe_rank']=z[z.asset.ne('Equity50')].groupby(['date','lookback']).sharpe.rank(ascending=False,method='average')
    z['direction_agreement']=z.groupby(['date','asset']).compounded_excess.transform(
        lambda x: float(np.all(np.sign(x)==np.sign(x.iloc[0]))) if len(x)==3 else np.nan)
    z['positive_excess_state']=z.compounded_excess>0
    g=z.groupby(['asset','lookback'])
    z['previous_rank']=g.sharpe_rank.shift()
    z['state_run_months']=g.positive_excess_state.transform(lambda x:x.groupby(x.ne(x.shift()).cumsum()).cumcount()+1)
    csv(out/'rolling_quality_scores.csv',z)
    result=[]
    for (a,w),g in z.groupby(['asset','lookback']):
        result.append(dict(asset=a,lookback=w,months=len(g),strength_score_autocorr=g.sharpe.autocorr(),
            monthly_rank_changes=g.sharpe_rank.diff().dropna().ne(0).mean(),max_state_run_months=g.state_run_months.max(),
            multi_horizon_direction_agreement=g.direction_agreement.mean(),sharpe_sortino_spearman=g.sharpe.rank().corr(g.sortino.rank()),
            sharpe_cagr_spearman=g.sharpe.rank().corr(g.cagr.rank())))
    for n,g in z[z.asset.ne('Equity50')].groupby('lookback'):
        ranks=g.pivot(index='date',columns='asset',values='sharpe_rank').to_numpy()
        across=[np.corrcoef(a,b)[0,1] for a,b in zip(ranks[:-1],ranks[1:],strict=True)]
        result.append(dict(asset='all_six_cross_section',lookback=n,months=len(ranks),mean_rank_stability=np.mean(across)))
    csv(out/'quality_rank_stability.csv',result)
    equity=q[q.asset.isin(['SPY','QQQ','Equity50'])]
    csv(out/'equity_group_return_risk.csv',equity)
    diagnostics=[]
    rs=market['r']
    full=[]
    for n in RR_LOOKBACKS:
        for t in m.month_ends:
            if t>=n:
                full.append((n,t-n+1,t,m.dates[t]))
    full.extend((0,next(j for j,x in enumerate(m.dates) if x>=a),max(j for j,x in enumerate(m.dates) if x<=b),label)
                for label,(a,b) in {'full':s.old.WINDOWS['全期'],**STRESS}.items())
    for n,i,t,origin in full:
        sl=rs[i:t+1]
        spy,qqq=sl[:,0],sl[:,5]
        r=qqq-spy
        v=np.cov(sl[:,STOCK],rowvar=False)
        beta=v[1,0]/v[0,0]
        rc=v@np.array([.5,.5])
        store=dict(origin=origin,n=t-i+1,lookback=n,start=m.dates[i],end=m.dates[t],corr=np.corrcoef(qqq,spy)[0,1],
            QQQ_beta=beta,excess_relative=np.prod(1.+qqq)-np.prod(1.+spy),relative_mean_ann=r.mean()*252.,
            tracking_error=r.std(ddof=1)*np.sqrt(252.),information_ratio=r.mean()/r.std(ddof=1)*np.sqrt(252.),
            qqq_ann_excess_after_spy_beta=((qqq-market['rf'][i:t+1])-beta*(spy-market['rf'][i:t+1])).mean()*252.,
            joint_negative=(np.logical_and(spy<0.,qqq<0.)).mean(),
            joint_negative_2pct=(np.logical_and(spy<-.02,qqq<-.02)).mean(),
            joint_loss_spy=spy[(spy<0)&(qqq<0)].mean(),joint_loss_qqq=qqq[(spy<0)&(qqq<0)].mean(),
            equity50_spy_risk_share=rc[0]/rc.sum(),equity50_qqq_risk_share=rc[1]/rc.sum())
        dates=pd.Index(m.dates[i:t+1]).str[:7]
        a=pd.Series(1.+qqq,index=dates).groupby(level=0).prod()-1.
        b=pd.Series(1.+spy,index=dates).groupby(level=0).prod()-1.
        for field,side in [('up_capture',lambda x:x>0.),('down_capture',lambda x:x<0.)]:
            val,samples=s.spy.capture(a,b,side) if side(b).any() else (np.nan,0)
            store.update({field:val,field+'_months':samples})
        diagnostics.append(store)
    e=pd.DataFrame(diagnostics)
    csv(out/'spy_qqq_relative_efficiency.csv',e)
    csv(out/'equity_group_correlation_beta.csv',e[['origin','lookback','start','end','n','corr','QQQ_beta',
      'equity50_spy_risk_share','equity50_qqq_risk_share','joint_negative','joint_negative_2pct']])
    return z,e


def inventory(out,archive):
    root=archive.resolve()
    weights=pd.read_csv(root/'allocations.csv')
    vals=pd.read_csv(root/'comparison.csv')
    assert len(weights)==weights.case.nunique()==184
    assert len(set(vals.case)-set(weights.case))==1  # archived separate extension
    h=vals.query('bps == 10 and window == "full"').drop_duplicates('case').set_index('case')
    assert set(weights.case)<=set(h.index)
    frame=weights.merge(h[['cagr','max_drawdown','sharpe','sortino','volatility','vs_spy_at_equal_vol','vs_b3_at_equal_vol']],
        left_on='case',right_index=True,validate='one_to_one')
    family={
      'static':('固定多资产组合的收益风险前沿','固定权重，不估计收益','历史组合波动、尾损与回撤','年化收益与风险前沿'),
      'stock':('股票与现金强基准','固定股票资金或均线信号','历史组合波动与前瞻风险上限','SPY核心及等风险对照'),
      'anchor':('原已选策略的共同锚','原策略冻结，按版本','原策略冻结，按版本','比较实现收益风险'),
      'dynamic':('长期溢价约束下的滚动收益风险配置','可见历史均值向范围先验收缩；RB组预算固定',
                 '210日协方差、下行与压力场景','原始case与parameters记录目标函数、波动约束或风险预算'),
      'execution':('有限反转或部分执行是否节约成本','沿原目标组合','沿原锚及其下行','按固定阈值执行'),
      'joint':('有限动量和反转执行联合','有限动量修正原目标','沿原锚及其下行','原目标及有限增强'),
      'momentum':('动量能否提升既有目标配置','固定动量倾斜','沿原锚','目标权重按有限动量调节'),
      'marginal':('指定资产的组合增量','持有路径实际净值','实现路径、股债压力及风险','增加单腿的可交易配置对照')}
    data=[]
    for z in frame.to_dict('records'):
        hyp,mu,sigma,goal=family[z['family']]
        overlap='收益预测与风险锚定部分重叠；RR-1先验证成熟标签预测增量' if z['family']=='dynamic' else '强基准或模块诊断复用'
        cap=('超出当前15.7748%回撤参考线' if z['max_drawdown']>.157748 else '在当前回撤参考线内')+'；'
        cost=('等波动收益低于SPY' if z['vs_spy_at_equal_vol']<0 else '等波动点估计不低于SPY')
        data.append(dict(**z,version_family='v5 archived',economic_hypothesis=hyp,return_estimate=mu,risk_estimate=sigma,
            objective=goal,strong_controls='SPY、SPY+BIL、经典全天候、B3，原v5口径',
            windows='原2008-06-02至2026-11-30；分段与成本见comparison.csv',result_reason=cap+cost,
            overlap=overlap,source=f'{V5}/allocations.csv; {V5}/comparison.csv; {V5}/protocol.json',
            source_code='tools/market/all_weather_v50.py; tools/market/all_weather_v50_model.py'))
    histories=[
        ('v2','协方差与动态风险平价','历史动量，无预期收益校准','样本/EWMA/收缩和风险贡献','ERC、动量与再平衡','B3及同风险现金对照','动态风险底仓可复用；预测与协方差作用需独立','risk-parity-v2_1_0','all_weather_v21'),
        ('v3','非均等股权预算与收益风险排名','缩减的长期收益及趋势排名','久期、实际利率及风险预算','固定股权份额与扰动','B3、同敞口静态','固定偏股与收益排名已有；不复刻动态久期','risk-parity-v3_0_0','all_weather_v30'),
        ('v4','动量反转及稳健底仓交叉','价格动量和反转','场景风险、风险分解','固定底仓与模块交叉','B3及原底仓','动量与收益风险比须做信息重叠检验','risk-parity-v4_0_0','all_weather_v40'),
        ('Stage0–1R','全动态基线及保护恢复','原动量和RV10；宏观含首发掩码','月度风险预算、尾部损失和久期','归因、风险进入和恢复','冻结S0及匹配现金','继承基线和反证，跳过资金路径重跑',STAGE,'all_weather_stage1r.py'),
        ('BASE-0','底仓结构','冻结原信号','保留原风险贡献估计','固定底仓差分','冻结原基线','查重权重结构；当前研究只做边际快照','reports/research/all-weather-base-architecture','all_weather_base0.py'),
        ('I0','资产工具选择','总回报比较','价格口径和风险敞口','固定工具对照','同节点主基线','本研究只扩充已审计的QQQ','reports/research/all-weather-instrument-selection','all_weather_instrument_i0.py'),
        ('ROLL-0','商品展期','原价格与商品收益分解','历史保护、展期事件','商品差异独立验证','原商品及同敞口工具','复用商品腿，不调整展期','reports/research/all-weather-commodity-roll','all_weather_roll0.py'),
        ('TIME-0','配置时钟','原信号冻结','风险贡献和实际交易错位','时钟查重与机制否证','原月末开盘','保留月末信号和下一常规开盘','reports/research/all-weather-decision-timescale','all_weather_time0.py'),
        ('DEST-1','长债减配资金去向','历史接收资产收益归因','同剂量、等波动、久期代理','固定TLT资金去向','D0–D3','复用原金债去向与5pp上限','reports/research/all-weather-duration-capital-destination/dest-1','all_weather_dest1.py'),
        ('AW-X','QQQ资产扩展与成长风格','SPY/QQQ相对价格；无独立行业因子','组风险、同股敞口和Beta','A0–A6，A2/A5可复用','原基线、SPY、股权和风险匹配','只复用QQQ数据和完全相同固定锚点','reports/research/all-weather-excess-return/x1-qqq','all_weather_awx1.py'),
        ('Z2','收益引擎和独立风险管理','已完成的原生交易时钟因子','增长风险、风险保护和恢复时序','分级敞口与完整周期归因','固定现金和低仓位','管理思路登记RR-6，参数禁迁移','docs/策略数学引擎.md','tools/z2_factor_strength')]
    for k,hyp,mu,sig,obj,ctrl,over,src,code in histories:
        evidence=src if src.startswith(('reports/','docs/')) else 'data/local/market_research/classic_all_weather/'+src
        ref=ROOT/evidence
        report=next((j for j in [ref/'report.md',ref/'evidence_index.md',ref/'candidate_verdicts.md',ref] if j.is_file()),None)
        protocol=ref/'protocol.json'
        params=protocol.read_text('utf8') if protocol.is_file() else '参数见冻结版本协议和源实现'
        desc=report.read_text('utf8') if report and report.suffix=='.md' else ''
        headings=' | '.join(line for line in desc.splitlines() if line.startswith('#'))[:350]
        data.append(dict(case=k,version_family='prior research',economic_hypothesis=hyp,
          return_estimate=mu,risk_estimate=sig,objective=obj,parameters=params,strong_controls=ctrl,
          windows='各冻结证据的原执行窗口，见来源',result_reason=over,overlap=over,source=evidence,
          source_code=code if code.startswith('tools/') else 'tools/market/'+code,archive_headings=headings))
    csv(out/'prior_research_inventory.csv',data)
    js(out/'prior_inventory_receipt.json',dict(v5_candidate_count=len(frame),v5_distinct_comparison_routes=vals.case.nunique(),
       family_counts=weights.family.value_counts().to_dict(),other_families=len(histories),
       v5_local_archive={k:sha(root/k) for k in ('allocations.csv','comparison.csv','protocol.json','report.md','conclusions.md')},
       earlier_registry='Stage 0 research_history and archived v2–v5 reports and related fixed chain documents',
       version_note='local v5 raw registry covered by the reproducibility ZIP. Candidate point comparisons are descriptive; modern acceptance is separate.'))
    return frame


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--v5',type=Path,default=ROOT/V5)
    parser.add_argument('--phase',choices=['anchors','research','report'],default='research')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.phase=='report':
        from tools.market import all_weather_rr_report as report
        report.render(out)
        return
    p=json.loads((OUT/'protocol.json').read_text('utf8'))
    inventory(out,args.v5)
    m,data=inputs(out)
    fixed=anchors(out,m)
    q=quality_rows(m,data)
    ladders(out,m,data,q)
    print('RR-0 baseline, 184 v5 candidates, audited QQQ and quality tables',flush=True)
    if args.phase=='anchors':
        return
    from tools.market import all_weather_rr_forecast as fore
    from tools.market import all_weather_rr_marginal as marginal
    pred,support=fore.forecasts(out,m,data,p)
    fore.diagnostics(out,m,data,pred,support)
    print('RR-1 forecasts and inference complete',flush=True)
    marginal.evaluate(out,m,data,fixed,pred)
    print('RR-0/RR-1 fixed marginal snapshots complete',flush=True)


if __name__=='__main__':
    main()
