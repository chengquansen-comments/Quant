"""Render the TIME-0 diagnostic dossier from frozen-ledger and snapshot artifacts."""
from argparse import ArgumentParser
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_time0 import OUT,ROOT,VERSION,KEYS
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

COLORS={'MOM':'#285389','RV10_eligible':'#a55732','DBC_protection':'#087f68'}
NAMES={'MOM':'基础动量','RV10_eligible':'RV10 最终资格','DBC_protection':'DBC 保护'}


def pct(v):
    return f'{100*v:.2f}%'


def pp(v):
    return f'{100*v:.2f}'


def signal_plot(summary):
    fig,(a,b)=plt.subplots(2,1,figsize=(10.8,6.6),layout='constrained',gridspec_kw={'height_ratios':[1.5,1.]})
    s=summary['independent_state_persistence']
    x=np.arange(5)
    for k,col in COLORS.items():
        counts=s[k]['horizons']
        y=np.array([100*counts[str(h)]['continuous_persistence'] for h in (1,5,10,21,63)])
        label={'MOM':'Momentum','RV10_eligible':'RV10 eligible','DBC_protection':'DBC protection'}[k]
        a.plot(x,y,'o-',color=col,lw=2,ms=5,label=label)
    a.set_xticks(x,[1,5,10,21,63])
    a.set_ylabel('Spells still uninterrupted (%)')
    a.set_xlabel('Trading sessions after an observed intramonth flip')
    a.set_ylim(0,106)
    a.legend(frameon=False,loc='upper right')
    book=summary['asset_deviation']
    assets=['SPY','TLT','IEF','GLD','DBC','BIL']
    b.bar(assets,[100*book[k]['avg_abs_guard_adjusted_gap'] for k in assets],color='#285389')
    for j,k in enumerate(assets):
        r=100*book[k]['avg_abs_guard_adjusted_gap']
        b.text(j,r+.085,f'{r:.2f}',ha='center',fontsize=8)
    b.set_ylim(0,4.2)
    b.set_ylabel('Average absolute target gap (pp)')
    for z in (a,b):
        z.grid(axis='y',alpha=.23)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'月内状态连续持续性及目标偏差','上图连续有效期逐事件统计，跨资产事件可重叠。下图对最近月末的 RV10 后目标只套用当日 DBC 仓位折扣作为参照。')


def conflict_plot(summary,f):
    fig,(a,b)=plt.subplots(2,1,figsize=(10.8,6.5),layout='constrained')
    k=list(KEYS)
    y=[100*summary['local_weight_effects'][a]['avg_isolate_day_L1'] for a in k]
    a.bar(k,y,color=['#547ca3','#285389','#a55732','#087f68'])
    a.set_ylabel('Mean isolated target shift, L1 (pp)')
    for i,n in enumerate(y):
        a.text(i,n+.13,f'{n:.2f}',ha='center',fontsize=8)
    a.set_ylim(0,max(y)*1.19)
    month=f[f.event.eq('月末') & f.period.ne('all')].set_index('period')
    dbc=f[f.event.eq('DBC状态翻转') & f.period.ne('all')].set_index('period')
    i=np.arange(len(month))
    b.bar(i-.19,month.positive_fills,.38,label='Month-end consolidated',color='#285389')
    b.bar(i+.19,dbc.positive_fills,.38,label='Intramonth DBC only',color='#087f68')
    b.set_xticks(i,month.index)
    b.set_ylabel('Actual next-open fills (days)')
    b.legend(frameon=False)
    for z in (a,b):
        z.grid(axis='y',alpha=.23)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'单模块理论目标量与冻结真实成交', '上图仅替换一个输入的理论目标差，含 BIL 且为六资产权重绝对差之和。下图独立显示冻结原策略实际成交。')


def build(out):
    s=json.loads((out/'diagnostic_summary.json').read_text('utf-8'))
    b=json.loads((out/'baseline_reproduction.json').read_text('utf-8'))
    state=s['independent_state_persistence']
    c=s['clock_conflict']
    f=s['official_execution']
    z=b['rates'][1]
    q=lambda n:pd.read_csv(out/n)
    prior=q('prior_research_inventory.csv')
    clock=q('decision_clock_matrix.csv')
    t=q('turnover_diagnostics.csv')
    word=[]
    for k,name in NAMES.items():
        y=state[k]
        word.append((name,y['comparable_intramonth_flips'],pct(y['horizons']['5']['continuous_persistence']),
                     pct(y['expires_before_month_end']),pct(y['weekly_seen_before_month_end']),
                     f"{y['median_wait_for_still_active_state']:.0f}"))
    p=table(['原信号','月内可比较翻转','连续5日不变','月末前该状态结束','周末提前读到该段状态','仍有效的翻转等待月末中位交易日'],word)
    effects=s['asset_deviation']
    e=table(['资产','日均绝对偏差 pp','95%绝对偏差 pp','超过1pp日占比','偏差区间时长中位日','涉及月份'],
        [(k,pp(r['avg_abs_guard_adjusted_gap']),pp(r['p95_abs_guard_adjusted_gap']),
          pct(r['in_reporting_band_day_share']),r['median_band_spell_length'],r['band_months'])
         for k,r in effects.items()])
    matrix=table(['模块','信号及窗口','正常计算','目标时钟','执行'],
       [(v.module,v.formula,v.calculation_frequency,v.target_frequency,v.execution_frequency)
        for v in clock.itertuples()])
    summary=f"""
# TIME-0 时间尺度机制证据

**{VERSION} · 暂停 TIME-1**

1. **时序核验。** 冻结历史 {s['baseline_daily']:,} 个交易日，{s['monthly_targets']} 个月末目标，{s['pure_week_observations']} 个真实周末观察。最后一个目标在 2026-11-30 收盘生成，开盘成交在样本外。10bp 年化 {pct(z['cagr'])}，最大回撤 {pct(z['max_drawdown'])}，波动 {pct(z['volatility'])}，Sharpe {z['sharpe']:.4f}，Calmar {z['calmar']:.4f}，上下行捕获 {pct(z['up_capture'])}／{pct(z['down_capture'])}。三档逐日净值及月目标匹配，历史前缀核验通过。
2. **信号窗口、观察、目标、成交分别度量。** 基础动量使用距今 210 至 21 日的趋势，本身跳过近 21 日。安全时序中的等到月末来自决策制度。仍存活到月末的 MOM／RV10 翻转中位等待均为 {state['MOM']['median_wait_for_still_active_state']:.0f} 个交易日。二者分别有 {pct(state['MOM']['expires_before_month_end'])} 和 {pct(state['RV10_eligible']['expires_before_month_end'])} 的翻转在到期前结束。连续五日保持仅 {pct(state['MOM']['horizons']['5']['continuous_persistence'])} 和 {pct(state['RV10_eligible']['horizons']['5']['continuous_persistence'])}。DBC 连续五日为 {pct(state['DBC_protection']['horizons']['5']['continuous_persistence'])}，原策略已经每日观察。
3. **跨资产和跨期。** SPY 月内日均绝对目标差 {pp(effects['SPY']['avg_abs_guard_adjusted_gap'])} 个百分点，1 个百分点以上的同向偏差时长中位数 {effects['SPY']['median_band_spell_length']:.0f} 日。IEF 对应 {pp(effects['IEF']['avg_abs_guard_adjusted_gap'])} 个百分点。各资产、各时代的持续性见 CSV。月内较大资本差可以出现在每个冻结大段；没有验证这些差额是可兑现的因果损失。观察事件可能重叠，不能直接视为独立交易日。
4. **冲突与成本。** 月内 {c['non_month_end_dates']:,} 日中，{c['dates_with_opposing_effects']:,} 日至少一条资产腿存在两个方向相反的单步效果。理论加总绝对权重差中 {pct(c['target_only_cancelled_ratio'])} 在合并后抵消。以旧月到新月的实际目标为基准，{c['month_end_observations']} 个更新中 {c['month_ends_with_opposition']} 个存在方向抵消。顺序替换的逐项贡献可加总，独立替换因重归一和规则相互作用有残差。两者均属于会计诊断。
5. **实际执行。** 样本内 {f['total']} 次实际成交，月末 {f['month_end']}，DBC 月内 {f['intramonth_dbc']}，均在下一常规开盘，收盘同日目标已合并。两边口径且包含有费用的 BIL 资金变化，10bp 年化实际换手 {pct(f['gross_turnover_annual'])}，总费用 USD {f['cost']:,.2f}。理论权重抵消不能作为节费证据。
6. **证据边界。** 18 条先前证据中，季度和周度达到旧月末目标、阈值、成本区间、部分执行与净额归因已经覆盖。观察到的是日内输入变动与正式月末读取之间的差。未登记唯一可进入下一轮的机制。
"""
    md(out/'mechanism_evidence.md',summary)
    html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 全天候决策时间尺度 TIME-0</title><style>{CSS}</style>
<header><h1>全天候决策时间尺度诊断</h1><p>{VERSION} · ERC100-M4375@1.2.0 · 2008-06-02 至 2026-11-30</p>
<p>动量和 RV10 的月内变化经常在月末前失效。最持久的 DBC 保护已经每日检查。</p></header>
<main><nav><a href="#clock">决策时钟</a><a href="#state">信号持续性</a><a href="#execution">目标冲突与交易</a><a href="#decision">裁决</a></nav>
<section id="clock"><h2>从观察到成交</h2><div class="grid"><div class="metric"><strong>{s['baseline_daily']:,}</strong>基线交易日</div>
<div class="metric"><strong>{s['monthly_targets']}</strong>冻结月末目标</div>
<div class="metric"><strong>{s['pure_week_observations']}</strong>真实周末观察</div>
<div class="metric"><strong>{len(prior)}</strong>历史研究查重</div></div>
{matrix}
<p>基线在 5／10／20bp 与冻结净值复现一致。日和周快照保留原参数，但不产生新的可交易账户路径。</p></section>
<section id="state"><h2>月内变化有多少会延续</h2>{p}{e}
{signal_plot(s)}<p>信号“仍在”需区分连续保持和在终点回到同一状态。样本按状态段登记，不按每天视为独立事件。1 个百分点只用于展示。</p></section>
<section id="execution"><h2>冲突、净额与实际换手</h2>
<p>{c['non_month_end_dates']:,} 个非月末观察日，{c['dates_with_opposing_effects']:,} 日至少有一条资产腿存在方向冲突。顺序局部换权的绝对目标变化中 {pct(c['target_only_cancelled_ratio'])} 发生抵消，{c['month_end_observations']} 个旧月到新月目标中 {c['month_ends_with_opposition']} 个存在方向冲突。</p>
<p>实际有 {f['month_end']} 次月末成交和 {f['intramonth_dbc']} 次月内 DBC 成交。10bp 账本实际年化毛换手 {pct(f['gross_turnover_annual'])}，费用 USD {f['cost']:,.2f}。同日净目标和开盘的资金约束已经实施。理论抵消只解释目标量。</p>{conflict_plot(s,t)}</section>
<section id="decision"><h2>TIME-0 裁决</h2><p><strong>主候选为空，建议暂停 TIME-1。</strong> 基础动量与 RV10 有描述性等待，现有证据尚无法把提前交易的净增益与风险敞口或交易次数分开。T3 同日净额已覆盖。若重开，先提交一个模块的独立机制证据和同交易频率、换手及真实暴露的基准。</p>
<p><a href="evidence_index.md">固定证据索引</a> · <a href="mechanism_evidence.md">机制证据</a> · <a href="next_experiment_protocol.md">后续预注册草案</a></p></section>
</main></html>"""
    md(out/'index.html',html)
    paths={x.relative_to(ROOT).as_posix():sha(x) for x in sorted(out.rglob('*')) if x.is_file() and x.name!='manifest.sha256.json'}
    for code in ('all_weather_time0.py','all_weather_time0_report.py'):
        p0=ROOT/'tools/market'/code
        paths[p0.relative_to(ROOT).as_posix()]=sha(p0)
    js(out/'manifest.sha256.json',dict(research=VERSION,files=paths))


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--out',type=Path,default=OUT)
    build(p.parse_args().out)
