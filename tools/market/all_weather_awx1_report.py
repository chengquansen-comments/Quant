"""Standalone AW-X result report and independent published-ledger checks."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_awx1 import ASSETS,BASE,BENCHMARKS,CANDIDATES,FROZEN,OUT,PARENT,ROOT,VERSION
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658'
REPO='https://github.com/chengquansen-comments/Quant'
SOURCE_NAMES=('all_weather_awx1.py','all_weather_awx1_analysis.py','all_weather_awx1_report.py')
LABELS=dict(A0='原全天候',A1='全换 QQQ',A2='分层固定等权',A3='分层等风险',A4='组内相对动量',
            A5='独立入池 25%',A6='独立入池 40%',SPY='SPY 持有',QQQ='QQQ 持有',BAL50='股票各半',
            SPY10='固定增配 SPY',QQQ10='固定增配 QQQ',SPY40='纯 SPY 40% 风险预算')


def pc(x,n=2):
    return f'{100*x:.{n}f}%'


def pp(x,n=3):
    return f'{100*x:+.{n}f}'


def path_figure(m,bank):
    fig,axes=plt.subplots(2,1,figsize=(10.5,6.2),sharex=True,layout='constrained')
    dates=pd.to_datetime(m.dates[m.start:])
    for j,k in enumerate((*CANDIDATES,'SPY','QQQ')):
        r=bank[k,10,'Raw','regular','original']
        nav=np.cumprod(1.+r)
        top=np.maximum.accumulate(np.r_[1.,nav])[1:]
        line,=axes[0].plot(dates,nav,label=k,lw=1.28 if j<=6 else .95,ls='-' if j<=6 else '--')
        axes[1].plot(dates,100.*(nav/top-1.),lw=.98,color=line.get_color(),ls='-' if j<=6 else '--')
    axes[0].set_yscale('log')
    axes[0].set_ylabel('NAV / initial NAV (log scale)')
    axes[1].set_ylabel('Drawdown (%)')
    axes[0].legend(frameon=False,ncols=5)
    for ax in axes:
        ax.grid(axis='y',alpha=.23)
        ax.spines[['top','right']].set_visible(False)
    return chart(fig,'各固定方案、SPY及QQQ的实际净值与回撤',
                 '所有序列含单边 10bp 交易费用。对数净值比较长期复利，第二幅图为实际回撤。')


def frontier_figure(df):
    fig,axes=plt.subplots(1,2,figsize=(12,4.9),layout='constrained')
    markers={'A':'o','S':'s','Q':'^','B':'D'}
    for ax,scope in zip(axes,('original','equal_risk'),strict=True):
        k=df[df.scope.eq(scope)].sort_values('max_drawdown')
        efficient=k[k.frontier]
        ax.plot(100.*efficient.max_drawdown,100.*efficient.cagr,ls='--',color='#819bab',lw=1)
        for i,row in enumerate(k.itertuples()):
            ax.scatter(100.*row.max_drawdown,100.*row.cagr,s=32,c='#087f68' if row.frontier else '#7490a6',
                       marker=markers[row.route[0]])
            ax.annotate(row.route,(100.*row.max_drawdown,100.*row.cagr),fontsize=7.5,
                        xytext=(4,[5,-2,9,-8][i%4]),textcoords='offset points')
        ax.axvline(15.7748,lw=.9,color='#af5c4f',alpha=.7)
        ax.set_xlabel('Max drawdown (%)')
        ax.set_ylabel('CAGR (%)')
        ax.set_title('Actual net portfolios' if scope=='original' else 'Common volatility diagnostics')
        ax.grid(alpha=.17)
        ax.spines[['top','right']].set_visible(False)
    return chart(fig,'实际与等波动年化收益和最大回撤前沿',
           '仅用预先冻结的候选和强基准画前沿。等波动面板以 BIL 混合收益，仅作比较。红线为基线回撤上限。')


def independent(out):
    scores=pd.read_csv(out/'full_comparison.csv')
    ledger=pd.read_csv(out/'daily_ledger_10bp.csv.gz')
    ledger=ledger[ledger.tier.eq('Raw')&ledger['mode'].eq('regular')]
    comp=scores[scores.window.eq('全期')&scores.bps.eq(10)&scores.tier.eq('Raw')&
                scores['mode'].eq('regular')&scores.scope.eq('original')].set_index('route')
    end,checks={},[]
    for k,z in ledger.groupby('route'):
        nav=z.nav.to_numpy()
        prior=np.r_[100000.,nav[:-1]]
        period=(pd.Timestamp(z.date.iloc[-1])-pd.Timestamp(z.date.iloc[0])).days+1
        trailing=1.-nav/np.maximum.accumulate(np.r_[100000.,nav])[1:]
        cagr=(nav[-1]/100000.)**(365.2425/period)-1.
        volatility=np.std(nav/prior-1.,ddof=1)*np.sqrt(252.)
        np.testing.assert_allclose([cagr,trailing.max(),volatility,z.cost.sum()],
                                   comp.loc[k,['cagr','max_drawdown','volatility','fees']].astype(float),atol=3e-9,rtol=0.)
        pnls=z[['pnl_'+a for a in ASSETS[:-1]]].sum(axis=1).to_numpy()
        residual=abs(nav-prior-pnls-z.reserve_pnl+z.cost).max()
        assert residual<5e-8 and len(nav)==4654 and z.date.is_unique
        checks.append(dict(route=k,days=len(nav),max_rebuilt_daily_equity_residual_usd=residual))
        end[k]=nav[-1]
    assert len(checks)==25
    foundation=comp.loc['A0']
    np.testing.assert_allclose([foundation.cagr,foundation.max_drawdown,foundation.volatility,foundation.sharpe],
      [0.07440633784930276,0.1577476034956149,0.08191285791023392,0.7591165],atol=1e-7,rtol=0.)
    np.testing.assert_allclose([foundation.upside_capture,foundation.downside_capture,comp.loc['SPY','cagr']],
                               [0.381590,0.202291,0.11369306968428856],atol=6e-7,rtol=0.)
    match=pd.read_csv(out/'risk_matching.csv')
    assert match.matched_residual_bp.abs().max()<1e-6
    attrs=pd.read_csv(out/'return_attribution.csv')
    assert attrs.residual.abs().max()<1e-11
    checks_summary=dict(status='PASS',checks=checks,checked_costs_bps=10,regular_only=True,
         verified_experimental_ledgers=len(pd.read_csv(out/'ledger_checks.csv')),
         max_residual_in_linked_attribution=float(attrs.residual.abs().max()),
         baseline_target_count=223,common_sessions=4654)
    js(out/'independent_recheck.json',checks_summary)
    return checks_summary


def render(out,m,front,wealth,boot,drop,dd,verdict,candidate,bank):
    read=lambda n:pd.read_csv(out/n)
    main=read('cost_delay_sensitivity.csv')
    real=main[main.bps.eq(10)&main.tier.eq('Raw')&main['mode'].eq('regular')&main.scope.eq('original')].set_index('route')
    norm=main[main.bps.eq(10)&main.tier.eq('Raw')&main['mode'].eq('regular')&main.scope.eq('equal_risk')].set_index('route')
    ex=main[main.bps.eq(10)&main.tier.eq('ExAnte8')&main['mode'].eq('regular')&main.scope.eq('original')].set_index('route')
    rc=read('risk_contribution.csv')
    eq_risk=rc[rc.span.eq('full')&rc.asset.isin(('SPY','QQQ'))].groupby('route').mean_variance_share.sum()
    cash_control=read('equity_matching.csv').query('bps == 10 and tier == "Raw"')
    max_cap_gap=cash_control[cash_control.reference.str.startswith('CAP')].equity_capital_residual.abs().max()
    periods=read('regime_comparison.csv')
    periods=periods[periods.bps.eq(10)&periods.tier.eq('Raw')&periods['mode'].eq('regular')&periods.scope.eq('original')]
    path=periods.pivot(index='window',columns='route',values='return_total')
    data=json.loads((out/'data_manifest.json').read_text('utf-8'))
    sections=[]
    join=lambda items:' · '.join(items)
    def section(key,title,body):
        sections.append((key,title,f'<section id="{key}"><h2>{title}</h2>{body}</section>'))
    headline=('历史门槛达标候选 '+candidate+'，提交 Planning 审查。' if candidate else
              '终局和收益引擎晋级均无合格候选。研究主基线维持 ERC100-M4375@1.2.0。')
    section('structure','冻结策略和数据',
      f'<p>2008-06-02 至 2026-11-30，共 4,654 个 XNYS 交易日，另有 {data["warmup_sessions"]} 个预热日。QQQ 取自本地含分红总回报档案，QQQ 和原六资产面板的开、收盘时钟一致。三档成本下原组合逐日复现。</p>'
      '<p>原 210 日协方差、25% 对角收缩、43.75% 动量、黄金转移、RV10、DBC 保护及 BIL 保持冻结。分层组的外部股票指数只作信号输入，真实投资组合逐腿计价、成交并支付费用。A4 保持 A2 的外层股票目标，用既定周期与幅度做内部相对倾斜。</p>'
      +table(('方案','结构'),[(k,LABELS[k]) for k in (*CANDIDATES,*BENCHMARKS)]))
    section('frontier','收益、回撤与有效前沿',
      table(('方案','原始 CAGR','距 SPY（百分点）','最大回撤','波动率','Sharpe','Sortino','Calmar','日 ES95','最大水下日'),
       [(k,pc(real.loc[k,'cagr']),pp(real.loc[k,'cagr_vs_SPY_buy_hold']),pc(real.loc[k,'max_drawdown']),
         pc(real.loc[k,'volatility']),f'{real.loc[k,"sharpe"]:.2f}',f'{real.loc[k,"sortino"]:.2f}',
         f'{real.loc[k,"calmar"]:.2f}',pc(real.loc[k,'daily_es95'],3),real.loc[k,'longest_underwater_sessions'])
        for k in (*CANDIDATES,*BENCHMARKS)])
      +frontier_figure(pd.read_csv(out/'effective_frontier.csv'))+path_figure(m,bank))
    section('risk','实际持仓、Euler 风险与匹配残差',
      f'<p>10bp 原始组合的共同等波动水平为 {pc(norm.loc["A0","volatility"],4)}。BIL 合成收益用于事后诊断。事前 8% 风险上限使用252个已见交易日的净收益重新成交。资金对照从当月候选目标构建，最终实际股票资金权重残差最大 {pc(max_cap_gap,4)}。风险匹配残差和日常漂移列入账本。</p>'
      +table(('方案','实际 SPY','实际 QQQ','股票资金合计','股票 Euler 份额','SPY Beta','等波动 CAGR','事前8% CAGR','事前8%实际波动'),
         [(k,pc(real.loc[k,'SPY_actual']),pc(real.loc[k,'QQQ_actual']),pc(real.loc[k,'stock_weight_actual']),
           pc(eq_risk[k]),f'{real.loc[k,"beta_spy"]:.3f}',pc(norm.loc[k,'cagr']),pc(ex.loc[k,'cagr']),pc(ex.loc[k,'volatility']))
          for k in (*CANDIDATES,'SPY10','QQQ10','SPY40')])
      +table(('候选','等波动 ΔA0','同资金 SPY Δ','同目标Euler SPY Δ','63日年化增量区间（百分点）'),
        [(k,pp(v['equal_delta']),pp(v['capital_matched_delta']),pp(v['same_euler_delta']),
          join(pp(u) for u in v['ci63'])) for k,v in verdict.items()]))
    def contrast(a,b,period=63):
        z=boot[boot.route.eq(a)&boot.reference.eq(b)&boot.metric.eq('cagr_delta')&boot.bps.eq(10)&
               boot.tier.eq('Raw')&boot['mode'].eq('regular')&boot.scope.eq('equal_risk')&boot.block.eq(period)]
        row=z.iloc[0]
        return f'[{pp(row.ci_low)}, {pp(row.ci_high)}]'
    exposures=read('stock_style_regression.csv')
    full_style=exposures[exposures.window.eq('全期')].set_index('route')
    section('mechanism','QQQ 选择、组内配比与股票预算',
      f'<p>SPY 和 QQQ 日收益相关性为 {full_style.loc["A0","qqq_spy_return_corr"]:.3f}。固定增配 QQQ 相对用同一融资规则增配 SPY 的原始 CAGR 增量为 {pp(real.loc["QQQ10","cagr"]-real.loc["SPY10","cagr"])} 个百分点，同时承担更深的最大回撤。固定等权分层 A2 的等波动增量为 {pp(norm.loc["A2","cagr_vs_A0"])} 个百分点。</p>'
      +table(('相对比较','原始年化差（百分点）','等波动年化差（百分点）','63日区间（百分点）'),
        [(f'{a} / {b}',pp(real.loc[a,'cagr']-real.loc[b,'cagr']),
          pp(norm.loc[a,'cagr']-norm.loc[b,'cagr']),contrast(a,b)) for a,b in [('A3','A2'),('A4','A2'),('A6','SPY40')]])
      +'<p>组内等风险和组内动量用 A2 直接对比。A6 与纯 SPY 的 40% 战略预算对照用于核验股票预算变化。价格回归给出 QQQ 相对 SPY 的风格暴露，结果保留科技、成长、行业和估值重合。</p>')
    fig,ax=plt.subplots(figsize=(10.5,3.4),layout='constrained')
    monthly=read('equity_exposure_audit.csv')
    for k in CANDIDATES:
        x=monthly[monthly.route.eq(k)]
        ax.plot(pd.to_datetime(x.month_end_observed),100.*x.equity_Euler,label=k,alpha=.85,lw=1.)
    ax.set_ylabel('Equity Euler risk share (%)')
    ax.legend(ncols=7,frameon=False,loc='upper left')
    ax.grid(axis='y',alpha=.2)
    section('risk-path','股票风险预算演化',chart(fig,'股票组逐月实际风险份额','SPY 与 QQQ 的 Euler 份额按日加总后逐月平均。'))
    section('stress','冻结分段与压力窗口',
      table(('阶段',*CANDIDATES,'SPY','QQQ'),[(k,*(pc(path.loc[k,j]) for j in (*CANDIDATES,'SPY','QQQ'))) for k in (*PERIODS,*STRESS)])
      +'<p>表中为原始路径的窗口累计净收益。另附 QQQ 同时下跌且跑输 SPY 的月份诊断。该标签仅用于解释，保持冻结的晋级窗口。</p>'
      +table(('方案','最大回撤峰值','谷底','恢复日期','回撤超限（百分点）','最大损失腿','股组贡献（百分点）','国债贡献（百分点）'),
       [(k,row.peak,row.trough,row.recovered if pd.notna(row.recovered) else '未恢复',
         pp(row.level_to_max_allowed_excess),row.largest_asset_loss,pp(row.SPY+row.QQQ),pp(row.TLT+row.IEF))
        for k in CANDIDATES for row in dd[dd.route.eq(k)&dd['rank'].eq(1)].itertuples()]))
    a=wealth[wealth.window.eq('全期')&wealth.bps.eq(10)&wealth.reference.eq('A0')].set_index('route')
    section('pnl','收益来源及配置交互',
      '<p>表中为全期累计收益差的复利链接贡献，采用百分点。QQQ 资产选择按 A1 全换、其他候选各半为中性比例，组内配置项计入相对中性比例的偏差。动量、RV10 的跨资产备查项与股票及其他腿已分入主分解，勿重复加总。</p>'
      +table(('方案','累计收益差','股票总敞口','QQQ选择','组内配比','风险平价其他腿','动量其他腿','RV10其他腿','费用','对账残差'),
        [(k,*(pp(a.loc[k,c],2) for c in ('raw_cumulative_difference','equity_capital_against_SPY','fixed_QQQ_selection',
           'internal_equity_allocation','erc_non_equity_interaction','momentum_non_equity_interaction','rv10_non_equity_interaction','fees','residual')))
         for k in CANDIDATES[1:]]))
    section('decisions','门槛、限制与下一步',
      f'<p><strong>{headline}</strong></p>'
      +table(('方案','裁决','等波动 ΔA0','尚缺 SPY 年化（百分点）','尚需减少回撤（百分点）','可承受年化收益损耗（百分点）'),
        [(k,v['status'],pp(v['equal_delta']),pp(v['spy_cagr_gap']),pp(v['drawdown_gap']),pp(v['maximum_return_drag_to_keep_spy_lead']))
         for k,v in verdict.items()])
      +table(('方案','上涨捕获','下跌捕获','年化换手','累计交易费用'),
        [(k,pc(real.loc[k,'upside_capture']),pc(real.loc[k,'downside_capture']),pc(real.loc[k,'annual_turnover']),
          f'USD {real.loc[k,"fees"]:,.0f}') for k in CANDIDATES])
      +'<p>主要统计为 63 日配对区块 2,000 次，另附 21/126 日敏感性、三档成本、两类一日延迟和最大贡献剔除。全部属于已见历史。QQQ 相对 SPY 的贡献包含科技、成长、估值及指数选择的共同暴露，账面归因无法逐一识别。</p>'
      +f'<p><a href="evidence_index.md">证据索引</a> · <a href="{PLAN}">Planning 对话</a></p>')
    nav=''.join(f'<a href="#{key}">{title}</a>' for key,title,_ in sections)
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AW-X X1-QQQ · 全天候股票收益引擎</title><style>{CSS}</style><body>
<header><h1>QQQ 能否提高全天候的收益？</h1><p>QuantSaaS · {VERSION} · X1-QQQ · 2008-06-02 至 2026-11-30</p>
<p>{headline}</p></header><main><nav>{nav}</nav>{''.join(x[2] for x in sections)}</main></body></html>'''
    (out/'index.html').write_text(html,encoding='utf-8',newline='\n')
    md(out/'objective.md',f'# AW-X X1-QQQ\n\n{headline}\n\n冻结基线 `{BASE}`。同窗、含费用长期收益以 SPY 为基准，最大回撤以 15.7748% 为上限。检验净收益是否源自 QQQ 载体、组内配置或更高股票风险。候选仅为 A1 至 A6。')
    lines=['# AW-X X1-QQQ 候选裁决','',headline,'',
           '| 方案 | 历史裁决 | 等波动 ΔA0（百分点） | 同资金SPY Δ（百分点） | 63日区间 |','|---|---|---:|---:|---|']
    lines.extend(f'| {k} | {v["status"]} | {pp(v["equal_delta"])} | {pp(v["capital_matched_delta"])} | {pp(v["ci63"][0])} 至 {pp(v["ci63"][1])} |'
                 for k,v in verdict.items())
    lines.extend(['','判为 PROVISIONAL 时，点估计通过且配对区间包含零。A6 只用于判读增加股票组风险预算的边界。所有结果使用已见历史。'])
    md(out/'candidate_verdicts.md','\n'.join(lines))
    md(out/'next_experiment_protocol.md',
        '# Planning 评审\n\n'+('如授予独立任务，以 '+candidate+' 为唯一冻结起点，检验保护、恢复、固定现金与同敞口对照。' if candidate else
           '保持冻结基线。依据各候选的 SPY 收益缺口、超额回撤与可承受的收益损耗审查是否仍具研究价值。')+
        '\n\nA6 为股票预算边界。新的风险状态机、调参、生产更新须另行授权。')
    independent(out)
    index(out)


def index(out):
    files=sorted(x.name for x in out.iterdir() if x.is_file() and x.name not in ('manifest.sha256.json','evidence_index.md','reproduce-x1-qqq.zip'))
    links=[f'- [{n}]({n})' for n in files]
    md(out/'evidence_index.md','\n'.join([
        '# AW-X X1-QQQ 固定证据','','[Planning 对话]('+PLAN+') · [冻结输入与旧策略源码]('+REPO+'/commit/'+FROZEN+')',
        '','解压独立复现包、安装其中列明的 Python 依赖，在解压目录执行以下命令。','',
        '```sh','python -m tools.market.all_weather_awx1','```','','## 工件','',
        '- [独立复现包](reproduce-x1-qqq.zip)','- [SHA256 清单](manifest.sha256.json)',*links,
        '','## 源码','',*(f'- [{s}](../../../../tools/market/{s})' for s in SOURCE_NAMES)]))
    pack=out/'reproduce-x1-qqq.zip'
    if pack.exists():
        files.append(pack.name)
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in [*files,'evidence_index.md']},
          sources={f'tools/market/{n}':sha(ROOT/'tools/market'/n) for n in SOURCE_NAMES}))
