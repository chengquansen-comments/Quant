"""Chinese DR-4 evidence report and AW-RR mapping."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from tools.market import all_weather_awdr as dr
from tools.market.all_weather_awdr4 import BASE,BOOK_COL,MATCHES,MODELS
from tools.market.all_weather_stage1r import csv,js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

SOURCES=('all_weather_awdr4.py','all_weather_awdr4_analysis.py','all_weather_awdr4_report.py')
PACKAGE='reproduce-awdr-dr4.zip'
REPO='https://github.com/chengquansen-comments/Quant/blob/'
HUB='d00d272ef87db35596a2d5b0ca11ff96bd354fe5'
CHAIN='research_hub/projects/ai-all-weather/chains'
PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1bf2f2-1f44-83e8-ba44-d601172efd19'
RR='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1bf5cb-19cc-83ec-9606-464d5282420b'


def pct(v,n=2):return f'{100*v:.{n}f}%'
def pp(v):return f'{100*v:+.3f}'


def docs(out,v):
    d=v['main']['DEF-COND']
    c=v['main']['CASH-LEGS']
    rows=[
      ('M1 收益评价','defense_value_matrix.csv','探索性证据','逐腿持有收益和正负股票状态下的贡献。','同一段历史难区分结构性风险溢价。','独立窗口验证点时风险溢价。'),
      ('M2 风险评价','monthly_information.csv / information_diagnostics.csv','探索性证据','条件相关、普通相关、波动、Euler与边际风险。','相对普通相关和波动的独立增量为 NOT_IDENTIFIED。','预设控制项，独立验证信息增量。'),
      ('M3 相对风险预算','matching_residuals.csv / attribution_matrix.csv','尚不可识别',
       f'主方案相对同现金固定逐腿年化差 {pp(d["cagr"]-c["cagr"])} 个百分点。','本轮削减额进入BIL，总风险预算随之变化。','获准后采用同整体预算测试资产间接力。'),
      ('M4 权重求解','executions.csv.gz / daily_nav_holdings_10bp.csv.gz','已确认','股票月末指令目标等于母本，防御调整日股票股数保持。','验证范围为冻结指令和资金约束。','另验等风险重求解残差、集中度和交易代价。'),
      ('M5 整体风险预算','DR-2 正式裁决及逐日账本','失败证据','DOWN10改善回撤点估计，确认性收益检验失败。','两层预算的交互为 NOT_IDENTIFIED。','按独立授权做整体预算消融。')]
    fields=('module','aw_dr_evidence','classification','support_or_refutation','limits','next_hypothesis')
    csv(out/'aw_rr_evidence_mapping.csv',[dict(zip(fields,x,strict=True)) for x in rows])
    dep=[
       ('AW-RR','RR-2A RESULT_READY','证据只读。M1至M5总体规划及RR-2B以后派发属于AW-RR。',
        f'{REPO}{HUB}/{CHAIN}/all-weather-return-risk-allocation/rr-2a-status.json'),
       ('AW-X','X2 RESULT_READY，待人工评审','复用冻结七资产与输入。',
        f'{REPO}{HUB}/{CHAIN}/all-weather-excess-return/status.json'),
       ('AW-ER','Hub快照缺少单独正式状态','已有规划保留在对应对话。',''),
       ('AW-DR','DR-2 ACCEPTED并授权DR-4','DR-2为整体收缩，DR-4为防御腿和BIL。',f'{REPO}{HUB}/{CHAIN}/all-weather-drawdown-constrained-return/status.json')]
    csv(out/'research_dependency.csv',[dict(chain=k,status=s,reuse=h,source=r) for k,s,h,r in dep])
    md(out/'research_dependency.md','\n'.join(['# 研究链去重及依赖','',f'运行前检查 Hub {HUB}。',
         '',*(f'- {k} · {s}。{h}'+(f' [正式状态]({r})' if r else '') for k,s,h,r in dep),
         '',f'[AW-RR 总体规划]({RR}) · [AW-DR Planning]({PLAN})']))
    md(out/'mechanism_identification.md','\n'.join(['# DR-4 机制识别','',
         '1. 条件相关性通过预先生成的触发及保留组，描述下期股票下跌日的防御收益和实现条件相关。结果见 information_diagnostics.csv。',
         '2. 相对普通相关性和波动率的独立增量为 NOT_IDENTIFIED。日数据使用相同市场面板，附表秩相关仅作描述。',
         '3. 边际风险贡献的独立增量为 NOT_IDENTIFIED。DEF-EULER 的整体策略业绩为探索性证据。',
         '4. 分防御腿的持有收益、Euler、边际贡献及压力状态损益已测。风险接力的可交易效率为 NOT_IDENTIFIED。',
         f'5. DEF-COND 对 RB40 年化差为 {pp(v["delta_cagr_vs_rb40"])} 个百分点，对同现金逐腿对照为 {pp(d["cagr"]-c["cagr"])}。'
         '财富桥分别列出预期防御撤出、现金、股票、漂移、执行及费用。历史匹配残差保留。相对预算重分配的因果收益为 NOT_IDENTIFIED。']))
    md(out/'reallocation_protocol_draft.md','''# 风险预算再分配协议草案

| 组别 | 机制 | 评价对比 |
| ---- | ---- | ---- |
| A | 固定 RB40 路径 | 资产选择和风险规模基准 |
| B | DEF-COND 削减防御腿并转 BIL | 对 A 衡量现金替代和保护成本 |
| C | 减少失效资产的相对 Euler 风险预算，按原比例分给满足冻结资格的资产 | 对 A、B 衡量再分配价值 |
| D | 在 C 上独立应用事先核准的 M5 系数 | 对 C 衡量整体风险预算的条件增量 |

固定七资产、相同母本、样本和时钟，下一常规开盘计 5/10/20bp 和两类延迟。C 使用决定时点可见的同一收缩协方差，使事前波动率等于未缩减的 RB40 目标波动率。保留原资产上限、非负权重、无杠杆及资金守恒。使用正式批准的 AW-RR 权重求解程序，披露风险、预算、集中度和执行残差。无法精确满足风险预算或缺少合格承接资产时保留母本并记录事件。

D 的整体预算系数须独立验证并在结果前冻结。四组可识别 D 对 C 的条件增量；两层风险管理的完整交互还需要原相对预算加同一 M5 的独立证据。保留同波动、同平均现金、同股票敞口对照及全部匹配残差。冻结21/63/126日配对区块与多重校正，至少八个完整事件后方作重复性判断。C 属于 RR-2B/RR-2C 研究范围，D 涉及 RR-2D。C、D 为设计建议，正式派发待相应 Planning 裁决。
''')
    return rows,dep


def index(out):
    names=sorted(p.name for p in out.iterdir() if p.is_file() and p.name not in (PACKAGE,'manifest.sha256.json','evidence_index.md'))
    md(out/'evidence_index.md','\n'.join(['# AW-DR DR-4 Evidence Index','',
      '研究协议 1.0.2。母本 RB40，正式 A0，唯一主检验 DEF-COND。','',
      f'[AW-DR Planning]({PLAN}) · [独立离线复现包]({PACKAGE}) · [SHA-256 清单](manifest.sha256.json)',
      '', '解压后安装 requirements-dr4.txt，在包根目录运行 python -m tools.market.all_weather_awdr4 。',
      '',*(f'- [{n}]({n})' for n in names),'','## 源码','',*(f'- [{n}](../../../../tools/market/{n})' for n in SOURCES)]))
    names.append('evidence_index.md')
    if (out/PACKAGE).is_file():names.append(PACKAGE)
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in names},
       sources={f'tools/market/{n}':sha(dr.ROOT/'tools/market'/n) for n in SOURCES}))


def check(out,score):
    worst=0.
    count=0
    for b in (5,10,20):
        x=pd.read_csv(out/f'daily_nav_holdings_{b}bp.csv.gz')
        ref=score[(score.bps==b)&score.window.eq('全期')].set_index(['route','mode'])
        for k,f in x.groupby(['route','mode']):
            r=ref.loc[k]
            nav=f.nav.to_numpy()
            age=(pd.Timestamp(f.date.iloc[-1])-pd.Timestamp(f.date.iloc[0])).days+1
            actual=[(nav[-1]/1e5)**(365.2425/age)-1.,
                    (1.-nav/np.maximum.accumulate(np.r_[1e5,nav])[1:]).max(),f.cost.sum()]
            e=float(np.max(np.abs(np.array(actual)-np.array([r.cagr,r.max_drawdown,r.fees]))))
            assert e<4e-9 and len(f)==4654 and (f[BOOK_COL].sum(axis=1)-1.).abs().max()<3e-12
            worst=max(worst,e)
            count+=1
    assert count==144
    js(out/'independent_recheck.json',dict(status='PASS',ledger_paths=count,max_readback_error=worst))


def render(out,v):
    read=lambda n:pd.read_csv(out/n)
    f=read('strategy_comparison.csv')
    a=read('attribution_matrix.csv')
    fit=read('matching_residuals.csv')
    info=read('information_diagnostics.csv')
    asset=read('defense_value_matrix.csv')
    conf=read('bootstrap.csv')
    mapping,dependencies=docs(out,v)
    check(out,f)
    s=f.query('bps==10 and mode=="regular" and window=="全期"').set_index('route')
    d=s.loc['DEF-COND']
    names=(*BASE,*MODELS,*MATCHES)
    fig,ax=plt.subplots(figsize=(8.7,4.4),layout='constrained')
    for i,k in enumerate(names):
        z=s.loc[k]
        ax.scatter(z.max_drawdown*100,z.cagr*100,color='#28658a' if k in MODELS else '#8196a3',s=26)
        ax.annotate(k,(z.max_drawdown*100,z.cagr*100),fontsize=7,xytext=(3,4*((i%5)-2)),textcoords='offset points')
    ax.axvline(dr.DD*100,color='#aa5454',ls='--')
    ax.axhline(s.loc['SPY','cagr']*100,color='#5e6373',ls='--')
    ax.set(xlabel='Maximum drawdown (%)',ylabel='Net CAGR (%)')
    ax.grid(alpha=.2)
    front=chart(fig,'历史收益和回撤前沿','10bp，同一冻结窗口。')
    cap=v['stage_candidate'] or '空'
    final=v['final_candidate'] or '空'
    headline=f'唯一主检验 DEF-COND 净年化 {pct(d.cagr)}，最大回撤 {pct(d.max_drawdown)}，距冻结 SPY {v["remaining_spy_gap"]*100:.2f} 个百分点。阶段候选 {cap}，终局候选 {final}。'
    pages=[]
    def sec(k,t,b):pages.append((k,t,f'<section id="{k}"><h2>{t}</h2>{b}</section>'))
    sec('frontier','净收益、回撤与资金敞口',f'<p>{headline}</p>'+front+
       table(('方案','净年化','最大回撤','日ES95','Calmar','实际股仓','BIL','交易费用'),
         [(k,pct(s.loc[k,'cagr']),pct(s.loc[k,'max_drawdown']),pct(s.loc[k,'daily_es95'],3),f'{s.loc[k,"calmar"]:.3f}',
           pct(s.loc[k,'stock_weight']),pct(s.loc[k,'BIL']),f'{s.loc[k,"fees"]:,.0f}') for k in names]))
    sec('defense','防御资产的三种价值',
        table(('配置','状态','资产','独立年化','相对BIL年化差','Sharpe','独立日ES95','实际权重','Euler份额','日边际波动','日条件资产收益','日组合贡献'),
          [(x.route,x.state,x.asset,pct(x.standalone_full_cagr),pp(x.standalone_cagr_gap_vs_bil),f'{x.standalone_sharpe:.3f}',
            pct(x.standalone_daily_es95,3),pct(x.mean_weight),pct(x.mean_euler_fraction),
            pct(x.mean_marginal_daily_vol,4),pct(x.conditional_mean_asset_return,4),pct(x.mean_realized_daily_portfolio_contribution,4))
           for x in asset[asset.route.isin(('RB40','DEF-COND'))&asset.state.isin(('full','equity_down','equity_and_treasuries_down'))].itertuples()])+
        table(('资产','信号','月份','下期股跌日资产收益','下期实现条件相关','正相关比例'),[
           (r.asset,r.group,r.valid_months,pct(r.next_month_equity_down_mean_return,4),f'{r.next_month_cond_corr:.4f}',pct(r.trigger_precision))
           for r in info.itertuples()]))
    sec('attribution','现金效应和防御配置归因',
       '<p>历史对照仅按已实现敞口匹配。逐日收益差按复利链接。错失反弹为备忘列。</p>'+
       table(('对照','指标','目标','实测','残差'),[(x.route,x.metric,f'{x.target:.6f}',f'{x.realized:.6f}',f'{x.residual:+.6f}') for x in fit.itertuples()])+
       table(('对照','期末财富差','股票与漂移','撤出防御','现金替代','其他权重漂移','执行差','费用','反弹备忘'),
         [(x.reference,pp(x.wealth_delta),pp(x.stock_weight_and_drift),pp(x.intended_defense_removed),
           pp(x.intended_cash_from_defense),pp(x.other_weights_and_drift),pp(x.execution_overnight_reserve_bridge),pp(x.fees),
           pp(x.lost_defensive_rebounds_memo)) for x in a[a.window.eq('全期')].itertuples()]))
    sec('stats','主检验与稳健性',
        f'<p>完整非重叠事件 {v["complete_events"]} 个，净贡献为正 {v["positive_complete_events"]} 个。年度评估沿用每一时点冻结规则，历史已见。</p>'+
        table(('门槛','结果'),[(k,'通过' if z else '未通过') for k,z in v['gates'].items()])+
        table(('对照','块长','指标','名义区间','家族校正区间'),[(x.reference,x.block,x.metric,
          pp(x.nominal_low)+' 至 '+pp(x.nominal_high),pp(x.familywise_low)+' 至 '+pp(x.familywise_high))
          for x in conf[conf.block.eq(63)].itertuples()]))
    sec('mapping','AW-RR 证据映射',
      table(('模块','工件','证据级别','证据','限制','后续假设'),mapping)+
      table(('研究链','正式状态','去重'),[(k,state,use) for k,state,use,_ in dependencies])+
      '<p><a href="reallocation_protocol_draft.md">风险预算再分配 A–D 协议草案</a> · <a href="evidence_index.md">固定证据索引</a></p>')
    nav=''.join(f'<a href="#{k}">{title}</a>' for k,title,_ in pages)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS AW-DR DR-4 防御资产效率</title><style>{CSS}</style>
<body><header><h1>防御资产配置效率</h1><p>QuantSaaS · AW-DR@1.0.0 · DR-4</p><p>{headline}</p></header>
<main><nav>{nav}</nav>{''.join(x[2] for x in pages)}</main></body></html>
''',encoding='utf8',newline='\n')
    md(out/'failure_evidence.md','\n'.join(['# DR-4 研究裁决','',headline,'',
       *(f'- {k} · {"通过" if z else "未通过"}' for k,z in v['gates'].items()),
       '',*(f'- {k} · {ver}' for k,ver in json.loads((out/'protocol.json').read_text('utf8'))['variants'].items())]))
    index(out)
