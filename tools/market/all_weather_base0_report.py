"""Build the BASE-0 standalone report and evidence index from diagnostic tables."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import js, md, sha
from tools.market.all_weather_stage1r_report import CSS, chart, table

FROZEN = 'ERC100-M4375@1.2.0'
VERSION = 'AW-NG-BASE@1.0.0'
PIN = 'e56aee0e01f7821ebf1567b5612b653063c6a7a7'
ARCHIVE = 'f4628230e6bda2be2085d40ee468b433b18320ea'
BASEOPS = f'https://github.com/chengquansen-comments/Quant/blob/{ARCHIVE}/research_hub/projects/ai-all-weather/operations.json'
SOURCE = f'https://github.com/chengquansen-comments/Quant/blob/{PIN}/reports/research/all-weather-next-generation'
SOURCE_NAMES = ('all_weather_base0.py','all_weather_base0_report.py')
LABELS = ['Raw ERC','Capital caps','Momentum','Fixed gold','RV10','Final target','Actual daily']


def percent(x):
    return '缺存档' if pd.isna(x) else f'{100*x:.2f}%'


def pp(x):
    return f'{100*x:+.2f}'


def figure_weights(m, z, events):
    fig,(a,b,c)=plt.subplots(3,1,figsize=(11,9),layout='constrained',
                              gridspec_kw={'height_ratios':[1.5,1.1,.85]})
    d=pd.to_datetime(m.date)
    for key, label, color in [('B_erc','Raw ERC','#285389'),('D_momentum','Momentum','#a54f41'),('G_final','Final target','#087f68')]:
        a.plot(d,m[key+'_SPY']*100,label=label,color=color,lw=1.35)
    for event in events.itertuples():
        a.axvspan(pd.Timestamp(event.trigger),pd.Timestamp(event.end),alpha=.10,color='#63748d')
    a.set_ylabel('SPY target (%)')
    a.legend(frameon=False,ncols=3)
    b.scatter(100*m.SPY_volatility_210,100*m.B_erc_SPY,s=15,alpha=.56,color='#285389',label='Raw ERC')
    b.scatter(100*m.SPY_volatility_210,100*m.G_final_SPY,s=14,alpha=.36,color='#087f68',label='Final target')
    b.set_xlabel('SPY 210-day realized volatility (%)')
    b.set_ylabel('SPY weight (%)')
    b.legend(frameon=False,ncols=2)
    stage=z['top2009']['stage_weights']
    x=np.arange(len(stage))
    c.bar(x,100*np.array(list(stage.values())),color=['#285389']*2+['#a54f41']*2+['#087f68']*3)
    c.set_xticks(x,LABELS,fontsize=9)
    c.set_ylabel('SPY weight (%)')
    for j,y in enumerate(stage.values()):
        c.text(j,100*y+.16,f'{100*y:.2f}',ha='center',fontsize=8)
    c.set_ylim(0,16.1)
    for panel in (a,b,c):
        panel.grid(alpha=.22)
        panel.spines[['top','right']].set_visible(False)
    return chart(fig,'月末股票目标权重、风险比与 2009 年权重拆解',
                 '灰色为主定义危机至恢复。2009 年柱为 126 日窗口内按交易日加权的最近有效目标，末柱为实际日均仓位。')


def figure_events(lag, contributions, peers):
    fig,(a,b,c)=plt.subplots(3,1,figsize=(11,10.5),layout='constrained',
                              gridspec_kw={'height_ratios':[1,1,1.1]})
    for (key,start),z in lag.groupby(['event','trigger'],sort=False):
        z=z[(z.trading_sessions_from_trough>=0)&(z.trading_sessions_from_trough<=126)]
        a.plot(z.trading_sessions_from_trough,100*(z.erc-z.pretrigger_erc),'o-',ms=3,lw=1.25,label=start)
    a.axhline(0,color='#888',lw=1)
    a.set_ylabel('ERC SPY vs. pre-trigger (pp)')
    a.set_xlabel('Trading sessions after trough')
    a.legend(frameon=False,ncol=3)
    w=contributions.head(5)
    xs=np.arange(len(w))
    names=[('strategic_stock_underweight','Strategic underweight','#183656'),
           ('risk_parity_vs_classic','ERC vs. classic','#6690bd'),('base_momentum','Momentum','#a54f41'),
           ('rv10','RV10','#087f68'),('compounding_cross_term','Compounding bridge','#9a7e55')]
    for j,(k,text,color) in enumerate(names):
        b.bar(xs+(j-2)*.155,100*w[k],width=.155,color=color,label=text)
    b.plot(xs,100*w.spy_minus_portfolio,'ko',label='Total gap',ms=4)
    b.set_xticks(xs,w.start)
    b.set_ylabel('SPY minus portfolio (pp)')
    b.legend(frameon=False,ncols=3,fontsize=8)
    show={'SPY':(7,-19),'60-40':(5,7),'B0':(-24,-17),'ERC':(-55,-19),
          'B3':(12,14),'S0':(-44,14),'SPY10':(8,3),'FIX-BIL5':(-53,1)}
    for row in peers[peers.case.isin(show)].itertuples():
        col=(100*row.volatility,100*row.cagr)
        c.scatter(*col,s=36,color='#087f68' if row.case=='S0' else '#285389',zorder=3)
        c.annotate(row.case,col,xytext=show[row.case],textcoords='offset points',fontsize=8)
    c.set_xlabel('Realized annual volatility (%)')
    c.set_ylabel('CAGR (%)')
    c.margins(x=.11,y=.12)
    for panel in (a,b,c):
        panel.grid(alpha=.24)
        panel.spines[['top','right']].set_visible(False)
    return chart(fig,'危机后的风险平价股票恢复、机会成本拆解与冻结强基准',
                 '事件图展示谷底后首 126 个交易日。机会成本柱使用可相加的日差额，黑点为实际复利差额。末图仅展示已归档同口径配置点。')


def render(out):
    summary=json.loads((out/'diagnostic_summary.json').read_text('utf-8'))
    main=json.loads((out/'baseline_reproduction.json').read_text('utf-8'))
    data=pd.read_csv(out/'stock_weight_diagnostics.csv')
    diag=pd.read_csv(out/'stock_weight_summary.csv')
    events=pd.read_csv(out/'crisis_recovery_events.csv').query("threshold == .15 and complete")
    counts=pd.read_csv(out/'crisis_coverage.csv')
    contributions=pd.read_csv(out/'opportunity_cost_attribution.csv')
    baseline=pd.read_csv(out/'existing_strong_baselines.csv')
    peer=baseline.query("bps == 10")
    lag=pd.read_csv(out/'recovery_weight_lag.csv')
    a=summary['top2009']
    aw=a['stage_weights']
    t=summary['after_trailing_63d_down']
    vol=summary['avg_absolute_sensitivity']
    opposite=diag.query("window == 63 and condition == 'negative and equity vol up; next 63d SPY nonpositive'").iloc[0]
    support=summary['main_complete']
    authors='QuantSaaS Lab'
    adjusted=next(x for x in main['cost_results'] if x['bps']==10)
    coverage=table(['回撤定义','独立入场','完整事件','左截断','右截断','完整覆盖年份','完整宏观时期','阈值重复触发'],
        [(percent(z.threshold),z.episodes,z.complete,z.left,z.right,z.disjoint_complete_years,
          z.complete_macro_clusters,z.repeated_touches_during_active) for z in counts.itertuples()])
    event_rows=table(['触发','谷底','恢复','危机最大回撤','ERC 恢复原权重滞后','恢复期 SPY 资金','SPY 总回报','组合净回报'],
        [(z.trigger,z.trough,z.recovered,percent(z.max_trough_dd),
          str(int(z.restored_erc_lag_sessions))+' 日' if pd.notna(z.restored_erc_lag_sessions) else '截至恢复尚未恢复',
          percent(z.actual_spy_recovery),percent(z.spy_recovery),percent(z.portfolio_recovery)) for z in events.itertuples()])
    peer_table=table(['冻结参考','SPY','TLT','IEF','GLD','DBC','BIL','CAGR','波动','最大回撤','ES95','Sharpe','Calmar','上涨捕获','下跌捕获','换手'],
        [(z.name,*[percent(getattr(z,'avg_'+k)) for k in ['SPY','TLT','IEF','GLD','DBC','BIL']],
          percent(z.cagr),percent(z.volatility),percent(z.max_drawdown),percent(z.daily_es95),
          f'{z.sharpe:.3f}',f'{z.calmar:.3f}',percent(z.up_capture),percent(z.down_capture),percent(z.turnover))
          for z in peer.itertuples()])
    means=table(['配置阶段','2009 机会窗口股票目标','全期股票平均权重'],
        [(label,percent(aw[k]),percent(summary['actual_daily_avg'] if k=='H_held' else summary['avg_stage_stock'][k]))
         for label,k in zip(['风险平价','资本权重约束','基础动量','固定金债转移','RV10','最终目标','实际日均实仓'],aw,strict=True)])
    order_text=f"SPY 近 210 日波动与 ERC 股票目标相关系数 {summary['rolling_vol_weight_correlation']:.2f}。股票波动的逐月变化与权重变化相关系数 {summary['covariance_change_correlation']:.2f}。近 63 日 SPY 为负的 {t['n']} 个月末中有 {t['decreases']} 个下调股票。"
    opportunity_text=f"2009 年窗口中 SPY 领先组合 {pp(a['gap'])} 个百分点。基于冻结经典配比的会计拆分显示，战略股票低配贡献 {pp(a['contributions']['strategic_stock_underweight'])} 个百分点，风险平价相对经典配比贡献 {pp(a['contributions']['risk_parity_vs_classic'])} 个百分点，基础动量贡献 {pp(a['contributions']['base_momentum'])} 个百分点，RV10 抵消 {abs(100*a['contributions']['rv10']):.2f} 个百分点。完整复利桥接及其他资产、费用见逐窗口归因。"
    path_text=f"{support} 个完整主事件均出现 SPY 恢复期收益领先组合，剔除 2009、2020 年谷底事件后仍有 {summary['positive_gap_excluding_2009_2020']}/{summary['recoveries_excluding_2009_2020']} 个。但 {summary['recoveries_with_erc_not_restored']} 个事件在 SPY 恢复前，股票风险平价目标尚未恢复至入场前水平。固定叠加 10% SPY 在相同危机恢复段的原始领先次数为 {summary['spy10_recovery_raw_wins']}/{support}，用全期配平波动诊断后为 {summary['spy10_recovery_matched_wins']}/{support}。"
    stale=[z for z in main['cost_results'] if abs(z['archived_table_gap_up_capture'])>1e-6 or abs(z['archived_table_gap_down_capture'])>1e-6]
    stale_text='，'.join(f"{z['bps']}bp 的上下行差分别为 {pp(z['archived_table_gap_up_capture'])}／{pp(z['archived_table_gap_down_capture'])} 个百分点" for z in stale)
    audit_note=('重新按 Stage 1R 的自然月几何捕获率定义核对。'+stale_text+'。与存档日净值重算一致，主口径 10bp 保持一致。' if stale else
                '三档捕获率表字段均与冻结日净值重算一致。')

    md(out/'objective.md',f"""
# 全天候底仓结构诊断

**{VERSION} · BASE-0 · {authors}**

研究当前底仓如何形成股票敞口，以及风险估计滞后能否解释危机后机会成本。使用冻结基线 {FROZEN} 和六只 ETF 的总回报序列，覆盖 2008-06-02 至 2026-11-30。历史样本均用于过往研究。

范围为冻结基线复现、逐层权重和事前风险贡献、同日期协方差结构反事实、独立危机恢复事件、已有强基准。主风险回撤为 15%，10% 和 20% 仅检查事件覆盖。现有研究归纳、下一阶段研究条件及裁决随证据交付。
""")
    md(out/'hypothesis_registry.md',f"""
# 假设登记

| 编号 | 问题与方法 | BASE-0 状态 |
|---|---|---|
| B1 | 股票风险上升是否压低 ERC 股票权重。月末权重、波动及主危机事件 | 历史描述相关成立。经济意义受 5 个独立事件限制 |
| B2 | 股票波动、其他风险腿和相关性如何改变解。逐月半正定协方差分解 | 已做权重局部反事实。收益研究待评审 |
| B3 | 固定风险预算是否应反映长期风险溢价。既有预算试验和等资本敞口对照 | 25%、35%、45%、55% 仅登记。未运行 |
| B4 | 同一资产大类内的工具选择 | 待核实股票风格指数含息收益与退市、国债久期和曲线发布时间、商品篮子展期与抵押品收益、黄金工具跟踪误差及成本。未新增标的或行情 |
| B5 | 再平衡与趋势相互作用 | 查阅原实验。待区分风险溢价、再平衡路径与费用 |
| B6 | 多指标收益风险前沿 | 复用既有参考点。新的多目标前沿待授权 |
| R3-RP-RECOVERY | 风险估计滞后造成反弹阶段股票参与不足 | 历史机制支持有限，未过事件门槛 |
""")
    md(out/'rejected_hypotheses.md',f"""
# 未通过证据与停止条件

- **R3 此轮启动未通过。** {support} 个完整主事件，要求至少 8 个、覆盖至少 3 年。10% 与 20% 只用于覆盖敏感性。
- **机会成本归因为单一 ERC 模块被否定。** {opportunity_text}
- **波动上升即可预测反弹缺乏支持。** 在 SPY 63 日下跌且股票波动上行的月份，未来 63 日 SPY 不涨的可观测反例有 {int(opposite.n)} 个。
- **资本锚独立优势缺证据。** 历史锚消融的区块区间跨零，并改变实际资产敞口。没有证据支持复做相同 50/50 结构。
- 对 Stage 1R 已拒绝的金债动态转移、组合保护、恢复与利率久期沿用原裁决。
""")
    md(out/'candidate_selection.md',f"""
# BASE-0 裁决

**不启动 BASE-1。当前唯一主候选为空。**

{order_text}

{path_text}

已有强基准证明改变股票资本暴露即可改变上涨参与度。2009 年机会窗口同时受到经典低股票占比、风险平价估计、基础动量及 RV10 回补影响。阶段平均差额及暴露效应按原路径会计核算。以静态提高风险预算、同实际股票敞口和等风险对照为前提，动态规则的独立收益仍待反证。

保留 R3-RP-RECOVERY 作为研究假设。固定 50/50 资本锚、长短风险估计、预算提高和前沿已经过往研究。战略预算若重开，需要先提交不同于既有结果的独立机制证据和唯一候选。
""")
    md(out/'next_experiment_protocol.md',f"""
# 下一阶段预注册协议草案

**版本范围** {VERSION} 的 BASE-1 提交框架。当前候选为无，执行状态为待 Planning 批准。

1. **重开门槛。** 危机恢复机制须至少 8 个完整可比事件、覆盖至少三年，确保 2009、2020 之外仍有独立有效事件。战略风险预算路线须提交独立长期风险溢价论证，并证明相对 v3 的实质差异。取得合格证据后事先提交唯一主候选和唯一区别，冻结目标与交易规则、停止条件、源代码、可见数据。当前 5 个完整事件触发停止。
2. **对照。** 固定 {FROZEN}、固定额外 10% SPY、固定提高股票风险预算、原固定资本权重锚、按实际日均股票敞口配平的静态策略及此前可见数据估计的 Walk-forward 配平，另列六资产敞口残差。
3. **风险匹配。** 并列原始账户、BIL 余量事后等波动和此前 252 日波动估计的事前 8% 目标。风险只向下降。事前月末更新并重新模拟真实成交和费用。
4. **执行。** 只用月末收盘时可见数据，下一常规开盘成交。验证前缀截断、预热、唯一订单、资金守恒和未知状态。费用为单边 5、10、20bp，额外一日延迟测试冻结股数与按原冻结目标重新计算股数两种口径。
5. **统计。** 连续账户历史为 2008-06-02 至 2026-11-30。分段 2008–2015、2016–2020、2021–2026。配对区块 63 日，敏感性 21／126 日，每项至少 2,000 次、固定种子。剔除 2009、2020、2022 年、最大正贡献年和事件及逐年逐事件留一。报告历史贡献剔除与独立可交易反事实的区别。
6. **晋级门槛。** 10bp 相对冻结基线及匹配真实股票敞口静态策略，等波动 CAGR 至少增加 0.30 个百分点，20bp 仍为正。超过固定额外 SPY 与固定预算的等风险对照。上涨捕获至少 +3 个百分点，下跌捕获恶化至多 3 个百分点，最大回撤恶化至多 0.5 个百分点，ES95 恶化至多 5%。至少两个历史分段增量为正，剔除最大贡献事件及延迟一日保持方向。点估计通过而区间跨零只登记 PROVISIONAL。
7. **停止。** 门槛缺失、匹配简单强基准解释优势、贡献依赖少数事件、或经济机制重复时停止。未批准的 25%、35%、45%、55% 股票预算档仅登记，其余预算按原风险预算比例缩放。后续前沿、工具选择、动量和再平衡、策略融合均单独评审。

当前无需执行正式候选，也未把局部诊断权重拼成新策略净值。
""")
    html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 全天候 BASE-0</title><style>{CSS}</style>
<header><h1>全天候底仓结构诊断</h1><p>{VERSION} · 2008-06-02 至 2026-11-30 · 冻结历史</p>
<p>股票风险上升时，风险平价经常降低股票权重。五个独立危机恢复事件撑不起下一轮择时实验。</p></header>
<main><nav><a href="#weights">权重生成</a><a href="#events">危机恢复</a><a href="#baselines">既有强基准</a><a href="#decision">候选裁决</a></nav>
<section id="weights"><h2>权重和风险贡献</h2><div class="grid">
<div class="metric"><strong>{percent(adjusted['cagr'])}</strong>10bp 基线年化收益</div>
<div class="metric"><strong>{percent(adjusted['max_drawdown'])}</strong>10bp 基线最大回撤</div>
<div class="metric"><strong>{main['sessions']:,}</strong>交易日</div>
<div class="metric"><strong>{main['monthly_targets']}</strong>月末目标</div></div>
<p>预算以 SPY、TLT、IEF、GLD、DBC 的 25%、15%、10%、25%、25% 风险份额输入。用 210 日协方差和 25% 对角收缩求解，再按资本上限、43.75% 基础动量、固定金债转移、RV10、DBC 保护的顺序生成目标。下一常规开盘执行。2026 年 11 月末目标有记录，成交超出统计窗口。</p>
{means}
<p>{order_text} 对局部权重变化做全部六种替换顺序的平均归因，股票自身波动、其他资产波动、相关性变化平均绝对效应分别为 {abs(100*vol['spy_vol_effect']):.2f}、{abs(100*vol['other_vol_effect']):.2f}、{abs(100*vol['correlation_effect']):.2f} 个百分点。固定风险预算在时间分解中贡献为零，横截面的五腿等预算反事实另列。各阶段风险贡献及预算偏差可下载。</p>
{figure_weights(data,summary,events)}<p>{escape(audit_note)}</p></section>
<section id="events"><h2>危机恢复和机会成本</h2>
<p>SPY 相对近 252 日峰值下跌至少 15% 触发，超过原峰值或回到原峰值才结束。谷底只作为事后统计，样本内重触发按同一事件计。宏观时期用 126 日间隔辅助归并。</p>
{coverage}{event_rows}
<p>{path_text}</p><p>{opportunity_text}</p>
{figure_events(lag,contributions,peer)}
</section>
<section id="baselines"><h2>既有简单强基准</h2><p>10bp、已见历史。历史 P0 50/50 单项消融沿用冻结的统计字段，缺少月捕获率存档，保留为单独档案。不同样本及旧口径未混合排名。</p>
{peer_table}</section>
<section id="decision"><h2>候选和下一阶段</h2>
<p>主观察只覆盖 {support} 个完整危机恢复事件。当前无主候选，建议关闭本轮诊断后暂停 BASE-1。预注册草案保留正式强基准、风险配平、费用、延迟和停止条件。新研究需另行评审。</p>
<p><a href="evidence_index.md">固定证据索引</a> · <a href="covariance_sensitivity.csv">协方差局部分解</a> · <a href="next_experiment_protocol.md">后续预注册草案</a></p></section>
</main></html>"""
    md(out/'index.html',html)
    md(out/'evidence_index.md',f"""
# BASE-0 固定证据索引

**{VERSION} · BASE-0 诊断已完成 · 建议暂停 BASE-1**

[独立 HTML](index.html) · [研究目标](objective.md) · [冻结执行协议](protocol.json) · [结构化摘要](diagnostic_summary.json) · [证据 SHA256](manifest.sha256.json)

- [基线复现](baseline_reproduction.json) · [既有研究查重](prior_research_inventory.csv) · [旧档案比较](reference/frozen_50_50_comparison.csv) · [旧档案协议](reference/frozen_50_50_protocol.json)
- [A–H 权重](allocation_pipeline.csv) · [风险预算归因](risk_budget_attribution.csv) · [协方差局部反事实](covariance_sensitivity.csv)
- [逐月股票权重、波动与标签](stock_weight_diagnostics.csv) · [关联与反例](stock_weight_summary.csv)
- [危机恢复事件库](crisis_recovery_events.csv) · [事件覆盖和截断](crisis_coverage.csv) · [恢复权重路径](recovery_weight_lag.csv)
- [机会成本拆分](opportunity_cost_attribution.csv) · [强基准全期](existing_strong_baselines.csv) · [强基准在事件内](existing_event_baseline_comparison.csv)
- [假设登记](hypothesis_registry.md) · [失败判定](rejected_hypotheses.md) · [候选裁决](candidate_selection.md) · [后续协议草案](next_experiment_protocol.md)

原研究链已归档。Stage 1R 基线、数据、模型与全部已拒绝机制按固定证据复用。 [Stage 1R 固定索引]({SOURCE}/stage1-recovery/stage1r_index.md) · [原关闭回执]({BASEOPS})

## 复现

从本证据提交的仓库根目录运行，或解压 Stage 1R 复现包并补齐本阶段两个源文件、已登记的参考资料与既有研究清单。Python 3.11 原依赖锁定在 Stage 1R 复现包。

    python -m tools.market.all_weather_base0 --out <结果目录>
    python -m tools.market.all_weather_base0_report --out <结果目录>

使用可选 --root 指向本地历史报告。可复现 50/50 基准输入来自 reference 子目录。运行前把该目录和 prior_research_inventory.csv 放入结果目录，可离线核对预先锁定的历史研究清单。报告引用的所有区间为已见历史。

[结构诊断源码](../../../tools/market/all_weather_base0.py) · [报告源码](../../../tools/market/all_weather_base0_report.py)
""")
    src_dir=Path(__file__).resolve().parent
    evidence=[f for f in out.rglob('*') if f.is_file() and f.name not in ('manifest.sha256.json',)]
    files={f.relative_to(out).as_posix():sha(f) for f in sorted(evidence)}
    code={'tools/market/'+k:sha(src_dir/k) for k in SOURCE_NAMES}
    js(out/'manifest.sha256.json',dict(version=VERSION,frozen_evidence=PIN,files=files,source_code=code))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',required=True,type=Path)
    render(parser.parse_args().out)
