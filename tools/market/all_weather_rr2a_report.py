"""Chinese report for a frozen covariance-only backtest experiment."""
from html import escape

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market import all_weather_rr2a as rr
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


CODE=['all_weather_rr2a.py','all_weather_rr2a_analysis.py','all_weather_rr2a_report.py','all_weather_rr2a_verify.py']
COLORS={'A0':'#1a3e67','A1':'#316d9d','A2':'#13817a','A3':'#99643d','A4':'#775bc3','SPY':'#7b8188'}
REPO='https://github.com/chengquansen-comments/Quant'


def pct(v):
    return f'{v:.2%}' if np.isfinite(v) else '—'


def pp(v):
    return f'{v*100:+.3f}' if v is not None and np.isfinite(v) else '—'


def plots(nav,t,roll,rc):
    fig,axs=plt.subplots(2,1,figsize=(11,5.7),sharex=True,layout='constrained')
    for k,color in COLORS.items():
        f=nav[nav.route.eq(k)]
        d=pd.to_datetime(f.date)
        vals=f.nav/100000.
        dd=vals/np.maximum.accumulate(np.r_[1.,vals])[1:]-1.
        axs[0].plot(d,vals,label=k,color=color,lw=1.1)
        axs[1].plot(d,100.*dd,color=color,lw=1.05)
    axs[0].set_ylabel('Net NAV / initial NAV')
    axs[0].set_yscale('log')
    axs[1].set_ylabel('Drawdown (%)')
    axs[0].legend(frameon=False,ncols=6)
    for ax in axs:
        ax.grid(axis='y',alpha=.2)
    pnl=chart(fig,'全期净值及回撤','正常成交，单边10bp，账户净值基于真实持仓和交易。')
    fig,ax=plt.subplots(figsize=(10.7,3.5),layout='constrained')
    for (_,z) in t.iterrows():
        c=COLORS.get(z.route,'#9aa5b1')
        ax.scatter(100.*z.max_drawdown,100.*z.cagr,color=c,zorder=3)
        if z.route in COLORS:
            ax.annotate(z.route,(100.*z.max_drawdown,100.*z.cagr),textcoords='offset points',xytext=(5,2),fontsize=8)
    ax.axvline(15.7748,color='#427da3',ls='--',lw=.9)
    ax.axhline(11.3693069684,color='#8e5b4c',ls='--',lw=.9)
    ax.set(xlabel='Maximum drawdown (%)',ylabel='Net CAGR (%)')
    ax.grid(alpha=.16)
    frontier=chart(fig,'风险收益散点与目标区域','纵轴为净年化收益，横轴为最大回撤。两条虚线标出原基线回撤和同期SPY收益。')
    fig,axs=plt.subplots(3,1,figsize=(11,7.1),sharex=True,layout='constrained')
    for k,c in COLORS.items():
        if k=='SPY':
            continue
        f=nav[nav.route.eq(k)]
        z=roll[(roll.route==k)&(roll.lookback==252)]
        e=rc[rc.route.eq(k)]
        axs[0].plot(pd.to_datetime(z.date),100.*z.rolling_total,label=k,color=c,lw=1.)
        axs[1].plot(pd.to_datetime(f.date),100.*f.w_SPY,color=c,lw=.9)
        axs[2].plot(pd.to_datetime(e.date),100.*e.risk_share_SPY,color=c,lw=.9)
    for ax,label in zip(axs,('Trailing 12m return (%)','Actual SPY capital (%)','Actual SPY Euler risk share (%)'),strict=True):
        ax.set_ylabel(label)
        ax.grid(axis='y',alpha=.2)
    axs[0].legend(frameon=False,ncols=5)
    exposure=chart(fig,'滚动收益、股票资金权重和股票风险贡献','底层各资产目标风险预算固定。随估计矩阵、约束、价格和战术信号变化，实际资金权重与风险贡献会变化。')
    annual=t.attrs.get('annual')
    z=annual.pivot(index='route',columns='window',values='return_total').reindex(rr.MAIN)
    fig,ax=plt.subplots(figsize=(11,3.1),layout='constrained')
    v=100.*z.to_numpy()
    im=ax.imshow(v,aspect='auto',cmap='RdBu',vmin=-max(abs(v.ravel())),vmax=max(abs(v.ravel())))
    ax.set_xticks(range(z.shape[1]),z.columns,rotation=45,ha='right',fontsize=8)
    ax.set_yticks(range(len(z)),z.index)
    fig.colorbar(im,ax=ax,label='Calendar-year net return (%)',fraction=.03)
    heat=chart(fig,'年度净收益热力图','首末年份使用实际有效日期。完整年度数字及36个月滚动统计见结构化表。')
    return pnl,frontier,exposure,heat


def render(out):
    read=lambda n:pd.read_csv(out/(n+'.csv'))
    b=rr.read_json(out/'baseline_reproduction.json')
    proof=rr.read_json(out/'candidate_verdicts.json')
    value=proof['verdicts']
    verdicts=proof['main_candidate']
    known=rr.read_json(out/'protocol.json')
    labels={k:v['label'] for k,v in known['variants'].items()}
    labels.update(SPY='标普500买入持有',STATIC='固定经典全天候',ERC='纯动态风险平价',TREND='静态底仓和原趋势增强')
    f=read('backtest_comparison')
    h=f[(f.bps==10)&f.tier.eq('Raw')&f['mode'].eq('regular')&f.route.isin(labels)]
    x=h[h.window.eq('全期')&h.scope.eq('original')].copy()
    x.attrs['annual']=h[h.scope.eq('original')&h.window.astype(str).str.isnumeric()]
    equal=h[h.window.eq('全期')&h.scope.eq('BIL_equal')].set_index('route')
    ex=f[(f.bps==10)&f.tier.eq('ExAnte8')&f['mode'].eq('regular')&f.scope.eq('original')&
         f.window.eq('全期')&f.route.isin(rr.MAIN)]
    nav=pd.read_csv(out/'daily_nav_and_holdings.csv.gz')
    nav=nav[(nav.bps==10)&nav.tier.eq('Raw')&nav['mode'].eq('regular')&nav.route.isin(COLORS)]
    roll=pd.read_csv(out/'rolling_metrics.csv.gz')
    cc=pd.read_csv(out/'daily_euler_contributions.csv.gz')
    risk=read('risk_forecast_calibration')
    contributions=read('return_attribution')
    ablation=read('covariance_ablation')
    comparison=read('same_return_diagnostics')
    diversified=read('diversification_and_concentration')
    pnl,front,exps,heat=plots(nav,x,roll,cc)
    conclusion=('记录晋级建议 '+verdicts+'，独立评审待授权。' if verdicts else
                '冻结基线保留，正式晋级候选为空。')
    lines=['# RR-2A 执行裁决','',conclusion,'',
      '一级为历史风险配置筛选，二级为实质性策略增强，三级为同时超过SPY与满足回撤约束。历史全窗已在前序研究使用。','']
    for k,r in value.items():
        checks={'positive':'等波动收益方向','cost20':'20bp方向','delays':'两类延迟','two_historical_folds':'至少两个历史分段',
          'remove_top_year_and_event':'贡献剔除','neighbor':'单一参数邻域','matched_static':'同暴露静态强控'}
        miss='、'.join(checks[n] for n,y in r['checks'].items() if not y) or '点估计条件齐备'
        lines.extend([f'## {labels[k]} · {k}','',
          f'一级 {r["level_1"]}，二级 {"通过" if r["level_2"] else "未通过"}，三级 {"通过" if r["level_3"] else "未通过"}。',
          f'原始收益差 {pp(r["original_delta"])} 个百分点，等波动收益差 {pp(r["equal_risk_delta"])} 个百分点。筛选明细 {miss}。',''])
    md(out/'candidate_verdicts.md','\n'.join(lines))
    md(out/'methodology_and_reproduction.md',f"""# RR-2A 口径与复现

预注册提交 {rr.PREREG}。前版固定证据 {rr.PIN}。五个策略只替换底仓的风险估计，ERC原风险预算保持25%/15%/10%/25%/25%。原动量、金债转移、RV10、商品保护和原资本上限分别沿用。

协方差风险方差贡献为wᵢ(Σw)ᵢ，波动贡献再除组合波动，风险占比再除组合波动。A3用资产短缺二阶矩；报告为短缺度量与当期标准波动分别列示。未来21日为固定权重风险检验，右端未成熟保留空值。相关性使用63日SPY与国债60/40；条件日统计不拼接净值。

交易成本以风险资产单边成交额及相应BIL变动计算，日净值复利。事后等波动与等收益仅通过BIL向下降风险，残差见表。事前8%使用当时可见252日实现波动、月末缩放、重新成交并计费。固定现金控制同时保留全历史暴露匹配和2015年以前校准的静态验证。

历史为按时间顺序运行的复验。没有完整未见的历史留出。后续前瞻验证须先冻结策略和阈值，再以真实月份记账，禁止补录或重试冻结决策。

解压独立复现包，Python 3.11 安装包内依赖清单。仓库根目录运行以下命令。

    python -m tools.market.all_weather_rr2a
    python -m tools.market.all_weather_rr2a --phase report
    python -m tools.market.all_weather_rr2a_verify
""")
    items=[]
    def section(key,title,body):
        items.append((key,title,f'<section id="{key}"><h2>{title}</h2>{body}</section>'))
    section('base','冻结基线与替换机制',
      f'<p>单边10bp基线年化 {pct(b["primary"]["cagr"])}，最大回撤 {pct(b["primary"]["max_drawdown"])}。同期扣费SPY年化 {pct(b["same_scope_SPY_CAGR"])}。每个方案只替换风险协方差，收益信号和总仓位策略共用原定义。</p>'+
      table(('方案','风险估计'),[(k,v) for k,v in labels.items() if k in rr.MAIN]))
    section('results','可执行回测与收益风险前沿',table(('方案','CAGR','回撤','波动率','Sharpe','Calmar','日ES95','等波动CAGR','等波动回撤'),
      [(labels[a.route],pct(a.cagr),pct(a.max_drawdown),pct(a.volatility),f'{a.sharpe:.3f}',f'{a.calmar:.3f}',pct(a.daily_es95),
        pct(equal.loc[a.route,'cagr']),pct(equal.loc[a.route,'max_drawdown'])) for a in x.itertuples()])+pnl+front+heat)
    echo=comparison[(comparison.bps==10)&comparison.route.isin(rr.MAIN)]
    section('risk','风险预测、配平及配置',
      table(('风险估计','度量','前21日风险校准RMSE','平均QLIKE'),[
          (a.route,a.measure,pct(a.error_RMSE),f'{a.mean_QLIKE:.3f}') for a in risk[
             risk.weighting.eq('frozen_A0_closed_holdings')&risk['sample'].eq('nonoverlap21')].itertuples()])
      +table(('事前8%上限','CAGR','实际波动','最大回撤'),[(a.route,pct(a.cagr),pct(a.volatility),pct(a.max_drawdown)) for a in ex.itertuples()])
      +table(('同收益对照','目标基准','可达','配平后回撤','配平后ES95'),[
       (a.route,a.benchmark,'可达' if a.reachable_without_leverage else '不可达',pct(a.MDD),pct(a.ES95)) for a in echo.itertuples()])
      +exps)
    section('attribute','资产损益、费用与模块交互',
      '<p>以下分解将每日账户实际损益通过复利链精确连接到全期累计收益差，单位为百分点。核心协方差消融和战术交互采用另一组配对，对应可加总对数财富口径。</p>'
      +table(('方案',*rr.ASSETS,'费用','累计净差','残差'),[(a.route,*(pp(getattr(a,k)) for k in rr.ASSETS),
        pp(a.trade_cost),pp(a.compounded_total_difference),pp(a.remaining_residual)) for a in contributions[contributions.window.eq('全期')].itertuples()])
      +table(('方案','纯ERC协方差差（对数百分点）','战术交互（对数百分点）','平均股票资金差（百分点）'),[
       (a.route,pp(a.pure_covariance_log_delta_without_tactics),pp(a.tactical_interaction_log_delta),pp(a.mean_SPY_weight_delta)) for a in ablation.itertuples()])
      +table(('方案','普通协方差方差','各腿对角方差','资产间非对角方差','分散化比率'),[
       (a.route,f'{a.portfolio_variance:.5f}',f'{a.diagonal_variance:.5f}',f'{a.off_diagonal_variance:+.5f}',
        f'{a.diversification_ratio:.3f}') for a in diversified.itertuples()]))
    best=max(value,key=lambda k:value[k]['equal_risk_delta'])
    stats=value[best]
    highlights=f'<p>{labels[best]} 的等波动年化增量点估计居首，为 {pp(stats["equal_risk_delta"])} 个百分点。实际持仓、固定风险配平、战术交互及两种协方差误差指标同时呈列。候选裁决按预注册强基准及多重检验门槛。</p>'
    section('verdict','费用、邻域与裁决',
      table(('方案','10bp等波动增量（百分点）','四候选族95%区间（百分点）','20bp原始年化','邻域增量（百分点）','一级','二级','三级'),[
       (k,pp(v['equal_risk_delta']),'至'.join(pp(u) for u in v['adjusted_family_interval']),pct(v['actual_CAGR_at_20bp']),
        pp(v['point_neighbor_delta']),v['level_1'],'通过' if v['level_2'] else '未通过','通过' if v['level_3'] else '未通过') for k,v in value.items()])
      +highlights+f'<p><strong>{escape(conclusion)}</strong> 全部历史为已见历史。固定时钟延迟、独立区块、压力分期、同暴露静态与单一邻域均在证据索引。</p><p><a href="evidence_index.md">证据索引与复现</a></p>')
    body=''.join(z for _,_,z in items)
    navs=''.join(f'<a href="#{k}">{v}</a>' for k,v,_ in items)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>RR-2A 风险估计的独立价值</title><style>{CSS}</style>
<body><header><h1>更好的风险估计能改善配置吗？</h1><p>QuantSaaS · AW-RR@1.2.0 · RR-2A</p>
<p>{escape(conclusion)}</p></header><main><nav>{navs}</nav>{body}</main></body></html>''',encoding='utf8',newline='\n')


def seal(out):
    names=[n.name for n in sorted(out.iterdir()) if n.is_file() and n.name not in ('manifest.sha256.json','evidence_index.md')]
    md(out/'evidence_index.md','\n'.join(['# AW-RR@1.2.0 · RR-2A 证据索引','',
       f'[冻结预注册]({REPO}/commit/{rr.PREREG}) · [前版RR-0/RR-1]({REPO}/commit/{rr.PIN})',
       '','独立复现请下载 reproduce-rr2a.zip。详细命令见 methodology_and_reproduction.md。','',
       '## 工件','',*[f'- [{k}]({k})' for k in names],'- [SHA256校验](manifest.sha256.json)','',
       '## 源码','',*[f'- [{k}](../../../../tools/market/{k})' for k in CODE]]))
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in [*names,'evidence_index.md']},
       sources={f'tools/market/{k}':sha(rr.ROOT/'tools/market'/k) for k in CODE}))
