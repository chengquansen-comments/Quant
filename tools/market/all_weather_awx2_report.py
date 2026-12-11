"""Blue standalone AW-X X2 report and a serialized-evidence cross-check."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_awx2 import ASSETS,BASELINE,DD_LIMIT,PIN,PROBE,REVIEW,ROOT,VERSION,X1_CLOSED
from tools.market.all_weather_stage1r import csv,js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


REPO='https://github.com/chengquansen-comments/Quant/blob/'
PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658'
SOURCE_NAMES=('all_weather_awx2.py','all_weather_awx2_analysis.py','all_weather_awx2_report.py')
PACKAGE='reproduce-x2-feasibility.zip'
XL='reports/research/'
HUB='research_hub/projects/ai-all-weather/chains/all-weather-excess-return'


def pc(x,n=2):
    return '—' if pd.isna(x) else f'{x:.{n}%}'


def pp(x,n=2):
    return '—' if pd.isna(x) else f'{x*100:+.{n}f}'


def inventory(out):
    histories=[
       ('BASE-0','74c87553eb82c3f0ee76da07819216d2618554c5','all-weather-base-architecture/candidate_selection.md',
        'R3-RP-RECOVERY', 'INSUFFICIENT','股票波动和ERC目标负相关。既有恢复窗口内固定SPY10有竞争力。',
        '只比较估计误差、事件参与和强基准。'),
       ('I0','2c2e2e46ecda5581205ee1f0048167856803c4f7','all-weather-instrument-selection/candidate_selection.md',
        '工具替换与风格识别','INSUFFICIENT','多个候选工具无法同篮子或同风险匹配，QQQ历史存在。',
        '使用X1已锁资产，归因与预算对照保持独立。'),
       ('ROLL-0','e8626c26b02db9b8708103b88ccf281cb69c3512','all-weather-commodity-roll/evidence_index.md',
        '期限结构与展期能力','BLOCKED','缺可交易且同口径的合约、选月和抵押字段。',
        '将DBC作为ETF现有路径，保留无法拆分的合约效应。'),
       ('TIME-0','9578556a82036894a997bc5bee50297958a4492e','all-weather-decision-timescale/candidate_selection.md',
        '独立战术时钟','NO QUALIFIED CANDIDATE','动量和远近月变化存在描述性时钟差，无收益晋级候选。',
        '只复验冻结两种延迟，不搜时钟。'),
       ('DEST-1','a04d29897a86bad67915e8706b3e608f88fd88d5','all-weather-duration-capital-destination/dest-1/candidate_verdicts.md',
        '固定长债减配去向','REJECTED ALTERNATIVES','D1保持。其他同剂量路线未通过晋级门槛。',
        '将金债转移单列账面作用，不重启替代设计。'),
       ('Stage 1R','e56aee0e01f7821ebf1567b5612b653063c6a7a7','all-weather-next-generation/stage1-recovery/recovery_candidate_verdicts.md',
        '原保护及分段恢复','REJECTED','三种恢复变体相对固定低仓位的同风险收益不足。',
        'X2无恢复候选，事件后路径仅做诊断。'),
       ('X1-QQQ',PIN,'all-weather-excess-return/x1-qqq/candidate_verdicts.md',
        'QQQ收益载体与组内配置','PROVISIONAL','A1–A4暂定，A5拒绝，A6只作风险边界。',
        '复用冻结路径并对SPY做完整缺口归因。'),
       ('X2预注册',X1_CLOSED,f'../{HUB}/status.json','约束诊断和Oracle边界','NEW DIAGNOSTIC',
        '未进行过当前有限矩阵及同一全窗的统一桥接。','用M1–M6测试证据，研究候选保持null。')]
    rows=[]
    for k,p,path,mech,decision,finding,difference in histories:
        path=path[3:] if path.startswith('../') else XL+path
        rows.append(dict(chain=k,mechanism=mech,prior_status=decision,prior_evidence=f'{REPO}{p}/{path}',
                      observed=finding,scope_X2=difference))
    csv(out/'prior_research_inventory.csv',rows)
    return pd.DataFrame(rows)


def waterfall(gap):
    a=gap.query('route=="A4" and window=="全期"').iloc[0]
    vals=np.array([
      a.cagr_equity_funding_gap,
      a.cagr_equity_carrier_choice+a.cagr_equity_internal_mix,
      a.cagr_strategic_TLT+a.cagr_strategic_IEF,
      a.cagr_strategic_GLD+a.cagr_strategic_DBC+a.cagr_BIL_held_income,
      a.cagr_dynamic_risk_parity+a.cagr_base_momentum+a.cagr_gold_shift+a.cagr_RV10+a.cagr_DBC_protection_and_restore,
      a.cagr_drift_and_rebalance_path+a.cagr_open_fill_and_cashflow,a.cagr_transaction_fees])*100.
    labels=['Equity funding','Equity carrier and mix','Treasuries','GLD / DBC / BIL','Allocation and guards',
            'Drift and execution','Trading costs']
    fig,ax=plt.subplots(figsize=(10.5,4.8),layout='constrained')
    prior=np.r_[0.,np.cumsum(vals)[:-1]]
    loc=np.arange(len(vals))
    ax.bar(loc,vals,bottom=prior,color=['#1e6a9f' if x>0 else '#b35843' for x in vals],width=.65)
    ax.bar([len(vals)],[sum(vals)],color='#193958',width=.62)
    ax.axhline(0.,linewidth=1.,color='#8494a2')
    for i,val in enumerate(vals):
        end=prior[i]+val
        ax.text(i,end+(.18 if val>=0. else -.28),f'{val:+.2f}',ha='center',fontsize=8)
    ax.text(len(vals),sum(vals)-.29,f'{sum(vals):+.2f}',ha='center',fontsize=8)
    ax.set_xticks(np.arange(len(vals)+1),labels+['Net gap'],rotation=18,ha='right')
    ax.set_ylabel('CAGR gap versus SPY (percentage points)')
    ax.grid(axis='y',alpha=.2)
    return chart(fig,'A4 相对 SPY 的净年化收益缺口瀑布图',
             '各项为逐日财富桥按同一比例映射至年化百分点。股票资金的静态尺度是账面参照。')


def risk_matrix(assets):
    k=assets[assets.route.eq('A4')].set_index('asset').reindex(ASSETS)
    cols=['avg_capital','avg_forecast_euler','additive_own_CAGR','max_drawdown_contribution']
    v=k[cols].to_numpy()*100.
    scale=np.maximum(abs(v).max(axis=0),1e-12)
    fig,ax=plt.subplots(figsize=(8.4,4.1),layout='constrained')
    ax.imshow(v/scale,cmap='RdBu',vmin=-1,vmax=1,aspect='auto')
    for (i,j),val in np.ndenumerate(v):
        ax.text(j,i,f'{val:+.2f}%',ha='center',va='center',color='white' if abs(val/scale[j])>.58 else '#12304b')
    ax.set_xticks(range(len(cols)),['Capital','Ex-ante Euler','Linked own CAGR','Peak-to-trough'])
    ax.set_yticks(range(len(ASSETS)),ASSETS)
    return chart(fig,'A4 资金、事前风险、收益与最大回撤贡献矩阵',
                 '颜色按各列归一，单元格显示原有单位。危机贡献及边际替代见表和CSV。')


def captures_plot(p):
    a=p[p.window.eq('全期')].set_index('route').loc[[*PROBE,'SPY10','QQQ10','SPY40']]
    x=np.arange(len(a))
    fig,ax=plt.subplots(figsize=(8.3,3.2),layout='constrained')
    ax.bar(x-.18,a.up_capture*100,.36,color='#2877ac',label='Up-market capture')
    ax.bar(x+.18,a.down_capture*100,.36,color='#91b8d5',label='Down-market capture')
    ax.set_ylabel('SPY monthly capture (%)')
    ax.set_xticks(x,a.index)
    ax.legend(frameon=False,ncols=2)
    ax.grid(axis='y',alpha=.20)
    return chart(fig,'原始和固定加股强基准的牛熊捕获率','以 SPY 正负收益月分组，比较几何月收益。')


def tape_plot(tape):
    a=tape[tape.route.eq('A4')&tape.scope.eq('independent-event')].copy()
    values=(a[['pnl_TLT','pnl_IEF','pnl_GLD','pnl_DBC','pnl_BIL']].assign(
          equity=a.pnl_SPY+a.pnl_QQQ))[['equity','pnl_TLT','pnl_IEF','pnl_GLD','pnl_DBC','pnl_BIL']]
    fig,ax=plt.subplots(figsize=(9,5.8),layout='constrained')
    v=values.to_numpy()*100.
    target=max(1,abs(v).max())
    pic=ax.imshow(v,cmap='RdBu',vmin=-target,vmax=target,aspect='auto')
    fig.colorbar(pic,ax=ax,label='Linked episode contribution (pp)',fraction=.035)
    ax.set_xticks(range(6),['Equity','TLT','IEF','GLD','DBC','BIL'])
    ticks=np.arange(0,len(a),max(1,len(a)//15))
    ax.set_yticks(ticks,[a.start.iloc[i] for i in ticks],fontsize=8)
    return chart(fig,'事先定义的独立压力事件和 A4 实际配置资金损益',
                 '压力事件按冻结规则识别和合并。每行使用事件复利后的实际资产业绩贡献。')


def frontier(f,o):
    figure,axes=plt.subplots(1,2,figsize=(11,4.9),layout='constrained')
    h=f[f.bps.eq(10)&f['mode'].eq('regular')]
    z=o[o.bps.eq(10)&o['mode'].eq('regular')]
    colors={'F1':'#24639a','F2':'#689dbb','F3':'#216989'}
    for axis,t,title in zip(axes,[h[~h.control_only],z],['F1 / F2 Frozen-clock paths','F3 Future information, monthly'],strict=True):
        for i,row in enumerate(t.itertuples()):
            if not row.stock_target_cap_pass and row.layer=='F2':
                axis.scatter(row.max_drawdown*100.,row.cagr*100.,facecolors='none',edgecolors=colors[row.layer])
            else:
                axis.scatter(row.max_drawdown*100.,row.cagr*100.,color=colors[row.layer],s=25)
            if row.route in (*PROBE,'SPY10','QQQ10','SPY40','F2-MIX-45','F2-MIX-50','F2-SPY-50','O-JOINT','O-EQ','O-DEF'):
                axis.annotate(row.route,(row.max_drawdown*100.,row.cagr*100.),fontsize=7.5,
                              xytext=(4,[3,-6,8,-8][i%4]),textcoords='offset points')
        axis.axhline(h[h.route.eq('SPY')].cagr.iloc[0]*100.,color='#10466d',ls='--',linewidth=.9)
        axis.axvline(DD_LIMIT*100.,color='#aa593f',ls='--',linewidth=.9)
        axis.set(title=title,xlabel='Maximum drawdown (%)',ylabel='CAGR (%)')
        axis.grid(alpha=.2)
    return chart(figure,'冻结前沿、结构诊断和按月事后反事实曲线',
             '空心标记为执行订单目标超过 50% 的结构边界。蓝、红虚线分别为 SPY 年化和回撤上限。无摩擦日频包络另列。')


def independent(out):
    q=pd.read_csv(out/'daily_return_bridge.csv.gz')
    g=pd.read_csv(out/'return_gap_attribution.csv')
    f=pd.read_csv(out/'executable_frontier.csv')
    x=pd.read_csv(out/'oracle_frontier.csv')
    p=json.loads((out/'baseline_reproduction.json').read_text('utf8'))
    assert p['status']=='PASS' and p['variant_cost_mode_checks']==225
    vals=[]
    for k,e in q.groupby('route'):
        assert len(e)==4654 and e.date.is_unique
        first=np.prod(1.+e.net_return)
        v=np.prod(1.+e.SPY_net_return)
        obs=g[g.route.eq(k)&g.window.eq('全期')].iloc[0]
        np.testing.assert_allclose(first-v,obs.actual_cumulative_difference,rtol=0.,atol=3e-12)
        cols=[i for i in g.columns if i.startswith('cagr_')]
        np.testing.assert_allclose(obs[cols].astype(float).sum(),obs.actual_cagr_difference,rtol=0.,atol=3e-12)
        vals.append(dict(route=k,wealth_difference=first-v,cagr_difference=obs.actual_cagr_difference))
    computed=f.stock_target_cap_pass & f.within_drawdown_cap & f.beats_net_SPY
    assert computed.equals(f.passes_joint_gate)
    assert (f.stock_close_cap_pass&computed).equals(f.passes_strict_mark_gate)
    assert not x.tradeable.any()
    js(out/'independent_recheck.json',dict(status='PASS',f1_variants_cost_modes=len(f[f.layer.eq('F1')]),
       joint_gate_matches=True,oracle_isolation=True,bridge_checks=vals,
       max_daily_residual=float(q.unexplained_residual.abs().max())))


def index(out):
    use=[p.name for p in sorted(out.iterdir()) if p.is_file() and p.name not in ('manifest.sha256.json','evidence_index.md',PACKAGE)]
    files=[*use,'evidence_index.md']
    if (out/PACKAGE).is_file():files.append(PACKAGE)
    md(out/'evidence_index.md','\n'.join([
        '# AW-X X2 固定证据','','冻结基线 `ERC100-M4375@1.2.0`。本次为已见历史的可行性诊断。',
        '',f'[X1 正式裁决]({REPO}{REVIEW}/{HUB}/planning_review_x1_qqq_20261211.md) · [Planning]({PLAN})',
        '','## 复现','','解压独立包，安装包内 requirements-x2.txt，从解压目录运行。','',
        '```sh','python -m tools.market.all_weather_awx2','```','',
        f'- [离线复现包]({PACKAGE})','- [SHA256 清单](manifest.sha256.json)',
        *(f'- [{n}]({n})' for n in use),'','## 源码','',*(f'- [{n}](../../../../tools/market/{n})' for n in SOURCE_NAMES)]))
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in files},
       sources={f'tools/market/{n}':sha(ROOT/'tools/market'/n) for n in SOURCE_NAMES}))


def render(out,z):
    inv=inventory(out)
    read=lambda n:pd.read_csv(out/n)
    gap=read('return_gap_attribution.csv')
    asset=read('asset_risk_efficiency.csv')
    p=read('equity_participation.csv')
    j=read('joint_risk_events.csv')
    a=read('executable_frontier.csv')
    oracles=read('oracle_frontier.csv')
    priority=read('research_priority_matrix.csv')
    main=a.query('bps==10 and mode=="regular"').set_index('route')
    trades=read('cash_matched_controls.csv')
    beta=read('bootstrap_uncertainty.csv')
    g=gap[gap.window.eq('全期')].set_index('route')
    finite=oracles[oracles.bps.isin((5,10,20))&oracles['mode'].eq('regular')]
    cap=z['best_under_target_cap']
    fixed=z['F2_best_both_equity_caps']
    headline=f'在已测固定集合内，原始净年化超过 SPY 且满足回撤目标的方案为 {len(z["executable_joint_passes"])} 个。'
    strict='冻结样本中，收盘股票上限和回撤线上没有同时合格的路径。' if z['best_under_strict_close_cap'] is None else (
       '同时满足严格收盘股票上限和回撤线的最佳点为 '+z['best_under_strict_close_cap']['route']+'。')
    sections=[]
    def add(id,title,body):
        sections.append((id,title,f'<section id="{id}"><h2>{title}</h2>{body}</section>'))
    add('gap','收益缺口',
       f'<p>基线净年化 {pc(z["baseline_cagr"])}，同窗 SPY 为 {pc(z["SPY_cagr"])}。股票长期资金配置与风险预算压低了股市风险溢价的参与程度，防御资产收入和配置机制部分抵消这一缺口。</p>'
       +waterfall(gap)
       +table(('方案','净年化','最大回撤','缺口（百分点）','股市配置项','债券累计缓冲折年','动态风险平价＋基础动量＋RV10'),
         [(k,pc(main.loc[k,'cagr']),pc(main.loc[k,'max_drawdown']),pp(g.loc[k,'actual_cagr_difference']),
           pp(g.loc[k,'cagr_equity_funding_gap']),pp(g.loc[k,'cagr_strategic_TLT']+g.loc[k,'cagr_strategic_IEF']),
           pp(g.loc[k,'cagr_dynamic_risk_parity']+g.loc[k,'cagr_base_momentum']+g.loc[k,'cagr_RV10'])) for k in PROBE]))
    add('capital','资产资金、收益与风险预算',
        risk_matrix(asset)
        +table(('资产','资金','Euler风险','自身年化','实际组合贡献','日 ES95 尾损贡献','最大回撤段','正贡献压力窗口','重平衡费用'),
          [(x.asset,pc(x.avg_capital),pc(x.avg_forecast_euler),pc(x.absolute_asset_CAGR),pc(x.additive_own_CAGR),
            pc(x.ES95_portfolio_tail_contribution,3),pc(x.max_drawdown_contribution),x.crisis_positive_windows,
            f'USD {x.rebalance_execution_cost_USD:,.0f}') for x in asset[asset.route.eq('A4')].itertuples()])
        +'<p>日度1个百分点边际诊断使用现金或其他腿同比融资。金额受前一日持仓和该腿的可用额度限制。逐日持仓漂移和费用可对账，未将单腿收益解释为最优替代结论。</p>')
    add('capture','股票上涨参与与风险估计滞后',
        captures_plot(p)+f'<p>{z["H1_H5"]["H3"]["detail"]} 短窗口预测误差更低时，仍需独立证明它能够改善组合交易及恢复阶段参与。</p>')
    add('joint','共同损失与危机防御',
        tape_plot(j)+f'<p>{z["H1_H5"]["H4"]["detail"]}</p>'
        +table(('A4事件','开始','结束','股债共同下跌日','债金共同下跌日','净收益','事件回撤','相对同现金静态'),
          [(x.event,x.start,x.end,x.stock_bond_joint_days,x.bond_gold_joint_days,pc(x.portfolio_net_return),
            pc(x.local_drawdown),pp(x.allocation_minus_cash_matched_static))
           for x in j[j.route.eq('A4')&j.scope.eq('independent-event')].nsmallest(7,'portfolio_net_return').itertuples()]))
    add('frontier','三层收益和回撤可行前沿',
        f'<p>按冻结目标上限与回撤要求，年化最高为 {cap["route"]} 的 {pc(cap["cagr"])}，距 SPY {z["return_gap_to_SPY"]*100:.2f} 个百分点。{strict} F2 中同时守住股票目标与收盘上限的最高收益路线为 {fixed["route"]}，年化 {pc(fixed["cagr"])}，回撤 {pc(fixed["drawdown"])}。</p>'
        +frontier(a,oracles)
        +table(('按月事后反事实','单边成本 bp','净年化','最大回撤','同时过门槛'),
          [(x.route,int(x.bps),pc(x.cagr),pc(x.max_drawdown),'是' if x.passes_joint_gate else '否') for x in finite.itertuples()])
        +f'<p>逐日无摩擦包络为 {pc(z["optimistic_daily_CAGR"])} 年化、{pc(z["optimistic_daily_MDD"])} 回撤。它每天使用尚未发生的收益挑选资产，允许全现金且省略成交和交易费用，规模不可用于推断策略收益。按月反事实选择同样使用未来信息。</p>'
        +table(('同现金控制','冻结对照实际BIL','静态实际BIL','残差（百分点）'),
          [(x.route,pc(x.reference_actual_BIL,4),pc(x.matched_actual_BIL,4),pp(x.residual,5)) for x in trades.itertuples()]))
    add('priorities','假设裁决与后续优先级',
      table(('假设','证据裁决','依据'),[(k,v['verdict'],v['detail']) for k,v in z['H1_H5'].items()])
      +table(('优先级','方向','研究裁决','事件及比较样本','与旧研究关系'),
            [(x.rank,x.direction,x.verdict,x.independent_events,x.prior_overlap) for x in priority.itertuples()])
      +f'<p>唯一优先方向为 {z["recommended_direction"]}。不以样本内权重充当候选。63 日复验保留 {int(beta[beta.block.eq(63)].effective_nonoverlap_blocks.max())} 个完整非重叠块，并用 21 和 126 日敏感性及家族区间披露不确定性。</p>'
      +table(('既有机制','历史裁决','X2处置'),[(x.mechanism,x.prior_status,x.scope_X2) for x in inv.itertuples()]))
    add('audit','复算和交付',
        f'<p>冻结 A0、A4、A6 及强基准均包含在 225 个策略、成本和时钟验证中。独立复算重建逐日财富并核对费用、风险上限及 Oracle 分类。全窗属于已见历史。</p><p><a href="evidence_index.md">固定证据索引</a> · <a href="{PLAN}">Planning 手动转达位置</a></p>')
    nav=''.join(f'<a href="#{id}">{title}</a>' for id,title,_ in sections)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS AW-X X2 · 收益缺口与可行性</title><style>{CSS}</style>
<body><header><h1>全天候离 SPY 还有多远？</h1><p>QuantSaaS · {VERSION} · 2008-06-02 至 2026-11-30</p><p>{headline}</p></header>
<main><nav>{nav}</nav>{''.join(i[2] for i in sections)}</main></body></html>''',encoding='utf-8',newline='\n')
    md(out/'objective.md',f'# AW-X X2 收益缺口与可行性\n\n{headline}\n\n基线 `{BASELINE}`。检验股票参与、已有防御腿机会成本、估计滞后、跨资产共同压力与收益回撤前沿。股票限制采用50%目标和严格收盘两种口径。')
    md(out/'hypothesis_verdicts.md','\n'.join(['# X2 假设裁决','',headline,'',*[
        f'## {k} {v["verdict"]}\n\n{v["detail"]}\n' for k,v in z['H1_H5'].items()],
        '观察区域为冻结的已见历史。对照和账面恒等式不能识别全部因果交互。F3事后反事实仅为诊断。']))
    md(out/'next_experiment_protocol.md',f'''# 待评审的下一方向

以战略股票资金与防御融资效率为唯一优先方向。用本轮严格资本界照和已冻结强基准，优先验证尾部条件下的融资路径差异。若另有授权，事前只登记一个主要机制，保留同真实股票敞口、同现金及可交易成本的对照，并使用独立评估或前瞻证据。次级观察方向为多腿共同风险。

本轮 X2 完成时研究候选为 null。未派发 X3。
''')
    independent(out)
    index(out)
