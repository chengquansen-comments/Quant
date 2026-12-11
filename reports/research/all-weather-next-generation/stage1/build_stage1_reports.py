"""Build standalone Stage 1 package reports from frozen evidence."""
from pathlib import Path
import io,base64,json,html
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

A=Path(__file__).resolve().parent
M=A.parent/'macro-risk'
files={A:'stage1',M:'macro-risk'}
colors=['#166b54','#b77836','#556c95','#92666c','#65816d']
available={f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({'font.family':next((n for n in ('Microsoft YaHei','Noto Sans CJK SC','SimHei') if n in available),'DejaVu Sans'),
                     'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False})
CSS="""*{box-sizing:border-box}body{font:16px/1.65 'Microsoft YaHei',system-ui,sans-serif;background:#f4f7f1;color:#183831;margin:0}
header{background:#143e34;color:#eff5eb;padding:31px max(5vw,15px)}h1{margin:0;font-size:clamp(27px,4.1vw,48px)}b{font-weight:740}
header .kpi{color:#f1cb92}main{width:min(1120px,94vw);margin:24px auto}section{padding:20px clamp(12px,3vw,29px);margin-bottom:19px;background:#fff;border:1px solid #dce7dc;border-radius:8px}h2{font-size:24px;margin:.15em 0 .45em}p{max-width:970px}a{color:#075f48}figure{margin:12px 0}figure img{max-width:100%;height:auto}.note,figcaption{font-size:13px;color:#496158}.tablewrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:7px 8px;white-space:nowrap;border-bottom:1px solid #dce6dc;text-align:right}th:first-child,td:first-child{text-align:left}thead{background:#e7efe5}[hidden]{display:none!important}select{font:inherit}"""

def read(where,name):
    return pd.read_csv(where/name)

def pct(x):
    return f'{x:.2%}' if pd.notna(x) else '—'

def dec(x,n=5):
    return f'{x:.{n}f}' if pd.notna(x) else '—'

def fig_art(fig,label):
    b=io.BytesIO()
    fig.savefig(b,format='png',dpi=146,bbox_inches='tight',facecolor='white')
    plt.close(fig)
    return f'<figure><img alt="{label}" src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}"><figcaption>{label}</figcaption></figure>'

def tbl(headers,rows):
    def line(x,k):
        return '<tr>'+''.join(f'<{k}>{html.escape(str(v))}</{k}>' for v in x)+'</tr>'
    return '<div class="tablewrap"><table><thead>'+line(headers,'th')+'</thead><tbody>'+''.join(line(x,'td') for x in rows)+'</tbody></table></div>'

def page(where,title,sub,body,js=''):
    (where/'index.html').write_text(f'<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{title}</title><style>{CSS}</style><body><header><p>QuantSaaS · AW-NG-stage1@1.2.0</p><h1>{title}</h1><p class=kpi>{sub}</p></header><main>{body}</main>{js}</body></html>',encoding='utf-8')

def score_plot(s,p):
    fig,a=plt.subplots(2,1,figsize=(10.7,5.2),sharex=True,layout='constrained')
    dates=pd.to_datetime(s.date)
    for k,col in zip(p,colors,strict=False):
        v=s[f'{k}_10_0'].to_numpy()
        a[0].plot(dates,100*v/v[0],label=k,lw=1.45,color=col)
        a[1].plot(dates,100*(v/np.maximum.accumulate(np.r_[100000.,v])[1:]-1),color=col,lw=1.15)
    a[0].set_ylabel('净值指数')
    a[1].set_ylabel('回撤（%）')
    a[0].legend(ncol=len(p),frameon=False,fontsize=8)
    for x in a:x.grid(axis='y',alpha=.23)
    return fig_art(fig,'原始连续回放，单边成本 10 bp')

def targets_summary():
    h=read(A,'hedge_diagnostic.csv')
    state=read(A,'guard_state.csv.gz')
    orders=pd.read_csv(A/'orders_fills.csv.gz',usecols=['case','bps','delay','transaction','signal_date'])
    rows=[]
    for case,g in h.groupby('case'):
        z=g.drop_duplicates('date').reset_index(drop=True)
        r=z.receiver.fillna('')
        confirmed=r.where(r.eq(r.shift()),'')
        for name in ('TLT','GLD','DBC','BIL'):
            a=confirmed.eq(name)
            enter=a&~a.shift(fill_value=False)
            exit_=~a&a.shift(fill_value=False)
            rows.append(dict(case=case,asset=name,qualification=int(r.eq(name).sum()),continuous=int((r.eq(name)&r.shift().ne(name)).sum()),
                       confirmed_entry=int(enter.sum()),confirmed_exit=int(exit_.sum()),
                       years=int(z.loc[enter,'date'].str[:4].nunique()),
                       switch_count=int((r.ne('')&r.shift().fillna('').ne('')&r.ne(r.shift())).sum())))
    support=pd.DataFrame(rows)
    support.to_csv(A/'hedge_signal_support.csv',index=False,encoding='utf-8-sig')
    rows=[]
    for k,g in state.groupby('case'):
        a=g.entry.eq(1);step=g.level.diff().fillna(0)
        p=np.flatnonzero(a.to_numpy())
        traded=set(orders[(orders.case==k)&(orders.bps==10)&(orders.delay==0)&orders.transaction].signal_date)
        rows.append(dict(case=k,observations=int(a.sum()),unknown=int(g.entry.eq(-1).sum()),
                         continuous=int((a&~a.shift(fill_value=False)).sum()),
                         merged_10=int(1+(np.diff(p)>11).sum()) if len(p) else 0,
                         confirmed_changes=int(step.ne(0).sum()),
                         actual_changes=int((step.ne(0)&g.date.isin(traded)).sum()),
                         restored=int((g.level.eq(0)&g.level.shift().gt(0)&g.date.isin(traded)).sum()),
                         right_censored=bool(g.level.iloc[-1])))
    pd.DataFrame(rows).to_csv(A/'guard_event_support.csv',index=False,encoding='utf-8-sig')
    return support

def price():
    book=read(A,'comparison.csv')
    comp=book.query("delay==0 and window=='全期'").set_index(['case','bps'])
    eq=read(A,'paired_comparison.csv').query("delay==0 and window=='全期'").set_index(['case','reference','bps'])
    gate=json.loads((A/'verdicts.json').read_bytes())
    cycles=read(A,'guard_cycles.csv')
    q=read(A,'bootstrap.csv')
    support=targets_summary()
    h=support.loc[support.case.eq('H3'),['asset','qualification','continuous','confirmed_entry','confirmed_exit','years']]
    paths=read(A,'all_daily_nav.csv.gz')
    fig=score_plot(paths,['S0','R1-GOLD63','R2-SYNC','G-MATCH','S-CASH'])
    g,s,b=[comp.loc[k,10] for k in ('R1-GOLD63','R2-SYNC','S0')]
    a,x=eq.loc['R1-GOLD63','G50',10].equal_delta,eq.loc['R1-GOLD63','G-MATCH',10].equal_delta
    es=1-s.daily_es95/b.daily_es95
    fees=[5,10,20]
    ids=['S0','G0','G25','R1-GOLD63','G-DIRECT','G-MATCH','G-MATCH-WF','R2-SYNC','S-CASH',
         'S-CASH-WF','S-RISK','R1-GOLD63-RISK','R2-SYNC-RISK','SPY10','FIX-IEF5']
    shows=[]
    for f in fees:
        rows=[]
        for k in ids:
            v=comp.loc[k,f]
            rows.append([k,pct(v.cagr),pct(v.max_drawdown),pct(v.daily_es95),pct(v.up_capture),pct(v.down_capture),pct(v.avg_BIL),pct(v.turnover)])
        shows.append(f'<div class="cost" id="cost-{f}" {"hidden" if f!=10 else ""}>'+
              tbl(['策略','年化','回撤','日 ES95','上行捕获','下行捕获','实际 BIL','换手'],rows)+'</div>')
    ci=[[r.case,r.reference,r.bps,pct(r.lo),pct(r.hi),pct(r.positive),r.effective_blocks] for r in
        q.query('block==63 and bps in [10,20]').loc[q.case.isin(['R1-GOLD63','R2-SYNC'])].itertuples()]
    recent=comp.loc['R2-SYNC',10].up_capture-b.up_capture
    desc=f'金债转移相对固定 5 点全期等波动差 {pct(a)}，相对事后黄金实仓匹配固定对照 {pct(x)}。组合保护将最大回撤从 {pct(b.max_drawdown)} 降至 {pct(s.max_drawdown)}，日 ES95 相对仅改善 {pct(es)}，年化 {pct(s.cagr)}，上行捕获变化 {pct(recent)}。'
    body=f"""
<section><h2>连续账本和关键反证</h2>{fig}
<p>{desc}</p><p>已验证 223 个月末目标、4,654 个逐日基线记录和截断重算。所有交割以已结束日线为信号，使用下一常规开盘。延迟组冻结原决定和份额，后移一个常规开盘。</p></section>
<section><h2>原始可交易结果、匹配口径和参数</h2><label>单边费用 bp <select id="fee"><option>5</option><option selected>10</option><option>20</option></select></label>{''.join(shows)}
<p>同一后验排行榜使用最低共同波动档位，候选判决按各自的简单强基准配对。缩放在 BIL 与原策略之间，系数属于 [0,1]。事前风险组用月末可见的 252 日波动，按年化 8% 目标重新交易。各资产实际日均资金和风险匹配残差同时披露。</p>
<p><a href="common_risk_rank.csv">共同档位</a> · <a href="match_residuals.csv">实际敞口差</a> · <a href="comparison.csv">完整历史、压力期和延迟</a></p></section>
<section><h2>信号与成交两侧的证据</h2>{tbl(['H3接收资产','资格月','连续片段','两月确认进入','两月确认退出','覆盖年份'],h.to_numpy())}
<p>完整恢复的 R2 保护周期 {len(cycles.loc[~cycles.right_censored])} 个。资产条件对冲保持信号诊断，未来 21 与 63 日收益是标签。</p>
{tbl(['候选','对照','bp','95% 下限','95% 上限','正增量比例','有效区块'],ci)}
<p>配对循环区块重采样 2,000 次。21、126 日结果和各周期减仓至谷底、谷底至恢复的比较单列。已见历史重划分不构成独立前瞻。</p>
<p><a href="guard_cycles.csv">逐次恢复</a> · <a href="r1_gold_event_attribution.csv">金债事件</a> · <a href="period_influence.csv">留一反证</a> · <a href="hedge_diagnostic.csv">条件收益诊断</a></p></section>
<section><h2>研究裁决</h2><p>R1-GOLD63 {gate['R1-GOLD63']}。R2-SYNC {gate['R2-SYNC']}。R1-HEDGE63 待诊断评审。</p><p><a href="../macro-risk/index.html">独立宏观报告</a> · <a href="stage1_index.md">共同证据索引</a></p></section>"""
    page(A,'资产价格对冲与组合保护',f'基线年化 {pct(b.cagr)} · 金债等波动差 {pct(a)} · 组合保护回撤 {pct(s.max_drawdown)}',body,
        "<script>document.querySelector('#fee').onchange=e=>document.querySelectorAll('.cost').forEach(v=>v.hidden=v.id!=='cost-'+e.target.value)</script>")
    md=['# 分支 A 裁决','',desc,'']
    md.extend(f'- **{k}@1.2.0** {v}。' for k,v in gate.items())
    protocol=json.loads((A/'protocol.json').read_bytes())
    md+=['','## 策略与对照版本','','| 方案 | 版本 |','|---|---|']
    md.extend(f'| {i} | {v} |' for i,v in protocol['ids'].items())
    (A/'candidate_verdicts.md').write_text('\n'.join(md)+'\n',encoding='utf-8')

def macro():
    v=json.loads((M/'verdicts.json').read_bytes())
    coverage=read(M,'macro_data_coverage.csv')
    scores=read(M,'macro_incremental_information.csv')
    q=read(M,'real_yield_usd_quadrants.csv')
    daily=read(M,'macro_regime_daily.csv').query('info_delay==0')
    events=read(M,'stock_bond_joint_drawdown_events.csv').query("definition=='D21'")
    factors=read(M,'macro_factor_covariance_risk.csv').query('period==252')
    predictions=read(M,'macro_prediction_walkforward.csv')
    retrain=read(M,'macro_retrained_without_2022.csv')
    influences=read(M,'macro_period_influence.csv')
    warns=read(M,'macro_warning_events.csv')
    first=scores.query("info_delay==0 and horizon==21 and window=='全期'")
    bins=[]
    for (e,n,k),z in predictions.groupby(['info_delay','horizon','case']):
        for bucket,r in z.groupby(pd.cut(z.p,np.linspace(0,1,11),include_lowest=True),observed=True):
            bins.append(dict(info_delay=e,horizon=n,case=k,bucket=str(bucket),n=len(r),forecast=r.p.mean(),actual=r.actual.mean()))
    pd.DataFrame(bins).to_csv(M/'macro_probability_calibration.csv',index=False,encoding='utf-8-sig')
    intervals=[]
    for delay,x in warns.groupby('info_delay'):
        y=x.pivot(index='event_id',columns='case',values='hit')
        if 'PM' in y and 'P' in y:
            diff=y.PM.astype(float)-y.P.astype(float)
            sample=np.random.default_rng(20261211).choice(diff,size=(2000,len(diff)),replace=True).mean(axis=1)
            a,b=np.quantile(sample,[.025,.975])
            intervals.append(dict(delay=delay,event_clusters=len(diff),draws=2000,point=diff.mean(),lo=a,hi=b))
    pd.DataFrame(intervals).to_csv(M/'macro_event_cluster_bootstrap.csv',index=False,encoding='utf-8-sig')
    fig,axes=plt.subplots(3,1,figsize=(10.5,5.9),layout='constrained',sharex=True)
    time=pd.to_datetime(daily.date)
    for a,key,label,col in zip(axes,['DFII10','T10YIE','DTWEXBGS'],['实际利率 %','通胀代理 %','广义美元指数'],colors,strict=False):
        a.plot(time,daily[key],color=col,lw=1.1)
        for z in events.itertuples():
            a.axvspan(pd.Timestamp(z.start),pd.Timestamp(z.end),alpha=.16,lw=0,color='#b6ab82')
        a.set_ylabel(label)
        a.grid(axis='y',alpha=.19)
    image=fig_art(fig,'首发可见宏观序列与全期 D21 股债双跌区间')
    cover=coverage.query("info_delay==0 and window=='全期'")
    common=cover.loc[cover.series.eq('PM-common')].iloc[0]
    fx=['factor_real','factor_inflation','factor_usd','residual']
    res=[pct((factors[k]/factors.total_variance).median()) for k in fx]
    summary=f'PM 对 P 的 Brier 相对改善为 {pct(v["brier_rel_improvement"])}，共同滚动外推 {v["n"]} 日。正式门槛需要至少两个此前冻结的历史分段共同覆盖、8 个可比风险事件和 8 个恢复事件，而当期为 1 个分段、{v["complete_risk_events"]} 个风险事件和 {v["complete_recovery_events"]} 个共同恢复事件。'
    body=f"""
<section><h2>可见性和事件分布</h2>{image}
<p>DTWEXBGS 为未拼接的广义美元序列。共同首发可见窗口由 {common['first']} 至 {common['last']}，覆盖 {common.available} 个信号收盘。发布日期只有民用日精度，按下一常规盘以后可用，并另测一期信息延迟。修订或回填仅供事后背景。</p>
{tbl(['因子','可用日','首次可见','末次可见'],cover[['series','available','first','last']].to_numpy())}
<p>主要 D21 为 SPY 与 TLT 过去 21 日总回报同时为负。十交易日归并后共 {len(events)} 段。各资产损益、事件前可见背景、期间解释背景及恢复另列。</p>
<p><a href="stock_bond_joint_drawdown_events.csv">事件库</a> · <a href="macro_event_attribution.csv">逐事件归因</a> · <a href="macro_recovery_paths.csv">恢复路径</a> · <a href="macro_visibility_audit.csv">可见性逐项审计</a></p></section>
<section><h2>实际利率与美元状态对应的风险</h2>
{tbl(['四象限','重叠样本','非重叠样本','未来 21 日双跌','前瞻平均回撤','前瞻日尾损'],[[z.quadrant,z.n,z.nonoverlap_n,pct(z.D21_future),pct(z.mean_forward_drawdown),pct(z.mean_forward_es95)] for z in q.itertuples()])}
<p>实际利率同美元上升的 Q1 在可见样本内对应较高的双跌发生率。组合平均前瞻回撤更深的状态是 Q3。状态诊断用于区分风险表现，条件均值仍受资产关系和时期覆盖影响。</p>
<p>10 年盈亏平衡通胀率含风险和流动性成分。名义收益率、实际收益率和通胀代理近似线性相关，联合模型中避免重复输入。</p></section>
<section><h2>宏观增量预测的反证</h2><p>{summary}</p>
{tbl(['模型','观察','Brier','Log Loss','PR-AUC','ROC-AUC'],[[z.case,z.n,dec(z.brier),dec(z.logloss),dec(z.pr_auc,4),dec(z.roc_auc,4)] for z in first.itertuples()])}
<p>另以相同训练流程剔除 2022 年及与之相交的标签重估，并保留最大贡献事件剔除、一个额外信息延迟、概率分箱与事件簇重采样。样本内诊断只允许后续取得独立证据再评审。</p>
<p><a href="macro_retrained_without_2022.csv">去掉训练期 2022 后重估</a> · <a href="macro_period_influence.csv">去最大贡献事件</a> · <a href="macro_incremental_information.csv">一期信息延迟</a> · <a href="macro_event_support.csv">事件召回和提前量</a></p></section>
<section><h2>滚动因子暴露与协方差拆分</h2><p>252 日窗口以已发布数据拟合联立风险因子，按当期实际持仓合成组合暴露。完整协方差分解的各窗口中位数，实际利率项 {res[0]}，通胀项 {res[1]}，美元项 {res[2]}，残差 {res[3]}。分项中位数分别计算。126 与 504 日敏感性和序列相关调整区间供评审。</p>
<p><a href="macro_factor_exposure.csv">资产与组合暴露</a> · <a href="macro_factor_stability.csv">估算稳定性</a> · <a href="macro_factor_covariance_risk.csv">协方差风险分解</a></p></section>
<section><h2>裁决与后续门槛</h2><p>R8-MACRO-RISK@1.0.0 为 {v['status']}。下一轮配置的启动条件和对照已经登记。<a href="macro_next_experiment_protocol.md">待执行的配置协议</a> · <a href="../stage1/stage1_index.md">共同证据索引</a></p></section>"""
    page(M,'股债双杀与宏观条件研究',f'{len(events)} 段 D21 事件 · {v["n"]} 个共同外推日 · Brier 相对改进 {pct(v["brier_rel_improvement"])}',body)
    (M/'macro_candidate_verdicts.md').write_text(f'# R8 候选裁决\n\nR8-MACRO-RISK@1.0.0 **{v["status"]}**。\n\n{summary}\n',encoding='utf8')
    (M/'macro_rejected_hypotheses.md').write_text(
      '# 失败及覆盖不足的证据\n\n- 在共同滚动外推窗口，PM 的 Brier 与 Log Loss 均较纯价格基准高，多一个交易日信息延迟后结论方向一致。\n'
      '- Q1 的双跌概率较高，Q3 的平均组合前瞻回撤更深。条件状态与不同风险口径需要分别解释。\n'
      '- 2022 年进入训练历史。使用单独去训练期 2022 的再估计核对影响，并报告每类预测的实际共同窗口。\n'
      '- 首发共同覆盖主要从 2019 年开始，模型需要五年训练。条件回归及四象限提供关联诊断，增长与期限溢价的因果来源仍待独立识别。\n',encoding='utf8')

if __name__=='__main__':
    price()
    macro()
