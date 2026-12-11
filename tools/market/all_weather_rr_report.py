"""Render and index the fixed AW-RR historical research evidence."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_rr import PROTOCOL,REPO,ROOT,VERSION,X1
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658'
CODE=['all_weather_rr.py','all_weather_rr_forecast.py','all_weather_rr_marginal.py','all_weather_rr_report.py','all_weather_rr_verify.py']


def pct(x):
    return '—' if not np.isfinite(x) else f'{x:.2%}'


def num(x):
    return '—' if not np.isfinite(x) else f'{x:.3f}'


def supporting_text(out,v,corr,decision):
    md(out/'objective.md',f"""# {VERSION} 收益风险联合评价

RR-0 建立七资产、固定股票组和组合边际评价。RR-1 核验价格质量是否有超过长期收益、基础动量和 RV10 的独立增量。正式六资产基线为 ERC100-M4375@1.2.0。

远期目标为扣费 CAGR 超过同窗 SPY 且最大回撤不超过 15.7748%。本轮研究对象为可审计的预测与固定局部快照。

[预注册]({REPO}/commit/{PROTOCOL}) · [Planning]({PLAN})
""")
    md(out/'candidate_selection.md',f"""# RR-1 候选裁决

{decision}

- 主候选 {v['candidate'] or 'null'}。输入固定版本参见预注册。
- I5 相对 E1 的主63日MSE改善 {pct(v['I5_MSE_gain_vs_E1'])}，相对I3改善 {pct(v['I5_MSE_gain_vs_I3'])}。
- I5 的 Rank IC {v['I5_mean_rank_IC']:.4f}，比I3低 {-v['I5_rank_IC_edge_vs_I3']:.4f}。正IC占 {pct(v['I5_positive_rank_IC'])}。
- 有效期 {v['first']} 至 {v['last']}。{v['primary_63_dates']} 个联合月末，{v['independent_intervals']} 个非重叠标签。
- MSE 家族 {v['gates']['mse']['status']}，Rank IC 家族 {v['gates']['rank']['status']}。区间、Holm 校正和反证见 prediction_verdict.json。
""")
    md(out/'rejected_hypotheses.md',f"""# 失败证据与尚未回答的问题

原确认性门槛与裁决见 candidate_selection.md。E1–E5、I0–I4 结果全部保留；组间、组内和边际诊断采用各自原始预测任务口径。绝对收益主目标保持 P-A。

- SPY 和 QQQ 的历史日收益相关性 {corr:.3f}。统计重采样以同日的联合资产结构为单位。
- 股票风格解释限于价格收益、跟踪误差和 SPY Beta。缺少可靠行业或成长因子，无法识别独立 Alpha。
- 63日 ES95 实际只有4个尾部日。短窗Calmar受回撤窗口起点影响。1pp结果为费前固定快照，10bp两腿费用以估计量单列。
- 全部历史为已见历史。常规开盘与现金总回报采用冻结面板。供应商版本只支持历史比率重放。
""")
    md(out/'hierarchical_risk_budget_protocol.md',"""# RR-2 两层预算预登记

宏观组以原风险预算 b 为锚，在得到独立预测证据后采用正值、向1收缩且有上下界的 q，归一化 bᵢqᵢ/Σbⱼqⱼ。同时约束变化、保留防御底仓。q的映射和阈值等待 Planning 冻结。

股票组保持总预算，仅调整 SPY 与 QQQ 的组内风险份额。用联合协方差检查实际股票 Euler 风险、资金、Beta 及换手。若新评价与动量重叠，先验证替代，再评估叠加。策略时钟仍用月末收盘、下一常规开盘。
""")
    md(out/'next_experiment_protocol.md',f"""# 下一阶段冻结草案

{decision}

若未来单独授权，以原六资产、固定七资产、固定股权预算、固定股票组内比例、同股票资金、同股票风险、同价格Beta、同实现波动、事前8%上限、原动量/RV10、v5对照及平均预算匹配静态模型作为强基准。由BIL向下降风险，留存配平残差。

冻结费用5/10/20bp、两类额外一日成交延迟、原历史阶段及去最大贡献年份和事件。10bp同风险CAGR至少提高0.30个百分点，20bp维持方向，至少两阶段支持，最大回撤恶化至多0.5个百分点，ES95相对恶化至多5%，下跌捕获恶化至多3个百分点。

RR-3 再比较风险平价锚定均值方差、边际Sharpe、旧最大Sharpe/Sortino与CVaR/CDaR约束。RR-4 完成战术模块消融。RR-5 等AW-X独立验收后验证2×2归因。RR-6 等收益和配置机制明确后再验证分档保护与恢复。各阶段均需独立授权。
""")
    md(out/'metric_definitions.md',"""# 指标、费用与时钟

- 观察窗为63、252、756个已完成日收益，月末观测。总回报为∏(1+r)−1，CAGR为(1+总回报)^(252/n)−1，算术年化为252×平均日收益。正收益与正超额比例使用日频。回撤以起始财富1为初始峰值，持续天数为交易日。
- BIL为现金参照，超额累计为两条复利收益差。Sharpe分母为日超额样本波动，Sortino分母为日超额负部平方在全窗的均方根，年化乘√252。Calmar为CAGR除以最大回撤。ES95为最差ceil(5%×n)个日收益的平均损失；极端损失为日收益低于−2%。
- 股票组影子指数按月末冻结50/50，下一开盘先计旧仓隔夜变化再复位各半，月内自然漂移。影子指数费前，AW-X原固定组合逐腿扣费。跟踪误差为QQQ减SPY日收益差的年化波动，Beta为协方差除以SPY方差。捕获率按SPY涨或跌月份的几何年化比。
- 协方差使用210日25%对角收缩并年化。资产方差贡献为wᵢ(Σw)ᵢ，年化波动贡献再除以σ，风险占比再除以σ。收益贡献wᵢμᵢ，μ只用事前超额估计。资金守恒下两腿的Sharpe梯度之差为边际价值。
- 组间、组内的1pp快照按原股50%/债65%/金30%/商品30%资本上限核验。标签从下一常规开盘到第H收盘；每次快照独立计价。静态权重期内自然漂移。
- 逐年扩展以标签成熟日严格早于年度首个预测日为边界。至少五年成熟训练时间；全年冻结模型。月频配对Bootstrap将21/63/126日映射为1/3/6个原点，每项2,000次；同日期全资产共同重采样。延迟测试使用上一交易日特征，标签保持相同执行日。
""")


def render(out):
    read=lambda n:pd.read_csv(out/(n+'.csv'))
    load=lambda n:json.loads((out/(n+'.json')).read_text('utf8'))
    v=load('prediction_verdict')
    base=load('baseline_reproduction')
    q=read('rolling_quality_scores')
    eq=read('spy_qqq_relative_efficiency')
    e=eq[eq.origin.eq('full')].iloc[0]
    anchors=read('evaluation_anchor_registry')
    latest=q.date.max()
    spot=q[q.date.eq(latest)]
    f=read('forecast_comparison').query('level=="P-A" and horizon==63 and delay==0 and subset=="all"')
    rank=read('rank_ic_diagnostics').query('level=="P-A" and horizon==63 and delay==0 and subset=="all"').set_index('model')
    e4=f[f.model.eq('E4')].iloc[0]
    pc=read('equity_relative_forecast').query('horizon==63 and delay==0 and subset=="all" and model in ["E1","I1","I3","I5"]')
    pg=read('group_level_forecast').query('horizon==63 and delay==0 and subset=="all" and model in ["E1","I3","I5"]')
    risk=read('marginal_risk_contribution').query('origin==@latest').merge(
        read('marginal_return_contribution').query('origin==@latest and model=="E1"'),on=['anchor','origin','asset'])
    marg=read('marginal_efficiency_forecast').query('anchor=="RR-B1" and subset=="all"')
    support=read('independent_sample_support').query('horizon==63 and delay==0')
    decision=('提交I5等待独立评审，再决定是否启动RR-2。' if v['candidate'] else
              '主候选为空，建议停止收益质量驱动的RR-2推进，保留资产、股票组和组合边际诊断。')
    supporting_text(out,v,e['corr'],decision)
    c=eq[eq.lookback.eq(252)]
    fig,ax=plt.subplots(figsize=(10.5,3.2),layout='constrained')
    ax.plot(pd.to_datetime(c.origin),c['corr'],label='252-session correlation',color='#285389')
    ax.plot(pd.to_datetime(c.origin),c.QQQ_beta,label='QQQ beta to SPY',color='#087f68')
    ax.grid(axis='y',alpha=.2)
    ax.legend(frameon=False,ncols=2)
    p1=chart(fig,'SPY与QQQ的滚动相关性和Beta','Beta与相关性均由此前可见的总回报计算。')
    fig,ax=plt.subplots(figsize=(10.5,3.1),layout='constrained')
    bar=f.set_index('model').mse_gain_e1
    ax.bar(bar.index,100.*bar,color=['#087f68' if k=='I5' else '#7493a8' for k in bar.index])
    ax.axhline(2,color='#ae6244',ls='--')
    ax.set_ylabel('MSE improvement vs E1 (%)')
    ax.grid(axis='y',alpha=.2)
    p2=chart(fig,'各模型相对E1的63日误差改善','正值表示误差下降，虚线为2%工程线。')
    layout=[]
    def section(key,name,body):
        layout.append((key,name,f'<section id="{key}"><h2>{name}</h2>{body}</section>'))
    section('baseline','风险平价与固定评价锚点',
      f'<p>冻结基线年化 {pct(base["baseline_10bp"]["cagr"])}，最大回撤 {pct(base["baseline_10bp"]["max_drawdown"])}，同窗扣费SPY年化 {pct(base["same_window_SPY_10bp_CAGR"])}。把资产风险分散以后，RR-1 追问收益质量能否提前判断这些风险是否值得承担。</p>'
      +table(('锚点','原固定证据','目标数','平均股票资金','平均股票Euler风险'),
         [(a.anchor,a.reused_awx_route,a.snapshot_count,pct(a.average_equity_capital),pct(a.average_equity_euler)) for a in anchors.itertuples()]))
    section('quality','多时间尺度与股票组内部风险',
      f'<p>{latest} 月末。BIL为超额参照，股票组在跨组证据中只计一次。历史SPY/QQQ日收益相关为 {e["corr"]:.3f}，QQQ对SPY的Beta为 {e["QQQ_beta"]:.3f}，各半股票组中QQQ贡献 {pct(e["equity50_qqq_risk_share"])} 的股票组风险。</p>'
      +table(('资产','观察日','累计超额','年化波动','Sharpe','Sortino','Calmar','日ES95','尾样本'),[
       (a.asset,a.lookback,pct(a.compounded_excess),pct(a.volatility),num(a.sharpe),num(a.sortino),num(a.calmar),pct(a.daily_es95),a.tail_days)
       for a in spot.itertuples()])+p1)
    section('marginal','组合边际收益与风险',
      '<p>以下为当期权重、Euler风险与E1事前收益贡献。组间和组内均附1pp资金守恒快照。</p>'
      +table(('锚点','资产','资金权重','方差贡献','波动贡献','风险占比','预期年化超额贡献'),[
       (a.anchor,a.asset,pct(a.weight_x),f'{a.variance_contribution:.5f}',pct(a.volatility_contribution),pct(a.risk_share),pct(a.EC))
       for a in risk.itertuples()])
      +table(('RR-B1局部快照','模型','评价目标','MAE','方向准确率','日期内IC'),[
       (a.layer,a.model,a.target,f'{a.mae:.5f}',pct(a.direction_accuracy),num(a.day_rank_ic)) for a in marg.itertuples()]))
    section('forecast','预期收益与原动量的独立增量',
      f'<p>主63日I5相对E1的MSE改善 {pct(v["I5_MSE_gain_vs_E1"])}，相对I3改善 {pct(v["I5_MSE_gain_vs_I3"])}。股票组的预测差异另列，行业或成长因子不足以归因为Alpha。</p>'
      +f'<p>E4相对E1降低历史误差 {pct(e4.mse_gain_e1)}。它使用原趋势状态和长期先验，属于已有信号的条件均值诊断。</p>'
      +table(('模型','MSE','MAE','方向准确率','Rank IC'),[(a.model,f'{a.mse:.5f}',f'{a.mae:.5f}',pct(a.direction_accuracy),
        num(rank.loc[a.model,'mean_ic']) if a.model in rank.index else '—') for a in f.itertuples()])
      +p2+table(('独立诊断','模型','MSE','方向准确率','相关性'),[(a.level,a.model,f'{a.mse:.5f}',pct(a.direction_accuracy),
        num(a.corr)) for a in pd.concat([pc,pg]).itertuples()]))
    section('uncertainty','历史覆盖、统计门槛与失败证据',
      table(('分段','可评估月末','非重叠区间','首个预测','末个预测','QQQ-SPY标签相关'),[
       (a.segment,a.origins,a.nonoverlap,a.first if isinstance(a.first,str) else '—',a.last if isinstance(a.last,str) else '—',
        num(a.equity_label_corr)) for a in support.itertuples()])
      +table(('检验家族','Holm p','主增量区间 / 原信息增量区间','裁决'),[
       (k,num(z['p_holm']),' / '.join(f'[{b["low"]:+.4f}, {b["high"]:+.4f}]' for b in z['intervals']),z['status'])
       for k,z in v['gates'].items()])
      +'<p>同日联合重采，每项2,000次。早期空窗源于756日观察窗及至少五年成熟训练。全部为已见历史。</p>')
    section('decision','后续两层风险预算',
      f'<p><strong>{decision}</strong></p><p>若未来有预测证据，组间以原战略预算乘收缩后的质量系数，组内只在总股票风险预算约束下调整SPY与QQQ，独立归因换手与费用。</p><p><a href="evidence_index.md">证据索引</a> · <a href="{PLAN}">Planning</a></p>')
    nav=''.join(f'<a href="#{k}">{name}</a>' for k,name,_ in layout)
    body=''.join(html for _,_,html in layout)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>收益风险联合评价 AW-RR</title>
<style>{CSS}</style><body><header><h1>哪些风险值得承担？</h1><p>{VERSION} · RR-0 与 RR-1</p>
<p>{decision}</p></header><main><nav>{nav}</nav>{body}</main></body></html>''',encoding='utf8',newline='\n')


def seal(out):
    files=[p.name for p in sorted(out.iterdir()) if p.is_file() and p.name not in ('evidence_index.md','manifest.sha256.json')]
    md(out/'evidence_index.md','\n'.join([
        f'# {VERSION} RR-0 / RR-1 固定证据','',
        f'[Planning]({PLAN}) · [预注册]({REPO}/commit/{PROTOCOL}) · [AW-X数据源]({REPO}/commit/{X1})',
        '', '## 离线复算','',
        '解压 reproduce-aw-rr.zip，使用 Python 3.11 与包内依赖清单，在解压目录运行：','',
        '    python -m tools.market.all_weather_rr','    python -m tools.market.all_weather_rr --phase report',
        '    python -m tools.market.all_weather_rr_verify','','## 工件','',
        *[f'- [{name}]({name})' for name in files],'- [manifest.sha256.json](manifest.sha256.json)',
        '', '## 源码','',*[f'- [{name}](../../../tools/market/{name})' for name in CODE]]))
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={k:sha(out/k) for k in [*files,'evidence_index.md']},
      sources={f'tools/market/{k}':sha(ROOT/'tools/market'/k) for k in CODE}))
