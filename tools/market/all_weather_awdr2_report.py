"""Chinese report and independent ledger read-back checks for DR-2."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_awdr2 import CONTROLS,MODELS,COL
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

SOURCES=('all_weather_awdr2.py','all_weather_awdr2_report.py')
PACKAGE='reproduce-awdr-dr2.zip'
PLANNING='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1bf2f2-1f44-83e8-ba44-d601172efd19'


def pct(x,places=2):
    return f'{100*x:.{places}f}%'


def pp(x):
    return f'{100*x:+.3f}'


def summary_index(out):
    names=sorted(p.name for p in out.iterdir() if p.is_file() and p.name not in (PACKAGE,'manifest.sha256.json','evidence_index.md'))
    md(out/'evidence_index.md','\n'.join([
        '# AW-DR DR-2 Evidence Index','','研究协议 1.0.1，母本 RB40，唯一确认性主检验 DOWN10。',
        '',f'[当前 Planning]({PLANNING}) · [离线复现包]({PACKAGE}) · [SHA-256 清单](manifest.sha256.json)',
        '', '解压后安装 requirements-dr2.txt，从包根目录运行 `python -m tools.market.all_weather_awdr2`。',
        '',*(f'- [{n}]({n})' for n in names),'','## 源码','',
        *(f'- [{n}](../../../../tools/market/{n})' for n in SOURCES)]))
    if (out/PACKAGE).is_file():names.append(PACKAGE)
    names.append('evidence_index.md')
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in names},
          sources={f'tools/market/{n}':sha(dr.ROOT/'tools/market'/n) for n in SOURCES}))


def readback(out,score,ledger):
    full=score[score.window.eq('全期')&score.bps.eq(10)].set_index(['route','mode'])
    max_err=0.
    count=0
    for b in (5,10,20):
        source=ledger if b==10 else pd.read_csv(out/f'daily_nav_holdings_{b}bp.csv.gz')
        by=score[score.window.eq('全期')&score.bps.eq(b)].set_index(['route','mode'])
        for key,values in source.groupby(['route','mode']):
            f=by.loc[key]
            p=values.nav.to_numpy()
            d=(pd.Timestamp(values.date.iloc[-1])-pd.Timestamp(values.date.iloc[0])).days+1
            expected=[(p[-1]/1e5)**(365.2425/d)-1.,(1-p/np.maximum.accumulate(np.r_[1e5,p])[1:]).max(),values.cost.sum()]
            err=float(np.max(abs(np.array(expected)-np.array([f.cagr,f.max_drawdown,f.fees]))))
            assert err<4e-9 and len(values)==4654
            assert float((values[COL].sum(axis=1)-1.).abs().max())<3e-12
            max_err=max(err,max_err)
            count+=1
    assert len(full)>0
    js(out/'independent_recheck.json',dict(status='PASS',full_ledger_checks=count,maximum_readback_error=max_err))


def render(out,res):
    score=pd.read_csv(out/'strategy_comparison.csv')
    led=pd.read_csv(out/'daily_nav_holdings_10bp.csv.gz')
    readback(out,score,led)
    impact=pd.read_csv(out/'protection_event_attribution.csv')
    boot=pd.read_csv(out/'bootstrap.csv')
    matches=pd.read_csv(out/'static_matching.csv')
    s=score.query('bps==10 and mode=="regular" and window=="全期"').set_index('route')
    z=res['main']
    c=res['stage_candidate']
    t=impact[impact.route.eq('DOWN10')]
    tr=t[t.complete]
    txt=('DOWN10 通过历史阶段门槛，仍待正式裁决。' if c else 'DOWN10 未通过历史阶段验收。')
    fig,ax=plt.subplots(2,1,figsize=(10.8,5.4),layout='constrained',sharex=True)
    for k in (*CONTROLS[:1],'A6','RB40','TV10','DOWN10','DOWN10-STATIC-VOL'):
        a=led[led.route.eq(k)&led['mode'].eq('regular')]
        nav=a.nav.to_numpy()
        ax[0].plot(pd.to_datetime(a.date),nav/1e5,label=k,lw=1.)
        ax[1].plot(pd.to_datetime(a.date),100*(1-nav/np.maximum.accumulate(np.r_[1e5,nav])[1:]),lw=1.)
    ax[0].set_yscale('log')
    ax[0].set_ylabel('NAV / initial capital')
    ax[1].set_ylabel('Drawdown (%)')
    ax[1].axhline(dr.DD*100,ls='--',color='#ab6150',lw=.8)
    ax[0].legend(ncols=3,frameon=False)
    for a in ax:a.grid(alpha=.18)
    wealth=chart(fig,'净值和回撤','10bp 主成本，样本为已见历史。')
    fig,ax=plt.subplots(figsize=(9.6,3.9),layout='constrained')
    for i,k in enumerate((*CONTROLS,*MODELS,'DOWN10-STATIC-VOL')):
        a=s.loc[k]
        ax.scatter(a.max_drawdown*100,a.cagr*100,s=24,color='#26658d')
        ax.annotate(k,(a.max_drawdown*100,a.cagr*100),fontsize=7,xytext=(3,(i%5-2)*4),textcoords='offset points')
    ax.axvline(dr.DD*100,ls='--',color='#a36a65',lw=1.)
    ax.set(xlabel='Maximum drawdown (%)',ylabel='Net CAGR (%)')
    ax.grid(alpha=.18)
    frontier=chart(fig,'收益回撤前沿','主检验、探索性对照及冻结参照均可在 CSV 核验。')
    rows=[]
    def section(k,title,body):rows.append((k,title,f'<section id="{k}"><h2>{title}</h2>{body}</section>'))
    section('performance','组合收益与风险',
      f'<p>{txt} 相对 RB40 年化变化 {pp(z["DOWN10"]["cagr"]-z["RB40"]["cagr"])} 个百分点，'
      f'相对 A0 为 {pp(z["DOWN10"]["cagr"]-z["A0"]["cagr"])}。相对 TV10 为 {pp(z["DOWN10"]["cagr"]-z["TV10"]["cagr"])}。</p>'+wealth+frontier+
      table(('方案','年化','最大回撤','波动率','日ES95','Beta','股仓','BIL','交易费用'),
       [(k,pct(s.loc[k,'cagr']),pct(s.loc[k,'max_drawdown']),pct(s.loc[k,'volatility']),pct(s.loc[k,'daily_es95'],3),
         f'{s.loc[k,"spy_beta"]:.3f}',pct(s.loc[k,'stock_weight']),pct(s.loc[k,'BIL']),f'{s.loc[k,"fees"]:,.0f}')
        for k in (*CONTROLS,*MODELS)]))
    fixed=z['DOWN10-RB40-FIXED-SCALE']
    names='、'.join(res['new_historical_frontier_points']) or '无'
    section('diagnostics','择时与平均风险仓位',
       f'<p>匹配对照只按敞口拟合，并披露实际残差。保留 RB40 配置路径、固定降至同平均 BIL 的对照年化为 {pct(fixed["cagr"])}，'
       f'回撤为 {pct(fixed["max_drawdown"])}。历史前沿新增点为 {names}，仍按原确认性方案选择规则裁决。</p>'+
       table(('DOWN10 对照','匹配指标','目标','实测','残差','年化','回撤','日ES95','63日区块CAGR差区间'),
        [(x.control,x.metric,f'{x.actual_target:.5f}',f'{x.actual_match:.5f}',f'{x.residual:+.5f}',
          pct(s.loc[x.control,'cagr']),pct(s.loc[x.control,'max_drawdown']),pct(s.loc[x.control,'daily_es95'],3),
          ' 至 '.join(pp(v) for v in y[['ci_low','ci_high']].to_numpy()) if len(y) else '同总仓位配平')
         for x in matches[matches.variant.eq('DOWN10')].itertuples()
         for y in [boot[boot.reference.eq(x.control)&boot.block.eq(63)&boot.measure.eq('cagr_delta')].squeeze(axis=0)]]))
    sums=res['event_sums']
    section('events','避险、反弹和恢复',
       f'<p>DOWN10 有 {len(tr)} 个完整非重叠事件，并有 {len(t)-len(tr)} 个截尾事件。'
       f'完整窗口归因中，损失避免 {pp(sums["avoided_downside"])} 个百分点，错过上涨 {pp(sums["missed_upside"])}，'
       f'扣入费用及 BIL 后事件净贡献 {pp(sums["event_net_gap"])}。这里对独立事件贡献求和，各事件使用自身期初资金尺度。</p>'+
       table(('事件分类','数量'),[(name,int(tr[column].sum())) for name,column in
         [('成功避险','success'),('错误减仓','wrong_cut'),('低位减仓','low_entry'),('错过快速反弹','fast_rebound'),('长期低仓位','long_cut')]])+
       table(('信号日','减仓开盘','恢复开盘','天数','触发前母本','信号后隔夜','避免损失','错过上涨','增量费用','BIL增量','事件净贡献','恢复后母本','恢复后方案'),
        [(x.signal_date,x.start_open,x.restore_open if pd.notna(x.restore_open) else '截尾',x.days,pp(x.pre_signal_parent_return),
          pp(x.signal_to_open_parent_return),pp(x.avoided_downside),pp(x.missed_upside),pp(x.cost_increment),
          pp(x.BIL_carry_increment),pp(x.event_net_gap),pp(x.post_parent_return),pp(x.post_variant_return)) for x in t.itertuples()]))
    section('validation','成本、延迟和候选裁决',
       table(('成本 bp','成交方式','净年化','回撤','ES95'),[(x.bps,x.mode,pct(x.cagr),pct(x.max_drawdown),pct(x.daily_es95,3))
        for x in score.query('route=="DOWN10" and window=="全期"').itertuples()])+
       table(('验收条件','结果'),[(k,'通过' if v else '未通过') for k,v in res['gates'].items()])+
       '<p>分段、逐年、邻域与两类延迟使用同一冻结规则。21/63/126 日配对自助法区间及贡献剔除均附表。'
       'DR-4 研究价值需结合本轮事件证据由 Planning 独立裁决。</p>')
    nav=''.join(f'<a href="#{k}">{title}</a>' for k,title,_ in rows)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AW-DR DR-2 下行风险管理</title><style>{CSS}</style><body>
<header><h1>下行风险管理能否守住收益？</h1><p>QuantSaaS AW-DR@1.0.0 · DR-2</p><p>{txt}</p></header>
<main><nav>{nav}</nav>{''.join(x[2] for x in rows)}<p><a href="evidence_index.md">证据索引</a></p></main></body></html>
''',encoding='utf8',newline='\n')
    md(out/'failure_evidence.md','\n'.join(['# AW-DR DR-2 历史裁决','',txt,'',
        f'DOWN10 年化 {pct(z["DOWN10"]["cagr"])}，最大回撤 {pct(z["DOWN10"]["max_drawdown"])}，日 ES95 {pct(z["DOWN10"]["daily_es95"],4)}。',
        '',*(f'- {k} · {"通过" if v else "未通过"}' for k,v in res['gates'].items()),
        '',f'完整保护事件 {len(tr)}。阶段候选 {c or "null"}，终局候选 {res["final_candidate"] or "null"}。']))
    summary_index(out)
