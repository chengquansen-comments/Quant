"""Render standalone reports and assemble an offline reproducibility bundle."""
from argparse import ArgumentParser
from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path
import json
import zipfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import BASELINE, DUR, MAC, PIN, REC, REPO, ROOT, STAGE, js, md, sha

SOURCE_NAMES = ('all_weather_stage1r','all_weather_stage1r_recovery','all_weather_stage1r_duration',
                'all_weather_stage1r_forward','all_weather_stage1r_report')
DIRECTORY = 'reports/research/all-weather-next-generation'
BASE_URL = 'https://github.com/chengquansen-comments/Quant'
COLORS = {'S0':'#183656','R2-SYNC':'#a43b28','S-CASH':'#666d76','R-RELEASE':'#087f68',
          'R-TREND':'#4a62ac','R-TIME':'#b47600'}
CSS = """
:root{color-scheme:light;--navy:#152c45;--blue:#285389;--green:#087f68;--line:#d8e2e9;--bg:#eef3f7}
*{box-sizing:border-box}body{margin:0;color:var(--navy);font:16px/1.65 'Segoe UI','Microsoft YaHei',sans-serif;background:var(--bg)}
header{background:#152c45;color:#fff;padding:3.2rem 6vw 2.7rem}
header p{max-width:62rem;margin:.6rem 0 0;color:#e1eaf3}main{max-width:1200px;margin:auto;padding:1.2rem 3vw 4rem}
h1{font-size:clamp(1.95rem,4vw,3.2rem);line-height:1.2;margin:0}h2{margin:0 0 .9rem;line-height:1.35}
nav{display:flex;gap:.5rem 1.4rem;flex-wrap:wrap;margin:1rem 0}a{color:var(--blue);text-underline-offset:.15em}
section{background:#fff;border:1px solid var(--line);border-radius:12px;padding:clamp(1rem,2.5vw,2rem);margin:1rem 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:1rem}
.metric{background:#f2f7fa;border-radius:8px;padding:1rem}.metric strong{display:block;font-size:1.5rem;line-height:1.32}
p{margin:.65rem 0}table{border-collapse:collapse;min-width:100%;text-align:right;font-variant-numeric:tabular-nums}
td,th{padding:.55rem .75rem;border-bottom:1px solid var(--line);white-space:nowrap}td:first-child,th:first-child{text-align:left}
thead th{background:#eef4fa}tbody tr:nth-child(2n){background:#fbfcfe}.table{overflow:auto;margin:.8rem 0}
figure{margin:1rem 0}figcaption{font-size:.85rem;color:#4e6173}img{width:100%;height:auto;display:block}
code{overflow-wrap:anywhere}small{color:#4e6173}summary{cursor:pointer;font-weight:600}
"""
LABELS = {
    'vol_not_restored':'Volatility ratio', 'weak_legs':'Weak legs',
    'continuous_confirmation':'Consecutive confirmation','staged_interval':'Tier spacing',
    'execution_delay':'Execution', 'retrigger':'Risk retrigger','risk_still_active':'Risk still active',
    'trend_wait':'Trend confirmation', 'unknown':'Unknown',
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def inc(x,d=3):
    return f'{100*x:+.{d}f}'


def pct(x,d=2):
    return f'{x:.{d}%}'


def table(columns, rows):
    def row(values, tag):
        return '<tr>'+''.join(f'<{tag}>{escape(str(v))}</{tag}>' for v in values)+'</tr>'
    return '<div class="table"><table><thead>'+row(columns,'th')+'</thead><tbody>'+''.join(row(v,'td') for v in rows)+'</tbody></table></div>'


def chart(fig, alt, caption):
    dest = BytesIO()
    fig.savefig(dest,format='png',dpi=135,bbox_inches='tight',facecolor='white')
    plt.close(fig)
    return (f'<figure><img alt="{escape(alt)}" src="data:image/png;base64,{b64encode(dest.getvalue()).decode()}">'
            f'<figcaption>{escape(caption)}</figcaption></figure>')


def net_chart(nav):
    fig, (ax, dd, risk) = plt.subplots(3,1,figsize=(11,8.3),sharex=True,
                                      gridspec_kw={'height_ratios':[2,1,1]},layout='constrained')
    for key,color in COLORS.items():
        z = nav[nav.case.eq(key)]
        if z.empty:
            continue
        t = pd.to_datetime(z.date)
        running = np.maximum.accumulate(np.maximum(z.nav,100000))
        ax.plot(t,z.nav/100000,label=key,color=color,lw=1.3)
        dd.plot(t,100*(z.nav/running-1),color=color,lw=1.)
        risk.plot(t,z.w_BIL.rolling(63,min_periods=15).mean()*100,label=key,color=color,lw=1.)
    ax.legend(ncols=3,frameon=False,loc='upper left')
    ax.set_ylabel('NAV / initial capital')
    dd.set_ylabel('Drawdown (%)')
    risk.set_ylabel('BIL weight (%)')
    for axis in (ax,dd,risk):
        axis.grid(alpha=.23)
        axis.spines[['top','right']].set_visible(False)
    return chart(fig,'基线、原保护与候选净值回撤及现金风险演化',
                 '原始仓位，10bp。BIL 曲线为实际 63 日平均现金权重。')


def other_charts(cycles,d,info):
    fig,(a,b,c)=plt.subplots(3,1,figsize=(11,10),layout='constrained')
    x = np.arange(len(cycles))
    a.bar(x-.21,100*cycles.to_trough_gain,.41,label='Entry to trough',color='#087f68')
    a.bar(x+.21,100*cycles.rebound_gain,.41,label='Trough to restoration',color='#a43b28')
    a.set_xticks(x,cycles.start,rotation=35,ha='right',fontsize=8)
    a.legend(loc='lower left',frameon=False)
    a.set_ylabel('Net return increment (pp)')
    kinds = sorted(LABELS,key=lambda k:d[k].sum())
    b.barh([LABELS[k] for k in kinds],[d[k].sum() for k in kinds],color='#285389')
    b.set_xlabel('Protected sessions from trough to full execution')
    d0 = info.query("horizon == 21 and info_delay == 0 and not omit_2022_training and window == '共同全窗' and model in ['P-NOM','P-REAL','P-BOTH']")
    ids = np.arange(len(d0))
    c.bar(ids-.21,d0.y1_mse_gain_vs_P*100,.41,color='#285389',label='Y1 MSE improvement')
    c.bar(ids+.21,d0.brier_gain_vs_P*100,.41,color='#b47600',label='Y3 Brier improvement')
    c.axhline(2.,color='#888',linestyle='--',label='2% primary threshold')
    c.set_xticks(ids,d0.model)
    c.set_ylabel('Gain vs P (%)')
    c.legend(frameon=False)
    for z in (a,b,c):
        z.grid(alpha=.22)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'保护事件增量、恢复延迟分解与利率预测相对纯价格表现',
                 '上图按原保护周期。中图为谷底后的交易日互斥归因。下图正值为改善，虚线为主模型预注册门槛。')


def package():
    original = STAGE/'reproduce-stage1.zip'
    receipt = read(REC/'frozen_input_receipt.json')
    new_dirs = (REC,DUR,MAC)
    # Carry exactly the original evidence bytes. The old portable archive is
    # transport only and is already pinned in GitHub, but needed by this receipt.
    with zipfile.ZipFile(original) as old, zipfile.ZipFile(REC/'reproduce-stage1r.zip','w',zipfile.ZIP_DEFLATED,compresslevel=5) as out:
        seen = set()
        for name in old.namelist():
            if name not in receipt['files'] and not name.endswith('/'):
                out.writestr(name,old.read(name))
                seen.add(name)
        sources = [REPO/'tools/market'/f'{name}.py' for name in SOURCE_NAMES]
        dirs = [f for p in new_dirs for f in p.iterdir()
                if f.is_file() and f.suffix in ('.json','.md') and f.name!='manifest.sha256.json']
        for f in [*(REPO/n for n in receipt['files']),*sources,*dirs]:
            rel = f.relative_to(REPO).as_posix()
            if rel not in seen:
                out.write(f,rel)
                seen.add(rel)
    with zipfile.ZipFile(REC/'reproduce-stage1r.zip') as z:
        assert z.testzip() is None


def render():
    a,r,d,f = [read(p) for p in (REC/'baseline_reproduction.json',REC/'recovery_summary.json',
                                  DUR/'duration_summary.json',MAC/'macro_forward_freeze_receipt.json')]
    cand = r['candidates']
    c = pd.read_csv(REC/'recovery_comparison.csv')
    qp = c.query("bps == 10 and window == '全期' and mode == 'regular' and risk_type == 'Raw' and reference == 'S0'").set_index('case')
    nav = pd.read_csv(REC/'recovery_daily_nav.csv.gz').query("bps == 10 and mode == 'regular'")
    event = pd.read_csv(REC/'recovery_complete_cycles.csv')
    event = event.query("case == 'R2-SYNC' and execution_mode == 'regular' and not right_censored")
    decomp = pd.read_csv(REC/'recovery_delay_decomposition.csv').query("case == 'R2-SYNC' and execution_mode == 'regular'")
    info = pd.read_csv(DUR/'duration_incremental_information.csv')
    dur = d['events']
    condition = pd.read_csv(DUR/'duration_conditional_returns.csv')
    ledger_table = table(['版本','CAGR','最大回撤','波动率','Sharpe','ES95','实际 BIL','年换手率','费用 USD'],
        [(key,pct(z.cagr),pct(z.max_drawdown),pct(z.volatility),f'{z.sharpe:.3f}',pct(z.daily_es95,3),
          pct(z.avg_BIL),pct(z.turnover),f'{z.cost:,.0f}') for key in COLORS if key in qp.index for z in [qp.loc[key]]])
    cand_table = table(['候选','原窗口平均改善 pp','恢复损失减少','正窗口比例','自身静态现金增量 10bp / 20bp pp',
        '较 S0 回撤降低 pp','较 S0 ES95 降低','留一最大事件后净增量 pp','裁决'],
        [(k,inc(x['mean_improvement']),pct(x['rebound_reduction'],1),pct(x['positive_anchor_share'],1),
          inc(x['vs_cash_equal10'])+' / '+inc(x['vs_cash_equal20']), inc(x['vs_base_dd']),pct(x['vs_base_es'],1),
          inc(x['without_largest_event_net']),x['verdict']) for k,x in cand.items()])
    uncertainty = table(['候选','冻结份额延迟 pp','重算份额延迟 pp','去 2022 周期 pp','重复减仓','五日后续净收益为负','静态现金残差 bp','等风险年化增量 95% 区间 pp'],
        [(k,*[inc(v) for v in x['delayed_gain'].values()],inc(x['without_2022_gain']),x['repeats'],x['early_negative_count'],
          f"{10000*x['static_bill_residual']:+.4f}",'; '.join(f"{it['reference']} [{inc(it['lo'])}, {inc(it['hi'])}]" for it in x['ci']))
         for k,x in cand.items()])
    cycles = table(['进入','谷底','首次恢复','完全恢复','进入至谷底 pp','谷底至恢复 pp','完整 pp','费用差 USD'],
        [(z.start,z.trough,z.first_recovery,z.complete,inc(z.to_trough_gain),inc(z.rebound_gain),
          inc(z.net_increment),f'{z.fee_delta:,.2f}') for z in event.itertuples()])
    cond = table(['21 日变化','状态','完整日期','同期 TLT','未来 TLT','未来 IEF','未来 BIL','未来 TLT − IEF',
                  '未来 TLT 最大回撤','未来 TLT 日 ES95'],
        [(z.factor,z.state,z.complete,pct(z.contemporaneous_tlt),pct(z.tlt),pct(z.ief),pct(z.bil),
          pct(z.tlt_ief),pct(z.tlt_drawdown),pct(z.tlt_es95)) for z in condition.itertuples()])
    dur_models = info.query("horizon == 21 and info_delay == 0 and not omit_2022_training and window == '共同全窗'")
    predictions = table(['模型','共同日期','Y1 MSE','方向正确率','Brier','Log Loss','Y1 MSE 改善 vs P',
                         'Y3 Brier 改善 vs P'],
          [(z.model,z.n,f'{z.mse_y1:.7f}',pct(z.direction_y1),f'{z.brier:.6f}',f'{z.logloss:.6f}',
            pct(z.y1_mse_gain_vs_P,3),pct(z.brier_gain_vs_P,3)) for z in dur_models.itertuples()])
    first = [k for k,v in cand.items() if v['verdict'] in ('RECOVERY-MECHANISM-SUPPORTED','PROVISIONAL','HISTORICALLY-SUPPORTED')]
    promote = [k for k,v in cand.items() if v['verdict'] in ('PROVISIONAL','HISTORICALLY-SUPPORTED')]
    if promote:
        rec_text = '恢复分支有历史候选达到工程筛选，等待 Planning 决定是否独立验证。'
    else:
        rec_text = '恢复分支完整策略未通过历史筛选，保留冻结基线。'
    status = [f'{k} {v["verdict"]}' for k,v in cand.items()]
    output = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 全天候 Stage 1R 研究</title><style>{CSS}</style>
<header><h1>全天候 Stage 1R 研究</h1><p>AW-NG-stage1R@1.0.0 · QuantSaaS Lab · 冻结环境 2008-06-02 至 2026-11-30</p>
<p>{escape(rec_text)} 利率分支裁决 {d['verdict']}，完整宏观继续冻结观察。</p></header>
<main><nav aria-label="目录"><a href="#audit">基线与口径</a><a href="#cycles">保护周期</a><a href="#protection">现金对照</a>
<a href="#duration">久期诊断</a><a href="#planning">裁决与复现</a></nav>
<section id="audit"><h2>冻结基线与审计</h2>
<div class="grid"><div class="metric"><strong>{pct(qp.loc['S0','cagr'])}</strong>基线复现 CAGR</div>
<div class="metric"><strong>{pct(qp.loc['S0','max_drawdown'])}</strong>基线最大回撤</div>
<div class="metric"><strong>{a['days']:,}</strong>交易日</div><div class="metric"><strong>{len(a['checked'])}</strong>成本回放</div></div>
<p>基线 {BASELINE}，初始 100,000 美元，BIL 计入实际收益。Stage 0 和 Stage 1 捕获率复核、执行延迟、费后损益和逐日守恒均见证据索引。全部历史为已见历史。</p>
{ledger_table}
{net_chart(nav)}</section>
<section id="cycles"><h2>原保护失败与恢复机会</h2>
<p>原 14 个保护周期中，减仓到影子谷底平均 {inc(r['old_pre'])} 个百分点，谷底到完全恢复 {inc(r['old_rebound'])} 个百分点，完整周期 {inc(r['old_net'])} 个百分点。事后谷底后首个开盘恢复的上界平均改善 {inc(r['oracle_improvement'])} 个百分点。</p>
{cycles}
{other_charts(event,decomp,info)}
</section>
<section id="protection"><h2>更快恢复与固定现金</h2>
{cand_table}{uncertainty}
<p>延迟栏按原周期、用相同延迟口径对原 R2 配对。费用与 BIL 匹配均在各成本与执行模式独立重放。最大回撤、ES95 和捕获率，原始及事前 8% 对照见比较表。统计区间使用主 63 日配对区块，逐年和逐事件剔除保留原交易路径。</p></section>
<section id="duration"><h2>利率对未来债券相对收益的增量</h2>
<p>在 {d['start']} 至 {d['end']} 的 {d['common_n']:,} 个共同滚动观察中，P-NOM 的未来 21 日 TLT − IEF MSE 相对纯价格模型改善 {pct(d['y1_vs_P'],3)}，相对无条件模型改善 {pct(d['y1_vs_N'],3)}。额外一日信息延迟为 {pct(d['delay_gain'],3)}，剔除 2022 年训练及相交标签后为 {pct(d['refit_without_2022_gain'],3)}。</p>
{predictions}
<p>主 63 日区块的平方误差差值区间 [{d['y1_ci']['lo']:+.8f}, {d['y1_ci']['hi']:+.8f}]，正值代表加入名义利率后误差下降。两侧保留非重叠完整支持事件，缩短 {dur['shorten']} 组、覆盖 {dur['shorten_years']} 年，恢复 {dur['restore']} 组、覆盖 {dur['restore_years']} 年。</p>
<details><summary>按利率方向核验同期、未来收益与尾部风险</summary>{cond}</details>
</section>
<section id="planning"><h2>研究裁决与下一阶段</h2>
<p>{escape('。'.join(status))}。{escape(rec_text)} R1-GOLD63 与 R2-SYNC 保留 REJECTED，R1-HEDGE63 保留 DIAGNOSTIC ONLY。</p>
<p>名义利率未超过纯债券价格强基准。后续配置只保留预登记。完整宏观冻结回执时间为 {escape(f['frozen_at_utc'])}。前瞻账本在冻结时共 {f['forward_recorded_forecasts']} 条，24 个月及双向事件门槛由后续真实记录验证。</p>
<p>各独立分支的证据索引随本报告发布。源码和原始账本可离线复现。等待 Planning 正式评审。</p>
<p><a href="stage1r_index.md">完整证据索引</a> · <a href="reproduce-stage1r.zip">离线复现包</a> · <a href="recovery_comparison.csv">恢复三成本与延迟</a> · <a href="../duration-diagnostic/duration_incremental_information.csv">利率强基准比较</a></p></section></main>
</html>"""
    md(REC/'index.html',output)
    md(REC/'report.md',f"""
# QuantSaaS 全天候 Stage 1R 研究

**AW-NG-stage1R@1.0.0 · 冻结基线 {BASELINE}**

1. 原 R2 的周期损失集中在恢复。14 组里 {r['old_positive']} 组完整周期为正，减仓至谷底平均 {inc(r['old_pre'])} 个百分点，谷底至恢复 {inc(r['old_rebound'])} 个百分点，完整周期 {inc(r['old_net'])} 个百分点。事后上界改善 {inc(r['oracle_improvement'])} 个百分点。
2. 更快恢复是否胜过相同实际 BIL 的静态对照，见各候选的费后等波动结果。{'；'.join(k+' 10bp '+inc(x['vs_cash_equal10'])+' pp，20bp '+inc(x['vs_cash_equal20'])+' pp' for k,x in cand.items()) or '上界不足，停止候选实验'}。
3. {rec_text} 第一层恢复机制通过者为 {'、'.join(first) if first else '无'}。重复减仓、二次下跌、极端风险及样本集中分别记录。
4. 名义利率对未来 TLT − IEF 的主增量未达到门槛。21 日 Y1 MSE 相对 P 为 {pct(d['y1_vs_P'],3)}，相对 N 为 {pct(d['y1_vs_N'],3)}。同期负相关不能解释为可用增量。
5. 纯价格更强。Brier 改善 {pct(d['brier_vs_P'],3)}，Log Loss 差 {d['logloss_delta']:+.6f}。额外信息延迟、移除 2022 年训练和最大贡献事件均见完整证据。
6. 久期配置启动门槛未满足。缩短侧与恢复侧去掉 21 日随访重叠后，分别有 {dur['shorten']} 和 {dur['restore']} 个完整可比较事件。
7. R1-HEDGE63 保留诊断，R8-MACRO-RISK 保留 INSUFFICIENT。按冻结回执登记新增真实数据。当前观察量为零。
8. 结束本轮组合保护与宏观久期优化，保留基线，提交 Planning 评审。新研究由独立协议授权。

[全部证据](stage1r_index.md) · [独立 HTML](index.html)
""")
    md(REC/'stage1r_index.md',f"""
# 全天候增强 Stage 1R 证据索引

**AW-NG-stage1R@1.0.0 · QuantSaaS Lab**

[综合研究 HTML](index.html) · [Markdown 裁决](report.md) · [可复现包](reproduce-stage1r.zip) · [SHA256](manifest.sha256.json)

## Stage 1R-A 前置复核

[Stage 1 固定证据索引]({BASE_URL}/blob/{PIN}/{DIRECTORY}/stage1/stage1_index.md) · [基线复现](baseline_reproduction.json) · [固定输入哈希](frozen_input_receipt.json) · [捕获率](capture_definition_audit.md) · [延迟成交及风险配平](execution_delay_audit.md)

## R2-RECOVERY@1.0.0

[预注册参数](recovery_protocol.json) · [保留裁决](recovery_candidate_verdicts.md) · [失败机制](recovery_rejected_hypotheses.md) · [逐层判定](recovery_summary.json)

[现金匹配](recovery_cash_matching.csv) · [原始与事前等险比较](recovery_comparison.csv) · [统一事后波动](recovery_common_volatility.csv) · [区块区间](recovery_bootstrap.csv) · [留一贡献](recovery_period_influence.csv)

[理想恢复机会](recovery_counterfactual_upper_bound.csv) · [执行阶段](recovery_state_transitions.csv) · [完整及截断周期](recovery_complete_cycles.csv) · [固定历史窗口](recovery_anchored_cycles.csv) · [分段收益](recovery_event_attribution.csv) · [延迟分解与二次下跌](recovery_delay_decomposition.csv) · [资格观察及归并](recovery_event_qualification.csv)

[逐日持仓与损益](recovery_daily_ledger.csv.gz) · [三成本净值](recovery_daily_nav.csv.gz) · [逐笔交易](recovery_orders.csv.gz) · [逐日三态](recovery_daily_states.csv.gz)

## R8-DURATION-DIAG@1.0.0

[预测协议](../duration-diagnostic/duration_prediction_protocol.json) · [裁决](../duration-diagnostic/duration_candidate_verdicts.md) · [结构化结果](../duration-diagnostic/duration_summary.json) · [下一步配置预登记](../duration-diagnostic/duration_next_experiment_protocol.md)

[首发时间审计](../duration-diagnostic/duration_data_visibility.csv) · [条件收益](../duration-diagnostic/duration_conditional_returns.csv) · [股债双跌及对冲](../duration-diagnostic/duration_hedge_performance.csv) · [逐日预测](../duration-diagnostic/duration_walkforward_predictions.csv) · [训练及标签成熟](../duration-diagnostic/duration_training_coverage.csv) · [模型对照](../duration-diagnostic/duration_incremental_information.csv) · [预测分组与尾部风险](../duration-diagnostic/duration_prediction_groups.csv)

[恢复事件](../duration-diagnostic/duration_recovery_support.csv) · [事件覆盖](../duration-diagnostic/duration_event_support.csv) · [事件召回](../duration-diagnostic/duration_event_scores.csv) · [信息延迟](../duration-diagnostic/duration_delay_sensitivity.csv) · [区块置信区间](../duration-diagnostic/duration_bootstrap.csv) · [逐年逐事件留一](../duration-diagnostic/duration_period_influence.csv)

## 历史诊断与前瞻

[H1–H4 核对](hedge_diagnostic_status.md) · [H3 未来标签配对](hedge_future_label_audit.csv) · [宏观冻结回执](../macro-forward/macro_forward_freeze_receipt.json) · [冻结预警](../macro-forward/macro_forward_alert_protocol.json) · [训练阈值](../macro-forward/macro_forward_frozen_thresholds.csv) · [可追加前瞻账本](../macro-forward/macro_forward_prediction_ledger.csv) · [重启门槛](../macro-forward/macro_reopen_gate.md)

## 复现

解压复现包后，在根目录执行下列命令。Python 3.11 可复现。回执时间使用原冻结 JSON 中的 UTC 值。ZIP 包含冻结输入、源码、协议和回执，可以重算新工件。大型逐日账本、逐笔成交及预测明细由本索引单独提供固定提交入口。

    python -m pip install -r requirements-stage0.txt
    python -m tools.market.all_weather_stage1r --bundle
    python -m tools.market.all_weather_stage1r_recovery
    python -m tools.market.all_weather_stage1r_duration
    python -m tools.market.all_weather_stage1r_forward --at {f['frozen_at_utc']}
    python -m tools.market.all_weather_stage1r_report

[基线审计](../../../../tools/market/all_weather_stage1r.py) · [恢复源码](../../../../tools/market/all_weather_stage1r_recovery.py) · [久期诊断源码](../../../../tools/market/all_weather_stage1r_duration.py) · [前瞻冻结源码](../../../../tools/market/all_weather_stage1r_forward.py) · [报告生成源码](../../../../tools/market/all_weather_stage1r_report.py)

报告区间全部属于历史复验。研究与生产策略隔离。GitHub 固定提交为正式证据入口。
""")
    source = [REPO/'tools/market'/f'{name}.py' for name in SOURCE_NAMES]
    evidence = [f for p in (REC,DUR,MAC) for f in p.iterdir()
                if f.is_file() and f.name not in ('manifest.sha256.json','reproduce-stage1r.zip')]
    js(REC/'manifest.sha256.json',dict(pinned_input=PIN,
       files={f.relative_to(REPO).as_posix():sha(f) for f in sorted(evidence+source)}))


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('--package',action='store_true')
    render()
    if parser.parse_args().package:
        package()
        path = REC/'manifest.sha256.json'
        manifest = read(path)
        z = REC/'reproduce-stage1r.zip'
        manifest['files'][z.relative_to(REPO).as_posix()] = sha(z)
        js(path,manifest)
