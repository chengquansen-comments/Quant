"""Render the fixed-route comparison without creating any candidate ledger."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_dest0 import OUT,ROOT,VERSION
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

NAMES={'D0':'D0 不转移','D1':'D1 原节点转黄金','ARCH-FIX-IEF5':'旧对照 · 原黄金＋额外 IEF',
       'ARCH-FIX-BIL5':'旧对照 · 全风险腿转 BIL','ARCH-S-CASH':'旧对照 · 固定现金匹配','ARCH-S-CASH-WF':'旧对照 · 逐年现金匹配'}
COLORS={'D0':'#285389','D1':'#087f68','ARCH-FIX-IEF5':'#a55732','ARCH-FIX-BIL5':'#797990'}


def pct(v):
    return f'{100*v:.2f}%'


def pp(v,n=2):
    return f'{v*100:+.{n}f}'


def primary_plot(a,p):
    fig,(t,d)=plt.subplots(2,1,figsize=(10.8,6.8),layout='constrained')
    fields=[('D1','same_node_actual_TLT_to_GLD','TLT to GLD at original node','#087f68'),
            ('ARCH-FIX-IEF5','extra_TLT_to_IEF_after_RV10','Extra TLT to IEF after RV10','#a55732')]
    for k,f,label,col in fields:
        z=a[a.route.eq(k)&a.asset.eq('TLT')]
        t.plot(pd.to_datetime(z.decision_date),100*z[f],label=label,color=col,lw=1.45)
    t.set_ylabel('Actual node amount (pp)')
    t.axhline(5,color='#9aa9b5',linestyle='--',lw=.9)
    t.set_ylim(-.3,5.65)
    t.legend(frameon=False,loc='lower right')
    for k,col in COLORS.items():
        z=p[p.route.eq(k)]
        pk=np.maximum.accumulate(np.r_[100000.,z.nav.to_numpy()])[1:]
        dr=100.*(z.nav.to_numpy()/pk-1.)
        label={'D0':'D0 no transfer','D1':'D1 GLD','ARCH-FIX-IEF5':'Archive: GLD + additional IEF','ARCH-FIX-BIL5':'Archive: proportional cash'}[k]
        d.plot(pd.to_datetime(z.date),dr,label=label,color=col,lw=1.05,ls='-' if k in ('D0','D1') else '--')
    d.set_ylabel('Existing path drawdown (%)')
    d.legend(frameon=False,ncols=2,loc='lower left',fontsize=8)
    for z in (t,d):
        z.grid(axis='y',alpha=.22)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'原节点实际剂量、旧额外 IEF 剂量与已存档路径回撤',
                 '上图两条线在不同配置节点，不能当同剂量对照。下图虚线为旧背景路径，均为原存档重放。')


def exposure_plot(r):
    fig,(a,b)=plt.subplots(2,1,figsize=(10.8,6),layout='constrained')
    labels=['TLT','IEF','GLD','BIL']
    rows=['D0','D1','ARCH-FIX-IEF5','ARCH-FIX-BIL5']
    keys=[(a,'avg_funding','Actual capital weight (%)'),(b,'avg_daily_variance_contribution','Mean Euler variance share (%)')]
    for ax,c,title in keys:
        x=np.arange(len(labels))
        for i,k in enumerate(rows):
            v=r[r.route.eq(k)].set_index('asset')
            ax.bar(x+(i-1.5)*.17,v.loc[labels,c].to_numpy()*100.,.17,label=k,color=COLORS[k])
        ax.set_xticks(x,labels)
        ax.set_ylabel(title)
        ax.grid(axis='y',alpha=.22)
        ax.spines[['top','right']].set_visible(False)
    a.legend(frameon=False,ncols=4,loc='upper left')
    return chart(fig,'实际资金权重与基于历史已见协方差的 Euler 风险贡献',
                 '仅对实际存档持仓计算。风险份额与资本份额分开，久期量级由原 v3 固定系数代理。')


def build(out):
    s=json.loads((out/'diagnostic_summary.json').read_text('utf8'))
    b=json.loads((out/'baseline_reproduction.json').read_text('utf8'))
    d=lambda n:pd.read_csv(out/n)
    c=d('existing_return_risk_comparison.csv')
    h=c.query("bps == 10 and window == '全期'")
    fills=d('transfer_path_audit.csv')
    exposure=d('actual_exposure_comparison.csv').query("bps == 10 and window == '全期'")
    paths=d('existing_daily_paths_10bp.csv.gz')
    notes=s['comparator_results_10bp']
    u=s['D1_minus_D0_components']
    w=d('regime_attribution.csv')
    sp=['金融危机','2013利率冲击','商品弱势','2018调整','疫情急跌','疫情反弹','2022股债双跌','近期股票强势','早段','中段','后段']
    stresses=[]
    for name in sp:
        p=w.query("window == @name and bps == 10").set_index('route')
        stresses.append((name,pct(p.loc['D0','return_total']),pct(p.loc['D1','return_total']),
                         pp(p.loc['D1','return_total']-p.loc['D0','return_total']),
                         pct(p.loc['ARCH-FIX-IEF5','return_total']),pct(p.loc['ARCH-FIX-BIL5','return_total'])))
    artifacts=table(['存档路径','CAGR','年化波动','最大回撤','日 ES95','Sharpe','Calmar','上涨捕获','下跌捕获','年换手','总费用美元'],
        [(NAMES[z.route],pct(z.cagr),pct(z.volatility),pct(z.max_drawdown),pct(z.daily_es95),
          f'{z.sharpe:.3f}',f'{z.calmar:.3f}',pct(z.up_capture),pct(z.down_capture),
          pct(z.average_turnover_annual),f'{z.cost_usd:,.0f}') for z in h.itertuples()])
    goal=table(['组别','原节点、实际剂量及结果','DEST-0可比性'],[
        ('D0','重放 NO-GOLD，逐日吻合 G0；同原节点零转移','已复现，合格无转移对照'),
        ('D1',f"同节点 TLT 转 GLD，实际月均 {pp(s['actual_original_dose_mean'])[1:]}pp",'已复现，锚定共同剂量'),
        ('D2','固定原节点 TLT 转 IEF，未见该路径','未运行；旧 FIX-IEF5 列为背景'),
        ('D3','固定原节点只从 TLT 转 BIL，未见该路径','未运行；比例减风险现金对照列为背景')])
    components={'released_TLT_local_node_mark':'原节点释放的 TLT 腿',
                'recipient_local_node_mark':'原节点 GLD 接收腿','RV10_local_interaction_mark':'RV10 目标交互',
                'protection_extra_and_cash_overlay_mark':'DBC 等后续目标差','held_drift_vs_final_reference_mark':'实仓漂移',
                'overnight_open_trade_and_reserve_bridge':'隔夜、开盘执行和准备金桥接','fee_effect':'净费用差',
                'compounding_cross_term':'复利桥接','sum_check':'数值残差'}
    contrib=table(['D1 − D0 会计项','全窗差额（个百分点）'],[(v,pp(u[k],3)) for k,v in components.items()])
    cohorts=table(['事后环境','D0 日均收益 bp','D1 日均收益 bp','旧额外 IEF 日均收益 bp','样本日'],
        [(name,*[f"{z.loc[k,'mean_daily_return_bp']:+.2f}" for k in ('D0','D1','ARCH-FIX-IEF5')],
          int(z.loc['D1','sessions']))
         for name,z in [(a,w[w.window.eq(a)].set_index('route')) for a in
             ('名义利率21交易日上升','名义利率21交易日下降','实际利率21交易日上升','实际利率21交易日下降','股债21日同步下跌')]])
    base=notes['D1']
    old=notes['D0']
    snippet=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 长债资金去向 DEST-0</title><style>{CSS}</style>
<header><h1>长债减配资金去向诊断</h1><p>{VERSION} · 2008-06-02 至 2026-11-30 · 已见历史</p>
<p>固定黄金转移改变了风险结构。现有档案缺少同节点、同实际剂量的 IEF 与 BIL 路径。</p></header>
<main><nav><a href="#routes">可比路径</a><a href="#risk">实仓与风险</a><a href="#stress">压力窗口</a><a href="#next">研究裁决</a></nav>
<section id="routes"><h2>原节点与已存档对照</h2>
<div class="grid"><div class="metric"><strong>{b['verified_sessions']:,}</strong>冻结交易日</div>
<div class="metric"><strong>{s['replays']}</strong>原路径成本复现</div>
<div class="metric"><strong>{pct(s['actual_original_dose_mean'])}</strong>原节点平均实际转移</div></div>
{goal}
<p>{s['fixed_month_ends']} 个原目标月中，{s['actual_original_cap_limited_months']} 次低于 5pp，{s['actual_original_zero_months']} 次为零。旧 FIX-IEF5 在原黄金之后继续从 TLT 转出，节点在 RV10 后，额外剂量均值 {pct(s['after_RV10_extra_IEF_mean'])}；其额外剂量和 D1 的原节点数量有 {s['after_RV10_amount_diff_months']} 个月不同。旧现金对照缩放全部风险腿。</p>
{primary_plot(fills,paths)}
{artifacts}</section>
<section id="risk"><h2>风险为何变化</h2>
<p>D0 回撤 {pct(old['max_drawdown'])}、日 ES95 {pct(old['daily_es95'])}；D1 回撤 {pct(base['max_drawdown'])}、日 ES95 {pct(base['daily_es95'])}。D1 年化波动较 D0 高 {pp(base['volatility']-old['volatility'])} 个百分点。较低的最大回撤与更高的日度尾损可同时出现。</p>
{exposure_plot(exposure)}
<p>D0 → D1 实际平均 TLT 费后持仓 {pct(old['avg_TLT'])} → {pct(base['avg_TLT'])}，GLD {pct(old['avg_GLD'])} → {pct(base['avg_GLD'])}。固定 v3 系数的组合久期代理 {s['duration_proxy']['D0']:.2f} → {s['duration_proxy']['D1']:.2f} 年。Euler 方差份额根据过去 210 日收缩协方差与真实收盘仓位，不能代替逐日关键期限 DV01。</p>
{contrib}
<p>以上使用存档持仓的逐日会计差。节点变化、RV10、其他约束、实际持仓漂移、开盘成交、现金及费用逐项收敛到净收益。复利项按实盘累积路径桥接。沿用 Stage 0 NO-GOLD 的 10bp 等风险 63 日历史配对区间，差额跨零。</p></section>
<section id="stress"><h2>既有窗口与宏观环境</h2>
{table(['原冻结窗口','D0 累计','D1 累计','D1−D0 pp','额外 IEF 背景','比例 BIL 背景'],stresses)}
{cohorts}
<p>宏观分组只报告已见日样本的平均表现。非连续日期不拼成新的回撤路径。2013 和 2022 的黄金路径相对 D0 更好，疫情急跌中则落后。历段证据显示保护取舍随环境变化。</p></section>
<section id="next"><h2>DEST-0 裁决</h2><p><strong>现有证据无法辨识黄金作为接收方的独立优势。</strong> 有必要评审一次四组固定规则的同节点、同剂量反证。未运行严格 D2、D3，未提名替代主候选。</p>
<p><a href="evidence_index.md">固定证据索引</a> · <a href="comparator_compatibility.csv">可比性审计</a> · <a href="next_experiment_protocol.md">条件性预注册</a></p></section></main></html>"""
    md(out/'index.html',snippet)
    paths={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(out.rglob('*'))
           if p.is_file() and p.name!='manifest.sha256.json'}
    for n in ('all_weather_dest0.py','all_weather_dest0_report.py'):
        p=ROOT/'tools/market'/n
        paths[p.relative_to(ROOT).as_posix()]=sha(p)
    js(out/'manifest.sha256.json',dict(research=VERSION,files=paths))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=OUT)
    build(p.parse_args().out)
