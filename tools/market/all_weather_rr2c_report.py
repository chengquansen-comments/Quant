"""Chinese RR-2C report, self-contained HTML and audit tables."""
import base64
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_dest1_analysis import PERIODS,STRESS
from tools.market.all_weather_rr2c import dr,save
from tools.market.all_weather_stage1r import js


def chart(d,paths,routes,f):
    fig,ax=plt.subplots(2,1,sharex=True,figsize=(10.2,5.4),layout='constrained')
    for k in dict.fromkeys(routes):
        nav=np.cumprod(1.+paths[k,10,'regular'])
        dd=100*(nav/np.maximum.accumulate(np.r_[1.,nav])[1:]-1.)
        ax[0].plot(d,nav,label=k,lw=1.2)
        ax[1].plot(d,dd,lw=1.)
    ax[0].set(ylabel='Net wealth',yscale='log')
    ax[1].set(ylabel='Drawdown (%)')
    ax[0].legend(ncol=4,frameon=False)
    for a in ax:a.grid(alpha=.18)
    def encode(fig):
        buffer=io.BytesIO()
        fig.savefig(buffer,format='png',dpi=125)
        plt.close(fig)
        return base64.b64encode(buffer.getvalue()).decode()
    nav=encode(fig)
    fig,ax=plt.subplots(figsize=(9.4,4),layout='constrained')
    for label,group in f.groupby('family'):
        ax.scatter(group.max_drawdown*100,group.cagr*100,label=label)
    ax.axvline(15.7748,ls='--',lw=.8)
    ax.axhline(11.3693,ls=':',lw=.8)
    ax.set(xlabel='Maximum drawdown (%)',ylabel='Net CAGR (%)')
    ax.legend(frameon=False);ax.grid(alpha=.15)
    return nav,encode(fig)


def report(out,comparison,paths,boot,new,best,m):
    full=comparison.query('bps==10 and mode=="regular" and window=="全期"').set_index('route')
    full['family']=['controls' if k.startswith('MATCH-') else 'existing' if k not in new else
                    'feasibility' if k.startswith('F-') else 'joint / ablation' for k in full.index]
    full['maxdd_pass']=full.max_drawdown<=.157748
    full['tail_pass']=full.daily_es95<=1.05*full.loc['A0','daily_es95']
    full['paired_equal_edge']=full.equal_pair_CAGR-full.equal_parent_CAGR
    full['gap_vs_SPY']=full.loc['SPY','cagr']-full.cagr
    full['delta_vs_A0']=full.cagr-full.loc['A0','cagr']
    eligible=full[~full.index.str.startswith('MATCH-') & ~full.index.isin(['SPY','QQQ'])]
    full['historical_nondominated']=[not ((eligible.cagr>r.cagr)&(eligible.max_drawdown<=r.max_drawdown)).any() for _,r in full.iterrows()]
    save(out/'frontier.csv',full.reset_index())
    cols=['route','family','cagr','max_drawdown','volatility','sharpe','calmar','daily_es95','paired_equal_edge','gap_vs_SPY']
    display=full.reset_index()[cols].copy()
    for col in ('cagr','max_drawdown','volatility','daily_es95','paired_equal_edge','gap_vs_SPY'):display[col]=(display[col]*100).round(4)
    display.columns=['方案','类型','净年化%','最大回撤%','波动率%','Sharpe','Calmar','日ES95%','等波动相对RB40（百分点）','距SPY（百分点）']
    controls=pd.read_csv(out/'match_residuals.csv')
    focus=full.loc[best]
    b=boot.query('block==63 and form=="equal"')
    contrasts=[]
    for label,a,compare in [('收益信息独立增量','J-RETURN','J-ANCHOR'),('风险信息独立增量','J-RISK','J-ANCHOR'),('联合相对单收益','J-MV','J-RETURN'),('联合相对单风险','J-MV','J-RISK'),('增加原趋势','J-TREND','J-MV'),('下行风险度量','J-TAIL','J-MV'),('改用Sharpe','J-SHARPE','J-MV'),('改用BL','J-BL','J-MV')]:
        if a in full.index and compare in full.index:
            r=paths[a,10,'regular'];q=paths[compare,10,'regular']
            contrasts.append(dict(test=label,route=a,reference=compare,delta_cagr=full.loc[a,'cagr']-full.loc[compare,'cagr'],
                delta_MDD=full.loc[a,'max_drawdown']-full.loc[compare,'max_drawdown'],
                paired_log_wealth_edge=np.log1p(r).sum()-np.log1p(q).sum()))
    if all(k in full.index for k in ('J-MV','J-RETURN','J-RISK','J-ANCHOR')):
        log=np.sum([sign*np.log1p(paths[k,10,'regular']).sum() for k,sign in [('J-MV',1),('J-ANCHOR',1),('J-RETURN',-1),('J-RISK',-1)]])
        contrasts.append(dict(test='收益×风险交互',paired_log_wealth_edge=log))
    contrasts=pd.DataFrame(contrasts)
    save(out/'joint_ablation.csv',contrasts)
    slices=comparison[(comparison.route.isin([best,'A0','RB40','B'])) & (comparison.bps==10)&(comparison['mode']=='regular')&
                      comparison.window.isin([*PERIODS,*STRESS])].pivot(index='window',columns='route',values='cagr')
    tests=full.loc[new,['cagr','max_drawdown','daily_es95','calmar','maxdd_pass','tail_pass','delta_vs_A0']].copy()
    tests['CAGR_pass']=tests.cagr>=full.loc['SPY','cagr']
    tests['calmar_pass']=tests.calmar>=.7207
    tests['terminal_numeric']=tests[['maxdd_pass','tail_pass','CAGR_pass','calmar_pass']].all(axis=1)
    save(out/'all_candidate_gates.csv',tests.reset_index())
    cutoff=comparison.query('window=="全期"').pivot(index=['bps','mode'],columns='route',values='cagr')
    pos_cost_delay=bool((cutoff[best]>cutoff.A0).all())
    exclusions=pd.read_csv(out/'period_influence.csv').query('form=="equal"')
    maximum=[]
    for ref,group in exclusions.groupby('reference'):
        for name,rows in [('year',group[group.window.str.fullmatch('[0-9]{4}')]),('event',group[group.window.isin(STRESS)])]:
            r=rows.loc[rows.within_log_edge.idxmax()]
            maximum.append(dict(reference=ref,category=name,removed=r.window,removed_log_edge=r.within_log_edge,
                                remaining_log_edge=r.remaining_log_edge))
    maximum=pd.DataFrame(maximum)
    save(out/'largest_contribution_removal.csv',maximum)
    pass_stats=bool((b.adjusted_low>0).all())
    raw_conditions=bool(focus.maxdd_pass and focus.tail_pass and focus.delta_vs_A0>=.01 and focus.cagr>.085168)
    robustness=bool(pass_stats and pos_cost_delay and (maximum.remaining_log_edge>0).all() and
                    (slices.loc[list(PERIODS),best]>slices.loc[list(PERIODS),'RB40']).sum()>=2)
    verdict=dict(leading_historical_route=best,raw_stage_screen=raw_conditions,historical_robustness=robustness,
        statistical_gate=pass_stats,positive_vs_A0_all_costs_delays=pos_cost_delay,
        final_numerical_routes=list(tests[tests.terminal_numeric].index),stage_evidence=best if raw_conditions and robustness else None,
        final_candidate=None,baseline='ERC100-M4375@1.2.0',main_gap_to_spy=float(focus.gap_vs_SPY),
        n_exploratory_paths=len(new),evaluated_history='seen',selection='predeclared historical risk-feasible priority')
    js(out/'verdict.json',verdict)
    body=[]
    def section(title,desc,df=None):
        body.append('<h2>'+title+'</h2><p>'+desc+'</p>')
        if df is not None:body.append('<div class="scroll">'+df.to_html(index=False,float_format=lambda x:f'{x:.5f}',border=0)+'</div>')
    overview=(f'历史筛选选中 {best}，10bp 净年化 {focus.cagr:.3%}，最大回撤 {focus.max_drawdown:.3%}，'
              f'日 ES95 {focus.daily_es95:.3%}。相对 A0 年化变化 {focus.delta_vs_A0*100:+.3f} 个百分点，'
              f'距离 SPY {focus.gap_vs_SPY*100:.3f} 个百分点。')
    section('配置结果',overview+f' 本轮 {len(new)} 条可交易探索路径，满足终局全部数值门槛 {int(tests.terminal_numeric.sum())} 条。')
    nav,frontier=chart(pd.to_datetime(m.dates[m.start:]),paths,['A0','RB40','B',best,'SPY'],full)
    body.append(f'<img alt="净值和回撤" src="data:image/png;base64,{nav}">')
    section('净收益与风险前沿','成本为单边 10bp。等波动增量按每条路径与 RB40 中较低的实现波动率，用 BIL 事后降量。历史参照包括 DR-4 现金替代、RR-2B 五个主机制和 SPY、QQQ。',display)
    body.append(f'<img alt="已见历史收益回撤前沿" src="data:image/png;base64,{frontier}">')
    for filename,title in [('feasibility_summary.csv','可行域与约束'),('oracle_comparison.csv','事后信息与理论空间')]:
        p=out/filename
        if p.exists():section(title,'完整参数、路径与限制可从证据索引下载。',pd.read_csv(p))
    section('单模块和融合的增量','增量以小数计，交互项为配对日净对数收益之和。',contrasts)
    section('匹配后的比较','单独匹配实际仓位、风险贡献、现金、Beta 和波动。静态目标在当月硬约束内执行，非零残差按实际匹配程度解释。',controls)
    section('历史稳健性','每项 10,000 次配对区块重采样。63 日为主口径，按探索路径数校正。同一历史参与了候选选择。',b)
    section('最大贡献剔除','剔除最高贡献年度或冻结压力窗口，记录剩余净对数财富差。',maximum)
    section('分段与压力窗口','列为对应片段的年化收益。短窗口的年化数字放大短期变化，逐期总回报及实际最大回撤另见比较表。',slices.reset_index())
    style='body{font:16px/1.65 system-ui,Microsoft YaHei,sans-serif;color:#183741;max-width:1140px;margin:auto;padding:30px}h1{font-size:2.3rem}h2{margin-top:40px;color:#155b52}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:5px 9px;text-align:right;white-space:nowrap;border-bottom:1px solid #d8e3e3}th{background:#edf3f3}img{width:100%;height:auto}a{color:#006e67}'
    (out/'index.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>RR-2C 收益风险联合配置</title><style>'+style+'</style><h1>收益风险联合配置与可行域</h1><p>2008-06-02 至 2026-11-30 · 已见历史 · 固定七资产</p>'+''.join(body)+'<p><a href="evidence_index.md">实验与复现索引</a></p></html>',encoding='utf8')
    lines=['# RR-2C 历史研究结论','',overview,'','| 方案与版本 | 净年化 | 回撤 | 日ES95 |','|---|---:|---:|---:|']
    for k in new:
        q=full.loc[k]
        lines.append(f'| {k}@1.0.0 | {q.cagr:.4%} | {q.max_drawdown:.4%} | {q.daily_es95:.4%} |')
    lines+=['',f'经完整研究族校正的同风险门槛通过情况为 {pass_stats}。阶段证据为 {verdict["stage_evidence"] or "空"}。',
        '','逐项失败门槛见 [各策略门槛](all_candidate_gates.csv)。所有结果来自已见历史。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
