"""Render the Stage 0 evidence into the Markdown and standalone report."""

from pathlib import Path
import base64
import html
import io
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
E=HERE/'stage0'
BASE='ERC100-M4375'
ASSETS=['SPY','TLT','IEF','GLD','DBC','BIL','费用']
COLORS=['#2c774f','#777591','#b0764a','#284f74','#869264','#44979a','#9b615d']
LABELS={'NO-ERC':'经典资本底仓','NO-MOM':'关闭基础动量','NO-RV10':'关闭 RV10','NO-GOLD':'关闭长债转黄金',
        'NO-DBC-SIZING':'关闭 DBC 减仓','NO-DBC':'关减仓及准入限制','NO-MOM-RV10':'关闭两层动量',
        'DELAY1':'推迟一开盘','SPY10':'叠加 10% SPY'}


def read(name):
    return pd.read_csv(E/f'{name}.csv')


def pp(v):
    return f'{100*v:+.2f}'


def pct(v):
    return f'{v:.2%}'


def tbl(header,rows):
    return '<table><thead><tr>'+''.join(f'<th>{html.escape(str(v))}</th>' for v in header)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join(f'<td>{html.escape(str(v))}</td>' for v in r)+'</tr>' for r in rows)+'</tbody></table>'


def embed(figure,caption):
    buf=io.BytesIO()
    figure.savefig(buf,format='png',dpi=145,bbox_inches='tight',facecolor='white')
    plt.close(figure)
    image=base64.b64encode(buf.getvalue()).decode()
    return f'<figure><img src="data:image/png;base64,{image}" alt="{caption}"><figcaption>{caption}</figcaption></figure>'


def charts(paths,dd,opp):
    available={f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams.update({'font.family':next((f for f in ['Microsoft YaHei','Noto Sans CJK SC','SimHei'] if f in available),'DejaVu Sans'),
                         'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False})
    dates=pd.to_datetime(paths.date)
    fig,axes=plt.subplots(2,1,figsize=(10.8,5.4),sharex=True,layout='constrained')
    for k,col in zip((BASE,'SPY','60/40','SPY10'),(COLORS[0],COLORS[2],COLORS[1],COLORS[3]),strict=True):
        n=paths[f'{k}_10bp'].to_numpy()
        axes[0].plot(dates,n/100000*100,label=k,color=col,lw=2 if k==BASE else 1.25)
        axes[1].plot(dates,100*(n/np.maximum.accumulate(np.r_[100000,n])[1:]-1.),color=col,lw=1.1)
    axes[0].set_ylabel('净值指数')
    axes[1].set_ylabel('回撤（%）')
    axes[0].legend(loc='upper left',ncol=4,frameon=False)
    for a in axes:a.grid(axis='y',alpha=.23)
    left=embed(fig,'2008-06-02 至 2026-11-30，单边 10 bp，净值期初 100')
    fig,axes=plt.subplots(1,2,figsize=(10.8,3.3),layout='constrained')
    for ax,v,title in zip(axes,[dd.iloc[0],opp.iloc[0]],['最深回撤期贡献','最大股票机会成本窗口'],strict=True):
        vals=[100*float(v[s]) for s in ASSETS]
        ax.barh(ASSETS[::-1],vals[::-1],color=COLORS[::-1])
        ax.axvline(0,color='#79887f',lw=.8)
        ax.set_title(title)
        ax.set_xlabel('相对期初权益，百分点')
        ax.grid(axis='x',alpha=.20)
    return left,embed(fig,'左图为资产对组合的贡献，右图为资产对落后 SPY 的贡献')


def main():
    cmp=read('comparison')
    paths=pd.read_csv(E/'all_variants_daily_nav.csv.gz')
    dd=read('drawdown_attribution')
    opp=read('opportunity')
    regime=read('regime_protection')
    conf=read('bootstrap')
    orders=read('orders_fills')
    guards=read('guard_episodes')
    triggers=read('trigger_panel')
    interaction=read('momentum_rv_interaction')
    support=read('signal_support')
    frontier=read('strategy_frontier')
    full=cmp.query("bps==10 and window=='全期'").set_index('case')
    b=full.loc[BASE]
    risk=full.loc['SPY10']
    gold=full.loc['NO-GOLD']
    flags=triggers.loc[triggers.qualify_rv]
    overlap=float(flags.trend.gt(0).mean())
    guards_on=guards.loc[guards.state.eq('保护')]
    guards_off=guards.loc[guards.state.ne('保护')]
    cost_flip=orders.loc[orders.event.eq('DBC状态翻转'),'fee_total'].sum()
    rint=252*interaction.interaction.mean()
    bad_years=[]
    yr=paths.date.str[:4]
    lv=lambda k:np.diff(np.log(np.r_[100000.,paths[f'{k}_10bp']]))
    for k in LABELS:
        delta=lv(BASE)-lv(k)
        by=pd.Series(delta).groupby(yr).sum()
        first=by.idxmax()
        other=delta[yr.ne(first)]
        bad_years.append(dict(case=k,best_year_for_baseline=first,best_contribution_log_pp=100*by.max(),
                          annualized_log_advantage_excluding_best=252*other.mean()))
    influence=pd.DataFrame(bad_years)
    influence.to_csv(E/'period_influence.csv',index=False,encoding='utf-8-sig')
    protocol=json.loads((E/'protocol.json').read_bytes())
    pd.DataFrame([dict(case=k,version=v,history='2008-06-02 至 2026-11-30',costs='5/10/20 bp',
                      intervention=protocol['ablation'].get(k,'冻结对照'),status='已复现或已完成对照')
                  for k,v in protocol['ids'].items()]).to_csv(HERE/'experiment_registry.csv',index=False,encoding='utf-8-sig')
    md=f"""# Stage 0 冻结基线复现与诊断

`{BASE}@1.2.0` 在 2008-06-02 至 2026-11-30 共 4,654 个交易日。10 bp 年化 **{pct(b.cagr)}**，最大回撤 **{pct(b.max_drawdown)}**，年波动 {pct(b.volatility)}，Sharpe {b.sharpe:.3f}，Calmar {b.calmar:.3f}，累计 {pct(b.return_total)}。上行捕获 {pct(b.up_capture)}，下行捕获 {pct(b.down_capture)}。2022 全年 {pct(cmp.query("case==@BASE and window=='2022股债双跌' and bps==10").iloc[0].return_total)}。三个成本档共十五项历史归档指标、223 个月末目标逐项通过。冻结版本的描述和重放实现一致。43.75% 是已见样本邻域决定。

版本边界。设计文档中另有采用 50/50 权重锚的正式登记模板 `P0-RV10@1.0.0`。本项目按任务指定的全动态版本 `ERC100-M4375@1.2.0` 做独立研究回放。

## 冻结机制

```mermaid
flowchart LR
    A[六 ETF 可见总回报] --> B[210 日协方差与 25% 对角收缩]
    B --> C[全动态风险预算 25 15 10 25 25]
    C --> D[210 至 21 日方向 ±43.75%]
    D --> E[TLT 转 GLD 最多 5 点]
    E --> F[RV10 相对 BIL 126 日与波动 63 日双前二]
    F --> G[DBC SMA20 与 SMA120 保护目标减半]
    G --> H[月末或 DBC 状态变更收盘生成目标]
    H --> I[下一常规开盘先卖后买]
    I --> J[每日权益 持仓 成本与归因]
```

两次资本限仓为股票 50%、国债合计 65%、黄金与商品各 30%。DBC 被保护时移出额外增配资格。月中只响应 DBC 状态变化；BIL 代理储备总回报。另测在信号目标后推迟一开盘，使用后移时点前收盘重算份额，此为操作敏感性。

## 结构性诊断

- **最深及持续最长的回撤。** 峰值 {dd.iloc[0].peak}，谷底 {dd.iloc[0].trough}，恢复 {dd.iloc[0].recovered}，回撤 {pct(dd.iloc[0].depth)}。峰值至回到原高点 {int(dd.iloc[0].underwater_sessions)} 个交易日（含恢复日跨度）。黄金贡献 {pp(dd.iloc[0].GLD)} 点，TLT {pp(dd.iloc[0].TLT)} 点，DBC {pp(dd.iloc[0].DBC)} 点，五条风险腿全部为负。当年全年和峰谷窗口是两种归因口径。
- **最大股票机会成本。** {opp.iloc[0].start} 至 {opp.iloc[0].end}，在 SPY 至少涨 10% 的 126 日窗口内按收益差选取并排除重叠，SPY {pct(opp.iloc[0].spy)}，组合 {pct(opp.iloc[0].candidate)}，平均股票占比 {pct(opp.iloc[0].average_stock)}。落后 {pp(opp.iloc[0].gap)} 点，其中股票袖套贡献差 {pp(opp.iloc[0].SPY)} 点。组合中的非股票收益抵消一部分差距。
- **强基准。** 每月叠加 10% SPY 的简单对照年化 {pct(risk.cagr)}，上行捕获 {pct(risk.up_capture)}，下行捕获 {pct(risk.down_capture)}。等波动点估计相对冻结版 {pp(risk.equal_risk_delta_cagr)} 点。股票增强候选须解释相同股票暴露和风险下的增量。现有各消融对照也没有同时达到 9% 年化和 15% 回撤目标。
- **固定金债移仓。** 去掉固定移仓的年化 {pct(gold.cagr)}，回撤 {pct(gold.max_drawdown)}，等波动点估计 {pp(gold.equal_risk_delta_cagr)} 点。2022 年的全年表现方向不利，跨环境效果存在变化。
- **两层动量。** {flags.date.nunique()} 个信号月出现额外增配资格，合格资产月 {len(flags)} 个，其中 {pct(overlap)} 也有正基础动量。两路分别移除和同时移除的四组交互，用未等波动日收益差中的交互项算出年化算术 {pp(rint)} 点。它反映实际关联和路径效应，资产过滤的独立增益待 Stage 2 匹配敞口。
- **执行与保护。** 主成本归档成交目标 {len(orders)} 条，DBC 翻转产生 {len(orders[orders.event.eq('DBC状态翻转')])} 条，相关模拟费用 {cost_flip:,.2f} 美元。保护段 {len(guards_on)}，解除或正常段 {len(guards_off)}。账本按股数、储备与费用合计。逐段增益是相对于取消减仓但保留 RV10 排序限制的对照，保护和恢复分别登记。
- **贡献集中度。** 保护段中 {int(guards_on.increment.gt(0.).sum())}/{len(guards_on)} 段相对不减仓对照取得净正增量，最好 {pp(guards_on.increment.max())} 点，最弱 {pp(guards_on.increment.min())} 点。用日对数差移除最大贡献年后，DBC 减仓的年化收益增量点估计为 {pp(influence.set_index('case').loc['NO-DBC-SIZING','annualized_log_advantage_excluding_best'])} 点。该诊断保留原成交路径，重新聚合余下日期，因此需结合回撤改善一起判断。

成交股数基于总回报价格计价单位。归一化复算的股数单位随基期换算，等波动是 BIL 余量化的事后统计比较，各序列只缩到较低波动，融资为零。风险贡献根据当时可见的 210 日六资产样本协方差和实际持仓，按 Euler 方法拆分，允许为负。各成本及窗口的 [证据索引](README.md) 可追溯。
"""
    versions=['','## 策略与对照登记','','| 策略 | 版本 | 单独调整 |','|---|---|---|']
    for k,v in protocol['ids'].items():
        versions.append(f'| {k} | {v} | {protocol["ablation"].get(k,LABELS.get(k,"冻结或预先指定的强对照"))} |')
    md+='\n'.join(versions)+'\n'
    (HERE/'baseline.md').write_text(md,encoding='utf-8')
    paths_view,attr_view=charts(paths,dd,opp)
    score_tables=[]
    for bp in (5,10,20):
        selected=cmp.query("bps==@bp and window=='全期'")
        rows=[[it.case,pct(it.cagr),pct(it.max_drawdown),pct(it.volatility),f'{it.sharpe:.3f}',
               pct(it.daily_es95),pct(it.up_capture),pct(it.down_capture),pp(it.equal_risk_delta_cagr)]
              for it in selected.itertuples()]
        score_tables.append(f'<div id="cost-{bp}" class="cost" {"hidden" if bp!=10 else ""}>'+tbl(
            ['策略','年化','最大回撤','年波动','Sharpe','日 ES95','上涨捕获','下跌捕获','等波动差 点'],rows)+'</div>')
    regime_matrix=regime.pivot(index='state',columns='asset',values='stock_down_avg')
    state_rows=[[k,*[f'{10000*r[s]:+.1f}' for s in ASSETS[:-1]],int(regime[regime.state.eq(k)].stock_down_days.iloc[0]),
                 int(regime[regime.state.eq(k)].independent_runs.iloc[0])] for k,r in regime_matrix.iterrows()]
    tick=cmp.query("bps==10").set_index(['window','case'])
    fixed=['金融危机','2013利率冲击','商品弱势','2018调整','疫情急跌','疫情反弹','2022股债双跌','近期股票强势']
    fixed_rows=[[name,tick.loc[name,BASE].start,tick.loc[name,BASE].end,
                 pct(tick.loc[name,BASE].return_total),pct(tick.loc[name,'SPY'].return_total),
                 pct(tick.loc[name,'60/40'].return_total)] for name in fixed]
    body=f"""
<header><p class="eyebrow">QUANTSAAS · 全天候下一代研究 · Stage 0</p><h1>冻结基线复现与结构性诊断</h1>
<p>2008-06-02 至 2026-11-30 · 4,654 个交易日 · ERC100-M4375@1.2.0</p>
<div class="key"><div><b>{pct(b.cagr)}</b> 年化收益</div><div><b>{pct(b.max_drawdown)}</b> 最大回撤</div><div><b>{pct(b.up_capture)}</b> 股票上行捕获</div></div></header>
<main>
<section><h2>同一连续账本上的收益和回撤</h2>{paths_view}
<p>三档成本的十五项参考指标和 223 次月末目标与冻结归档一致。简单叠加 10% SPY 的历史上行捕获为 {pct(risk.up_capture)}，下行捕获增加到 {pct(risk.down_capture)}。</p></section>
<section><h2>最深回撤与股票机会成本</h2>{attr_view}
<p>{dd.iloc[0].peak} 至 {dd.iloc[0].trough} 是基线最深回撤，黄金拖累 {abs(dd.iloc[0].GLD*100):.2f} 个百分点。最大 126 日股票机会成本窗口为 {opp.iloc[0].start} 至 {opp.iloc[0].end}，平均股票权重 {pct(opp.iloc[0].average_stock)}。</p>
{tbl(['高点','谷底','恢复','回撤','水下跨度','SPY','TLT','IEF','GLD','DBC','BIL'],[
 [u.peak,u.trough,u.recovered if pd.notna(u.recovered) else '样本内未恢复',pct(u.depth),u.underwater_sessions,*[pp(getattr(u,s)) for s in ASSETS[:-1]]] for u in dd.itertuples()])}
<p class="caption">资产贡献为相对窗口初始权益的百分点。费用单列于 CSV。水下跨度含恢复日。逐窗口数据见 <a href="stage0/drawdown_attribution.csv">回撤归因</a> 与 <a href="stage0/opportunity.csv">股票机会成本</a>。</p></section>
<section><h2>风险状态改变资产保护作用</h2>{tbl(['滞后 63 日状态',*ASSETS[:-1],'当日股跌样本','连续状态片段'],state_rows)}
<p class="caption">表内单位为基点。用截至上一交易日的 SPY 与 TLT/IEF 60/40 债券代理的 63 日方向分类，再观察当日 SPY 下跌时各腿均值。连续片段是样本覆盖量，不代表统计独立。</p></section>
<section><h2>固定市场压力窗口对照</h2>{tbl(['窗口','起始','结束','基线净收益','SPY 净收益','60/40 净收益'],fixed_rows)}
<p class="caption">单边成本 10 bp。累计净收益使用连续账户在区间内的实际路径。主要历史压力在比较表中同时列出最大回撤、波动及 ES95。</p></section>
<section><h2>原模块独立消融</h2>
<label for="fee">单边交易成本</label> <select id="fee"><option>5</option><option selected>10</option><option>20</option></select> bp
{''.join(score_tables)}
<p>{flags.date.nunique()} 个月存在 RV10 资格，{pct(overlap)} 的 RV10 合格资产月已有同向基础动量。各消融和强对照的历史 63 日区块等波动差区间均跨零。</p>
<p class="caption">对照编号的释义、互动归因和假设见 <a href="baseline.md">冻结基线报告</a>。控制中保持不超过 100% 总资本，不用借款。</p></section>
<section><h2>机制与研究顺序</h2>
<div class="flow"><span>总回报</span><span>210 日全动态 ERC</span><span>43.75% 趋势方向</span><span>长债转黄金</span><span>RV10＋DBC 保护</span><span>下一常规开盘</span></div>
<p>第一轮候选包括金债相对强弱、条件对冲和组合保护恢复。后续再检验股票参与、两层动量、动态预算与执行频率。</p>
{tbl(['状态','观察次数','连续资格片段','按十日合并','覆盖年份'],support.loc[support.side.eq('条件成立'),['signal','observations','events','gap10_groups','years']].to_numpy().tolist())}
<p class="caption">门槛两侧的覆盖见 <a href="stage0/signal_support.csv">资格统计</a>。正式实验、分档、反证与前瞻门槛见 <a href="next_experiment_protocol.md">Stage 1 协议</a>。</p></section>
<section><h2>证据与复现</h2><p><a href="README.md">证据索引</a> · <a href="baseline.md">精确复现报告</a> · <a href="research_history.md">历史实验清单</a> · <a href="research_plan.md">七条研究路线</a> · <a href="stage0/strategy_frontier.csv">实际收益风险前沿</a></p>
<p>样本内长期目标用于界定可实现的前沿。各阶段均为已见历史，新增数据进入单独的前瞻验证。</p></section></main>"""
    css=":root{--g:#143d34;--mut:#435c52;--bg:#f5f7f2}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#1b322c;font:16px/1.62 'Microsoft YaHei',system-ui,sans-serif}header{background:var(--g);color:#f5f5ec;padding:34px max(5vw,16px)}h1{margin:.1em 0;font-size:clamp(28px,5vw,52px)}.eyebrow{font-size:12px;letter-spacing:.12em}.key{display:flex;flex-wrap:wrap;gap:22px;margin-top:15px}.key b{font-size:26px;color:#edc58c}main{width:min(1120px,93vw);margin:25px auto}section{margin:0 0 27px;padding:clamp(14px,2.8vw,29px);background:white;border-radius:6px}h2{margin:0 0 12px;font-size:25px}p{max-width:920px}table{width:100%;border-collapse:collapse;font-size:13px;margin:10px 0}th,td{padding:7px 8px;border-bottom:1px solid #dce5db;text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}thead{background:#e9f0e7}.wrap{overflow:auto}figure{margin:12px 0}img{max-width:100%;height:auto}.caption,figcaption{color:var(--mut);font-size:13px}a{color:#146249;text-underline-offset:3px}.flow{display:flex;flex-wrap:wrap;gap:7px}.flow span{background:#eaf1e8;padding:4px 9px}select{font:inherit} [hidden]{display:none!important}"
    body=body.replace('<table>','<div class="wrap"><table>').replace('</table>','</table></div>')
    script="<script>document.querySelector('#fee').addEventListener('change',e=>{for(const node of document.querySelectorAll('.cost'))node.hidden=node.id!=='cost-'+e.target.value;});</script>"
    (HERE/'index.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>全天候 Stage 0 结构诊断</title><style>'+css+'</style><body>'+body+script+'</body></html>',encoding='utf-8')


if __name__=='__main__':
    main()
