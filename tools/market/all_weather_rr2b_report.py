"""Render RR-2B Chinese report and linked reproducibility index."""
import html
import json
import base64
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

from tools.market.all_weather_rr2b import MAIN, dr
from tools.market.all_weather_stage1r import js, sha
from tools.market.all_weather_v21 import metrics


FROZEN = '7de3857c5e8f50a48eab2ee359a3488fd3a6fb2c'
REPO = 'https://github.com/chengquansen-comments/Quant'
G = 'reports/research/all-weather-return-risk-allocation'
PREFIX = 'reports/research/all-weather-drawdown-constrained-return'
REFS = {
    'RR-1 收益预测': (dr.RR_PIN,G+'/evidence_index.md'),
    'RR-2A 风险估计': (dr.RR2_PIN,G+'/rr-2a/evidence_index.md'),
    'DR-1 固定风险预算': ('9873338b8db2837bebcfa00b0671c8c7ef406940',PREFIX+'/dr0-dr1/evidence_index.md'),
    'DR-2 整体下行风险': ('45676560ae93fe288f516021f8d1e7135b9a613e',PREFIX+'/dr-2/evidence_index.md'),
    'DR-4 现金替代': ('82ca69bf2bd88aae548ba2850348e6de5ce12bfd',PREFIX+'/dr-4/evidence_index.md'),
    'AW-X X2 收益与风险预算': (dr.X2_PIN,'reports/research/all-weather-excess-return/x2-feasibility/evidence_index.md'),
}


def pct(v):
    return f'{100*v:.2f}%'


def pp(v):
    return f'{100*v:+.3f}pp'


def inline_figure(out, name, alt):
    data=base64.b64encode((out/name).read_bytes()).decode('ascii')
    return f'<figure><img src="data:image/svg+xml;base64,{data}" alt="{html.escape(alt)}"></figure>'


def nav_plot(out,d,bank,frontier,audit):
    colors = ['#163c57','#989593','#1d786d','#ac6353','#516fba','#b28036','#877594']
    plt.rcParams.update({'font.family':'DejaVu Sans','svg.hashsalt':'RR2B','axes.spines.top':False,
                         'axes.spines.right':False,'axes.labelcolor':'#34465b','axes.edgecolor':'#bec8d0'})
    fig, ax = plt.subplots(2,1,figsize=(10,6),sharex=True,layout='constrained')
    dates = pd.to_datetime(d)
    for k,color in zip(('A','B',*MAIN),colors,strict=True):
        r = metrics.returns(bank[k,10,'regular'][0])
        nv = np.cumprod(1.+r)
        dd = 1.-nv/np.maximum.accumulate(np.r_[1.,nv])[1:]
        ax[0].plot(dates,nv,label=k,lw=1.3,color=color)
        ax[1].plot(dates,dd*100,lw=.9,color=color)
    ax[0].set(ylabel='NAV (initial = 1)',yscale='log')
    ax[1].set_ylabel('Drawdown (%)')
    ax[1].invert_yaxis()
    ax[1].xaxis.set_major_locator(mdates.YearLocator(3))
    ax[1].xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    ax[0].legend(ncol=4,loc='upper left',frameon=False)
    for a in ax:a.grid(axis='y',alpha=.18)
    fig.savefig(out/'nav_and_drawdown.svg',metadata={'Date':None})
    plt.close(fig)
    fig, a = plt.subplots(figsize=(9,4),layout='constrained')
    group = {'A','A0','B','SPY',*MAIN,'RB55','RB60','CAP60'}
    for _,row in frontier.iterrows():
        highlighted = row.route in group
        a.scatter(100*row.max_drawdown,100*row.cagr,s=35 if highlighted else 16,
                  color='#1d786d' if row.route in MAIN else ('#163c57' if highlighted else '#b4c1ca'),zorder=3)
        if highlighted:
            offsets={'C-COND':(-6,7),'C-DEF':(3,-11),'A':(5,6),'C-TREND':(3,5),'C-MRC':(-10,-12)}
            a.annotate(row.route,(100*row.max_drawdown,100*row.cagr),xytext=offsets.get(row.route,(4,5)),textcoords='offset points',fontsize=8)
    a.axvline(15.7748,color='#a45849',ls='--',lw=1)
    a.axhline(11.3693,color='#a45849',ls=':',lw=1)
    a.set(xlabel='Maximum drawdown (%)',ylabel='Net CAGR (%)')
    a.grid(alpha=.18)
    fig.savefig(out/'frontier.svg',metadata={'Date':None})
    plt.close(fig)
    fig, (a,b) = plt.subplots(2,1,figsize=(10,4.8),sharex=True,layout='constrained')
    c = audit[audit.route.eq('C-COND')]
    months = pd.to_datetime(c.date)
    risk = [col for col in c if col.startswith('applied_')]
    capital = [f'w_C_{x}' for x in ('Equity','TLT','IEF','GLD','DBC','BIL')]
    a.stackplot(months,100*c[risk].to_numpy().T,colors=colors[:5],labels=[x[8:] for x in risk])
    b.stackplot(months,100*c[capital].to_numpy().T,colors=[*colors[:5],'#d2cec4'],labels=[x[4:] for x in capital])
    a.set(ylabel='Strategic risk budget (%)',ylim=(0,100))
    b.set(ylabel='Final capital target (%)',ylim=(0,100))
    b.legend(loc='lower center',bbox_to_anchor=(.5,-.4),ncol=6,frameon=False)
    fig.savefig(out/'budgets_and_targets.svg',metadata={'Date':None})
    plt.close(fig)


def audit_index(out):
    files = sorted(p.name for p in out.iterdir() if p.is_file() and p.name not in ('manifest.sha256.json','evidence_index.md'))
    items = '\n'.join(f'- [{name}]({name})' for name in files)
    (out/'evidence_index.md').write_text(f'''# AW-RR@1.2.0 · RR-2B 证据索引

[中文研究报告](index.html) · [预注册冻结提交]({REPO}/commit/{FROZEN}) · [SHA-256](manifest.sha256.json)

{items}

## 源码

- [策略与执行](../../../../tools/market/all_weather_rr2b.py)
- [统计与归因](../../../../tools/market/all_weather_rr2b_analysis.py)
- [报告与图表](../../../../tools/market/all_weather_rr2b_report.py)

## 历史证据

'''+'\n'.join(f'- [{k}]({REPO}/blob/{pin}/{file})' for k,(pin,file) in REFS.items())+'\n',encoding='utf8')
    js(out/'manifest.sha256.json',dict(files={n:sha(out/n) for n in files+['evidence_index.md']},
       sources={f'tools/market/{n}':sha(Path(__file__).with_name(n)) for n in
            ('all_weather_rr2b.py','all_weather_rr2b_analysis.py','all_weather_rr2b_report.py')}))


def report(out,d,bank,comp,boot,audit,statuses,frontier):
    nav_plot(out,d,bank,frontier,audit)
    full=comp.query('bps == 10 and mode == "regular" and window == "全期"').set_index('route')
    eq=pd.read_csv(out/'equal_vol_metrics.csv').query('bps==10 and mode=="regular" and window=="全期"').set_index('route')
    data=pd.read_csv(out/'asset_efficiency.csv').query('window=="full" and asset not in ["SPY","QQQ"]')
    exposure=pd.read_csv(out/'actual_exposures.csv').query('window=="full"').set_index('route')
    verdict=json.loads((out/'verdict.json').read_text('utf-8'))
    primary=statuses['C-COND']
    a0=full.loc['A0']
    b=full.loc['B']
    c=full.loc['C-COND']
    ci=boot.query('route=="C-COND" and reference=="A" and form=="equal" and block==63').iloc[0]
    mainkeys=('A0','A','B',*MAIN,'S-C-COND','WF-C-COND','VOL-MATCH','WF-VOL','RB55','RB60','SPY')
    name=['方案','净年化','最大回撤','波动率','Sharpe','Calmar','日 ES95','等波动年化','股票实际仓位','BIL 实际仓位','年化换手']
    body=[]
    for k in mainkeys:
        r=full.loc[k]
        w=exposure.loc[k]
        body.append([k,pct(r.cagr),pct(r.max_drawdown),pct(r.volatility),f'{r.sharpe:.3f}',f'{r.calmar:.3f}',
                     pct(r.daily_es95),pct(eq.loc[k,'cagr']),pct(w.STOCK),pct(w.CASH),pct(r.annual_turnover)])
    strategy=pd.DataFrame(body,columns=name)
    eff=pd.DataFrame([{'资产':r.asset,'战略预算':pct(r.strategic_budget),'实际资本':pct(r.average_capital),
                  'Euler 风险份额':pct(r.average_euler_share),'年化边际波动':pct(r.average_marginal_annual_vol),
                  '日均收益贡献（bp）':f'{r.daily_pnl_contribution*1e4:.2f}',
                  '日均每单位风险贡献（bp）':f'{r.daily_return_per_risk_share*1e4:.2f}' if np.isfinite(r.daily_return_per_risk_share) else '—'}
                 for r in data.itertuples()])
    states=pd.DataFrame([{'方案':k,'执行月':v['months_by_disposition'].get('EXECUTABLE',0),'完整事件':v['supported_events'],
                  '等波动 ΔA':pp(v['equal_vol_vs_A']),'等波动 ΔB':pp(v['equal_vol_vs_B']),
                  '等波动 Δ同平均预算':pp(v['equal_vol_vs_static']),'一级':v['history'],
                  '二级':'通过' if v['stage_pass'] else '未通过','三级':'通过' if v['final_pass'] else '未通过'}
                for k,v in statuses.items()])
    rank=pd.read_csv(out/'signal_rank_summary.csv').round(4)
    cmonths=audit.query('route=="C-COND" and next_open!=""')
    dispositions=cmonths.status.value_counts().rename_axis('月末处置').reset_index(name='次数')
    executed=cmonths[cmonths.status.eq('EXECUTABLE')]
    cash_change=pct((executed.w_C_BIL-executed.w_A_BIL).mean()) if len(executed) else '—'
    stock_change=pct((executed.w_C_Equity-executed.w_A_Equity).mean()) if len(executed) else '—'
    vol_residual=executed.residual_vol_bp.abs().max()
    rc_residual=executed.max_euler_error_bp.max()
    att=pd.read_csv(out/'linked_return_attribution.csv').query('route=="C-COND" and window=="全期"').copy()
    for key in ['wealth_delta',*dr.ASSETS,'fee']:
        att[key]=att[key].map(pp)
    att=att[['reference','wealth_delta',*dr.ASSETS,'fee']].rename(columns={'reference':'参照','wealth_delta':'总复利财富差','fee':'费用'})
    cost=pd.read_csv(out/'equal_vol_metrics.csv').query('route in ["A","B","C-COND"] and window=="全期"')
    cost=cost.pivot(index=['bps','mode'],columns='route',values='cagr').reset_index()
    cost['C−A']=(cost['C-COND']-cost.A).map(pp)
    cost['C−B']=(cost['C-COND']-cost.B).map(pp)
    cost=cost[['bps','mode','C−A','C−B']].rename(columns={'bps':'单边成本(bp)','mode':'执行口径'})
    failures=[]
    for k,v in statuses.items():
        failures.append(f"- **{k} · rr2b-{k.lower()}@1.0.0**。一级 {v['history']}，未通过的一级门槛为 " +
                        '、'.join(i for i,x in v['mechanism_gates'].items() if not x)+
                        f"。历史判断基于 {v['supported_events']} 个完整部署事件。")
    appendix='''趋势信号与原战术动量符号完全重合；这里同时保留原动量规则，因此只能评价附加预算层的边际效果。边际风险直接从同一冻结协方差推导。条件相关性继承 DR-4 的探索性质。长期溢价代理仅用历史超额增长。独立的 RR-2C 收益风险联合评价可检验这些风险信息是否需要收益信息才能产生增量。'''
    conclusion=f"首个固定探索方案 C-COND 等波动年化相对 RB40 为 {pp(primary['equal_vol_vs_A'])}，相对现金替代 B 为 {pp(primary['equal_vol_vs_B'])}，相对同平均预算静态对照为 {pp(primary['equal_vol_vs_static'])}。63 日配对区块校正区间为 [{pp(ci.adjusted_low)}, {pp(ci.adjusted_high)}]。"
    floor=f"正式 A0 距 SPY {pp(full.loc['SPY','cagr']-a0.cagr)}。C-COND 距 SPY {pp(primary['spy_gap'])}，较 A0 缩小 {pp(primary['raw_cagr_vs_A0'])}。"
    (out/'failure_evidence.md').write_text('# RR-2B 各方案裁决\n\n'+conclusion+'\n\n'+'\n'.join(failures)+
          '\n\n'+appendix+'\n\nAW-ER 沿用 DR-4 依赖清单。正式证据树缺少独立 AW-ER 状态与可核验账本，未据此新增机制。\n',encoding='utf8')
    (out/'reproduction.md').write_text('''# 独立离线复现

解压 `reproduce-rr2b.zip`，在解压根目录安装 `requirements-rr2b.txt` 并执行。

```text
python -m pip install -r requirements-rr2b.txt
python -m tools.market.all_weather_rr2b
```

复现包包含 DR-1 冻结账本及输入、原执行适配器、冻结 DR-4 现金替代 B 子账本、本轮预注册、代码和预期 SHA-256。运行后对照 `expected-rr2b.json` 的核心输出。Python 3.11。复现过程使用冻结归档行情。
''',encoding='utf8')
    (out/'index.html').write_text(f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>全天候 RR-2B｜动态相对风险预算</title><style>
    :root{{--ink:#17334a;--sub:#4b5f6e;--accent:#116f63;--line:#d4e0e2;--paper:#f4f8f7}}*{{box-sizing:border-box}} body{{font-family:system-ui,"Microsoft YaHei",sans-serif;color:var(--ink);margin:0;line-height:1.65}} header{{background:#113749;color:white;padding:55px max(5vw,20px)}} header h1{{margin:8px 0;font-weight:650;font-size:clamp(1.65rem,5vw,3rem)}} header p{{max-width:900px;margin:0}}main{{max-width:1200px;margin:0 auto;padding:25px max(3vw,18px) 60px}} a{{color:var(--accent)}} header a{{color:#a6ece0}}nav{{margin:12px 0 24px;display:flex;flex-wrap:wrap;gap:14px}}h2{{font-weight:650;margin-top:34px}}.deck{{padding:18px;background:var(--paper);border-left:4px solid var(--accent)}}.scroll{{overflow:auto}}.dataframe{{width:100%;border-collapse:collapse;font-size:.88rem;white-space:nowrap}}th,td{{border:0;border-bottom:1px solid var(--line);padding:.475rem;text-align:right}}th{{background:#e4eeef}}th:first-child,td:first-child{{text-align:left}} figure{{margin:12px 0}} img{{width:100%;height:auto;display:block}}small{{color:var(--sub)}} </style></head><body><header>
    <p>AW-RR@1.2.0 · 2008-06-02 至 2026-11-30 · 已见历史</p><h1>动态相对风险预算</h1><p>比较同一总体事前风险下的相对预算调整、RB40 原始路径与防御腿现金替代。</p></header><main>
    <nav><a href="#conclusion">研究结论</a><a href="#returns">净值与回撤</a><a href="#budget">风险预算</a><a href="#signals">信息检验</a><a href="#frontier">配置前沿</a><a href="evidence_index.md">证据索引</a></nav>
    <section id="conclusion"><h2>研究结论</h2><div class="deck"><p>{conclusion}</p><p>{floor}</p>
    <p>阶段候选与终局候选分别为 {verdict['stage_candidate'] or '空'}、{verdict['final_candidate'] or '空'}。正式基线为 ERC100-M4375@1.2.0。</p></div>
    <div class="scroll">{states.to_html(index=False,border=0)}</div><p>样本内同步重采样使用 21／63／126 日区块，每项 10,000 次。每种区块长度采用 13 对比较的 Bonferroni 校正。剔除年份和事件沿用原路径的日净对数贡献。</p></section>
    <section id="returns"><h2>实际执行净值与回撤</h2>{inline_figure(out,'nav_and_drawdown.svg','RB40、现金替代和五种动态方案的净值与回撤')}
    <div class="scroll">{strategy.to_html(index=False,border=0)}</div><p>成本为单边 10bp。等波动列使用 BIL 对超额收益降量，系数按全期实现波动计算。按历史可见信息构建的对照单列为 WF。</p>
    <h3>成本及成交延迟</h3><div class="scroll">{cost.to_html(index=False,border=0)}</div>
    <h3>股票、防御资产、现金与费用的复利归因</h3><div class="scroll">{att.to_html(index=False,border=0)}</div><p>累计财富差按最初本金的百分点表示。资产列采用实际成交和持仓的日损益，保留跨期复利。相对静态路径的配置溢价仍受求解成功率及实际预算残差影响。</p></section>
    <section id="budget"><h2>风险预算、最终权重与资产效率</h2>{inline_figure(out,'budgets_and_targets.svg','C-COND 的目标风险预算及最终资本权重')}
    <div class="scroll">{dispositions.to_html(index=False,border=0)}</div><p>C-COND 成功执行月的目标股票与 BIL 相对母本平均变化分别为 {stock_change} 和 {cash_change}。最大事前波动率残差 {vol_residual:.3g}bp，目标 Euler 份额最大残差 {rc_residual:.3g}bp。未找到约束内解的日期保留原目标，此结果受约束和求解器共同影响。</p>
    <div class="scroll">{eff.to_html(index=False,border=0)}</div><p>贡献按日初持仓和当日实际损益求得，费用单列。Euler 风险用日初权重和前收盘协方差。资本权重为收盘实持。SPY 与 QQQ 合并为一个风险组，目标权重各半。条件决策先用原 ERC 和战术规则生成候选，再用同一协方差配平最终资本目标。</p></section>
    <section id="signals"><h2>信息价值与重叠</h2><div class="scroll">{rank.to_html(index=False,border=0)}</div><p>标签为下月可完整兑现的开盘至开盘超额收益，以及该持有区间内股票下跌日的防御表现。表中为信号排序的按月横截面相关系数；分组收益和单资产相关系数见信号账本。</p><p>{appendix}</p></section>
    <section id="frontier"><h2>历史配置前沿</h2>{inline_figure(out,'frontier.svg','净年化和最大回撤前沿与收益回撤门槛')}<p>框定的门槛为 15.7748% 最大回撤和 11.3693% 年化。前沿仅采用冻结路径，含固定高股票风险预算与探索性参照。历史最高收益取决于冻结的有限实验范围。回撤是历史度量。</p><p><a href="frontier_targets.csv">收益台阶与所需风险</a> · <a href="linked_return_attribution.csv">实际损益归因</a> · <a href="failure_evidence.md">失败证据</a> · <a href="reproduction.md">离线复现</a></p></section>
    </main></body></html>''',encoding='utf8')
    audit_index(out)
