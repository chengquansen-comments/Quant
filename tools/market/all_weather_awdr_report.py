"""Chinese AW-DR report and prospective protocol cards."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_awdr import ASSETS,BASELINE,CALMAR,DD,FIXED,MA_PIN,PRIMARY,ROOT,RR2_PIN,RR_PIN,VERSION,WF,X1_PIN,X2_PIN
from tools.market.all_weather_stage1r import csv,js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658'
REPO='https://github.com/chengquansen-comments/Quant/blob/'
R='reports/research/'
SOURCES=('all_weather_awdr.py','all_weather_awdr_analysis.py','all_weather_awdr_report.py')
PACKAGE='reproduce-aw-dr.zip'
LABELS=dict(CAP55='固定55%股票资金',RB55='55%股票风险预算',CORE25='25%股票核心＋全天候卫星',
             A0='冻结全天候',SPY='SPY持有',QQQ='QQQ持有',SPY40='冻结40%纯SPY风险预算')


def percent(x,n=2):
    return '—' if pd.isna(x) else f'{100*x:.{n}f}%'


def points(x,n=2):
    return '—' if pd.isna(x) else f'{100*x:+.{n}f}'


def known(out):
    lines=[
       ('AW-X X1','QQQ与股票载体','PROVISIONAL','单腿收益、同股资金及风险的SPY对照已尽；复用确定回放版本。',
        f'{REPO}{X1_PIN}/{R}all-weather-excess-return/x1-qqq/evidence_index.md'),
       ('AW-X X2','含原50%股票限制的固定前沿','NO PROMOTION','复用固定40/45/50压力对照和F3事后Oracle。DR只变战略融资结构和显式研究上限。',
        f'{REPO}{X2_PIN}/{R}all-weather-excess-return/x2-feasibility/evidence_index.md'),
       ('AW-X MA200','QQQ跌破后半仓','NOT PROMOTED','相同风险下的收益弱于固定减配。DR-2和DR-3预注册避开重复该参数组合。',
        f'{REPO}{MA_PIN}/{R}all-weather-excess-return/qqq-ma200-diagnostic/evidence_index.md'),
       ('AW-RR 0/1','资产收益和边际预测','NO I5','预测结果不用于本轮配置，保留原预测裁决。',
        f'{REPO}{RR_PIN}/{R}all-weather-return-risk-allocation/evidence_index.md'),
       ('AW-RR 2A','纯协方差和风险估计','PROVISIONAL','RR-2A已完成协方差消融。本轮保留原估计口径，不重复换估计器。',
        f'{REPO}{RR2_PIN}/{R}all-weather-return-risk-allocation/rr-2a/candidate_verdicts.md'),
       ('AW-ER','收益引擎既有结果核对','NO_PINNED_ARTIFACT','本地报告、工具、Hub目录及匹配GitHub分支未确认可复算的冻结证据。未用同名替代结果。',
        ''),
       ('Stage 1R','净值保护及恢复','REJECTED','既有恢复规则未跑赢同现金冻结基准，后续只建议带独立假设的预注册。',
        f'{REPO}e56aee0e01f7821ebf1567b5612b653063c6a7a7/{R}all-weather-next-generation/stage1-recovery/recovery_candidate_verdicts.md'),
       ('DEST-1','黄金对比中债和短债','NO REPLACEMENT','维持原A0黄金转移。DR-4需先隔离防御规则及机会成本。',
        f'{REPO}a04d29897a86bad67915e8706b3e608f88fd88d5/{R}all-weather-duration-capital-destination/dest-1/candidate_verdicts.md')]
    csv(out/'prior_research_inventory.csv',[dict(study=k,coverage=x,status=y,reuse=z,evidence=r) for k,x,y,z,r in lines])
    return lines


def next_protocols(out,z):
    keys=[
       (1,'DR-2','非对称下行风险收缩','业务约束本身允许正常上涨波动。优先验证下行专用缩仓能否保留收益引擎的风险溢价。','高','中'),
       (2,'DR-4','防御资产效率','既有证据表明持有成本和危机保护随事件变化，先在等股票目标下明确改配置的代价。','中','中'),
       (3,'DR-3','动态回撤预算','恢复滞后及低位减仓风险曾导致假设失效。先找可反证的预案并保留同现金强基准。','中','高'),
       (4,'DR-5','有限杠杆独立研究','借款、保证金和对手方路径缺少同窗实证，杠杆压力可能扩大尾部。以真实数据可用性为首要关口。','不确定','高')]
    csv(out/'next_stage_priority.csv',[dict(rank=n,stage=k,mechanism=h,explanation=t,hypothesized_gain=a,research_cost=b,status='PREREGISTERED_NOT_EXECUTED') for n,k,h,t,a,b in keys])
    stem='''共同协议。版本 AW-DR@1.0.0。该卡仅预注册，需独立授权执行。

固定 X1 七资产、2008-06-02–2026-11-30、实际开收盘、单边 5/10/20bp 和两类额外一日延迟。优先使用经过评审的 DR-1 收益引擎作为唯一母本。若 DR-1 无晋级且后续获准使用研究性压力母本，预设使用回撤边界较接近的 RB40，并始终保留 A0。RB40 的压力母本身份不代表策略晋级。各变体独立回放，保留同平均股票或总仓位、同现金、同风险和同 Beta 对照。输出已见历史的年度走步、非重叠事件、21/63/126 日配对区块及多重比较、邻域和贡献剔除。15.7748% 是历史验收线。任一新机制及组合模型均需要独立评审。
'''
    cards={
      'DR-2':'''## 固定候选与顺序

1. TV10 以母本冻结影子的 63 日点时波动率决定当前风险仓乘以 min(1, 10%/预测波动)。只减仓。
2. DOWN10 以 63 日负收益平方均值平方根，乘 sqrt(504) 对应正态尺度。使用同一 10% 限制。登记为主检验。
3. ASYM 只有下行波动占总平方收益至少 60% 且总风险超过 10% 才应用 TV10。其余按母本。
4. SHOCK 母本过去 5 日净收益低于 −4% 后固定减至 75%，过去 10 日净收益大于 0 后恢复。用完成日线。
5. TREND 母本净值连续两日低于 126 日 SMA 后降至 75%，连续三日高于均线后恢复。用组合净值，保留此前 QQQ 单腿 MA200 的否定证据。
6. CORR 已完成 63 日风险袖套的相关性超过此前 252 日 80 分位时降至 75%。恢复要求连续 3 日低于同一界限。

统一用独立冻结母本影子输入，在下一常规开盘实行，缩减进入 BIL。不能将任两种机制合并。主候选邻档只验证固定 9% 和 11% 阈值。压缩与反弹分配需按独立事件归因，至少八个有效完整事件才能解释机制。
''',
      'DR-3':'''## 固定候选与独立门槛

- DD-LADDER 主检验。母本影子从此前峰值已实现回撤达 8% 和 12% 时，分别将风险资产上限降至母本的 75% 和 50%。首个常规开盘成交。
- BUFFER 用当时可见的 252 日损失估计计算剩余预算与下一期压力损失之比，并限制在 50% 至 100%。不承诺跳空后的风险界。
- NAV-TREND 用已完成 126 日母本组合趋势，低于均线时 75%，上方恢复。
- DD-TREND 在已达 8% 回撤且低于 126 日均线时 75%。两个条件一起成立定义一条规则，先验证单一机制，再评审该项。
- RECOVERY-ASYM 对 DD-LADDER 进行仅恢复方式消融。风险触发用原阈值，回补要求两日收盘恢复到对应下一档；一次仅回补一档。主版本的对照为同一阈值即时恢复。统一使用版外影子状态避免净值反馈混淆。

邻档只作 7/11 和 9/13% 核验，不按全育成历史挑选。明确记录 V 型反弹、低位卖出和反复触发，对照固定减仓、简单趋势和同平均现金。沿用 R2/R3 失败证据，至少八个完整事件再解释新增机制。
''',
      'DR-4':'''## 固定对照与五条单机制

- FIXED 保留母本防御权重并冻结股票部分。
- DEF-TREND 防御腿连续两个已完成收盘低于 126 日均线时只将该腿目标的 25% 转 BIL。高于均线后三日恢复。
- DEF-COND 主检验。在过去 126 日股票收益为负的至少 20 个完整样本计算该腿与股票的条件相关性，按月更新。正相关时该腿目标仅减 25%，差额转 BIL。资料缺失时沿用母本。
- DEF-EULER 用已知 210 日收缩协方差及既有目标，防御组内的单腿正边际风险超过自身过去 12 次月度对照的中位数且该腿贡献为正时，减 25%，股票目标固定。
- DEF-BIL 只在以上条件相关性机制没有合格防御腿时，统一将原防御目标的 25% 移入 BIL。作为相同触发条件下的独立候选回放。

按 DEF-COND 的 126 日窗口邻域 105/147 日分析识别稳定性。保留固定防御、相同股票敞口的静态BIL和IEF对照。分别对正常期持有成本、股债共跌、股金和商品联合压力计量。不得把低波动作为保护的先验。
''',
      'DR-5':'''## 研究隔离、候选与阻断条件

独立目录、独立资金与保证金账本。固定杠杆 1.10× 为主检验，1.20× 为压力邻档；波动率杠杆的目标 10% 并最高 1.20×；趋势允许下只调整现金融资，不修改母本标的择时；回撤预算杠杆以已发生 8% 回撤时回到最多 1.00× 作为固定档。分别单独测试。

融资以当时发布可见的历史隔夜利率加预注册 150bp 利差，历史缺口禁止静默前推或套用未知报价。另以 100bp 和 250bp 做成本压力。资金模型必须有逐日利息、权益、保证金和成交费账本。冻结各标的初始与维持保证金的历史契约，按下一个可成交开盘执行追加保证金及必要的强平顺序，并施加实际跳空及成本压力。

正式执行先验证全窗点时融资报价、规则来源、价格跳空和可用流动性。当前阶段未验收这些独立数据和约束。缺一即停止该执行。任何未扣融资或未体现保证金的理论净值仅供说明，不进入候选比较。结果与无杠杆主线隔离。
'''}
    for idx,k,_,_,_,_ in keys:
        md(out/f'preregister_{k.lower()}.md',f'# {k} 预注册协议\n\n优先级 {idx}。\n\n'+stem+'\n'+cards[k])
    return keys


def figure_frontier(h,oracle,z):
    fig,axes=plt.subplots(1,2,figsize=(10.8,4.3),layout='constrained')
    changed=h[h.route.isin((*FIXED,WF,'A0','A4','A6','SPY','QQQ','SPY40','QQQ10','TREND55','VOLA8'))]
    for axis,df,title in [(axes[0],changed,'Historical strategy paths'),(axes[1],oracle.query('bps==10 and mode=="regular"'),'Reused X2 oracle (not tradable)')]:
        for i,x in enumerate(df.itertuples()):
            axis.scatter(x.max_drawdown*100,x.cagr*100,color='#1c679b' if x.route in PRIMARY+(WF,) else '#7a9fb4',s=22)
            if x.route in (*PRIMARY,WF,'A0','A6','SPY','QQQ','SPY40','CAP65','CORE30','TREND55') or 'oracle' in title:
                axis.annotate(x.route,(x.max_drawdown*100.,x.cagr*100.),fontsize=7,xytext=(3,[-6,4,8][i%3]),textcoords='offset points')
        axis.axvline(DD*100,ls='--',color='#9b593f',linewidth=1.)
        axis.axhline(z['SPY_net_CAGR']*100,ls='--',color='#4c7190',linewidth=1.)
        axis.set_xlabel('Maximum drawdown (%)')
        axis.set_ylabel('Net CAGR (%)')
        axis.set_title(title)
        axis.grid(alpha=.16)
    return chart(fig,'原始风控约束前沿对照事后理论上界','左图按统一主成本显示可回放路径，年度 Walk-forward 为 WF-PRIMARY。右图复用已有事后Oracle。')


def figure_wf(nav):
    q=nav[nav['mode'].eq('regular')&nav.bps.eq(10)]
    fig,ax=plt.subplots(figsize=(10.5,3.3),layout='constrained')
    for k,color in [('A0','#1a536f'),(WF,'#326b9a'),('SPY','#7e9eae')]:
        z=q[q.route.eq(k)]
        ax.plot(pd.to_datetime(z.date),z.nav/100000.,label=k,lw=1.1,color=color)
    ax.set_yscale('log')
    ax.set_ylabel('NAV / seed capital (log scale)')
    ax.grid(alpha=.15)
    ax.legend(frameon=False,ncols=3)
    return chart(fig,'冻结对照和真正按年度决策的同账本净值','每年底只用当时已完成的历史选择下一年度已注册配置。所有历史为已见。')


def recheck(out):
    nav=pd.read_csv(out/'daily_nav_all.csv.gz')
    h=pd.read_csv(out/'strategy_comparison.csv').query('window=="全期"').set_index(['route','bps','mode'])
    bridge=pd.read_csv(out/'daily_attribution_bridge.csv.gz')
    checks=0
    for key,s in nav.groupby(['route','bps','mode']):
        w=s.nav.to_numpy()
        a=(pd.Timestamp(s.date.iloc[-1])-pd.Timestamp(s.date.iloc[0])).days+1
        cap=(w[-1]/1e5)**(365.2425/a)-1.
        dd=(1.-w/np.maximum.accumulate(np.r_[1e5,w])[1:]).max()
        e=h.loc[key]
        np.testing.assert_allclose([cap,dd,s.cost.sum()],[e.cagr,e.max_drawdown,e.fees],rtol=0.,atol=3e-9)
        assert len(s)==4654
        checks+=1
    cols=['equity_capital','QQQ_within_equity','defensive_TLT','defensive_IEF','defensive_GLD','defensive_DBC',
          'open_and_reserve','fees','unexplained']
    error=float((bridge[cols].sum(axis=1)-(bridge.return_route-bridge.return_ref)).abs().max())
    assert error<3e-12
    js(out/'independent_recheck.json',dict(status='PASS',full_ledger_checks=checks,max_daily_attribution_error=error,
          X1_validated=int(json.loads((out/'baseline_reproduction.json').read_text('utf8'))['cases_checked'])))
    return nav


def index(out):
    f=sorted(p.name for p in out.iterdir() if p.is_file() and p.name not in (PACKAGE,'manifest.sha256.json','evidence_index.md'))
    md(out/'evidence_index.md','\n'.join([
      '# AW-DR DR-0 / DR-1 固定证据','',f'[Planning]({PLAN}) · 冻结基线 `{BASELINE}`。',
      '',f'[独立离线复现包]({PACKAGE}) · [SHA256 清单](manifest.sha256.json)',
      '', '解压后安装 requirements-dr.txt，执行 `python -m tools.market.all_weather_awdr`。',
      '',*(f'- [{name}]({name})' for name in f),'','## 源码','',
      *(f'- [{name}](../../../../tools/market/{name})' for name in SOURCES)]))
    f+=['evidence_index.md']
    if (out/PACKAGE).is_file():f.append(PACKAGE)
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',files={n:sha(out/n) for n in f},
          sources={f'tools/market/{n}':sha(ROOT/'tools/market'/n) for n in SOURCES}))


def render(out,z):
    inventory=known(out)
    priorities=next_protocols(out,z)
    read=lambda n:pd.read_csv(out/n)
    rows=read('strategy_comparison.csv')
    g=rows.query('window=="全期" and bps==10 and mode=="regular"').set_index('route')
    ordinary=read('historical_frontier.csv')
    oracle=read('oracle_frontier_reused.csv')
    w=read('walk_forward_selection.csv')
    matched=read('matched_static_controls.csv')
    bridge=read('attribution_matrix.csv')
    nav=recheck(out)
    priority_result='；'.join(z['stage_pass']) if z['stage_pass'] else '空'
    final_result='；'.join(z['final_pass']) if z['final_pass'] else '空'
    best=z['best_under_drawdown']
    best_raw=z['best_new_unconstrained']
    top=f'终局通过方案 {final_result}，阶段候选 {priority_result}。回撤线内的最高已测年化为 {percent(best["cagr"])}，距 SPY {best["CAGR_shortfall"]*100:.2f} 个百分点。'
    segments=[]
    def add(k,title,text):segments.append((k,title,f'<section id="{k}"><h2>{title}</h2>{text}</section>'))
    add('result','用回撤线比较收益',
        f'<p>{top}主口径 10bp，回撤验收线 15.7748%，Calmar 线 0.7207。原波动率用于描述及匹配对照。</p>'
        +figure_frontier(ordinary,oracle,z)
        +table(('方案','净年化','最大回撤','波动率','Calmar','Sharpe','Sortino','日 ES95','最长水下日','上涨捕获','下跌捕获','SPY Beta','年化换手','费用美元'),
         [(k,percent(g.loc[k,'cagr']),percent(g.loc[k,'max_drawdown']),percent(g.loc[k,'volatility']),
           f'{g.loc[k,"calmar"]:.3f}',f'{g.loc[k,"sharpe"]:.3f}',f'{g.loc[k,"sortino"]:.3f}',
           percent(g.loc[k,'daily_es95'],3),g.loc[k,'longest_underwater_sessions'],percent(g.loc[k,'up_capture']),
           percent(g.loc[k,'down_capture']),f'{g.loc[k,"spy_beta"]:.3f}',percent(g.loc[k,'annual_turnover']),
           f'{g.loc[k,"fees"]:,.0f}') for k in ('A0','SPY','QQQ','A6','SPY40',*PRIMARY,WF,'EQ-C55','EQ-B55','TREND55','VOLA8')]))
    add('capital','股票资本和风险预算是谁在贡献',
       f'<p>新固定配置中无回撤筛选的最高年化为 {best_raw["route"]} 的 {percent(best_raw["cagr"])}，实际回撤 {percent(best_raw["mdd"])}。下表给出同窗资金与风险。</p>'
       +f'<p>复用的 A6 和 SPY40 在历史点估计上同时提升收益和降低回撤。A6 仍是边界对照。新结构中 RB40 的回撤为 {percent(g.loc["RB40","max_drawdown"])}，距回撤线 {(g.loc["RB40","max_drawdown"]-DD)*100:.2f} 个百分点，作为风险收缩研究的压力母本参照。固定55%股票资金的 CAP55 将 SPY Beta 提高到 {g.loc["CAP55","spy_beta"]:.2f}，A0 为 {g.loc["A0","spy_beta"]:.2f}。</p>'
       +table(('方案','实际股票资金','实际股票Euler','BIL','收盘最高股票','最高订单股票','SPY Beta'),
          [(k,percent(g.loc[k,'stock_weight']),percent(g.loc[k,'stock_euler']),percent(g.loc[k,'BIL']),
            percent(g.loc[k,'max_real_equity']),percent(g.loc[k,'max_order_equity']),f'{g.loc[k,"spy_beta"]:.3f}')
           for k in ('A0','A6',*FIXED,WF)])
       +'<p>同 Beta、同波动、同股票资本及同平均 Euler 的固定匹配按敞口拟合。目标与实际成交后的残差完整保留。</p>'
       +table(('候选','匹配项','候选实际','静态实际','差额','候选年化','静态年化'),
          [(r.matched_to,r.metric,f'{r.actual_goal:.4f}',f'{r.actual_match:.4f}',f'{r.actual_residual:+.5f}',percent(r.candidate_CAGR),
           percent(r.matched_CAGR)) for r in matched.itertuples()]))
    add('defense','防御资产成本与收益归因',
       f'<p>同一股票目标的固定现金和中债对照估计防御资产机会成本。CAP55 的年化比同股票目标的 IEF 方案高 {(g.loc["CAP55","cagr"]-g.loc["EQ-B55","cagr"])*100:.2f} 个百分点，其回撤也高 {(g.loc["CAP55","max_drawdown"]-g.loc["EQ-B55","max_drawdown"])*100:.2f} 个百分点。防御组合的相对回报与尾部保护需分别验收。</p><p>下表是实际净日收益桥映射至年化后的结果。</p>'
       +table(('方案','对照','净年化增量','股票资本','QQQ组内','国债','黄金及商品','开盘及现金','费用'),
         [(x.route,x.reference,points(x.net_CAGR_increment),points(x.CAGR_equity_capital),points(x.CAGR_QQQ_within_equity),
           points(x.CAGR_defensive_TLT+x.CAGR_defensive_IEF),points(x.CAGR_defensive_GLD+x.CAGR_defensive_DBC),
           points(x.CAGR_open_and_reserve),points(x.CAGR_fees)) for x in bridge.query('window=="全期" and route in @PRIMARY').itertuples()]))
    add('wf','逐年 Walk-forward 与失败证据',
        '<p>只在冻结 A0 与三个主候选之间比较。累积窗口至少 1,260 日，每年底选定下一年度目标。样本从 2008 年开始，早期年度使用 A0。已见历史仅验证可见性和机制。</p>'
        +figure_wf(nav)
        +table(('年度','观察截止','已见交易日','可选路径','选定'),[(x.year,x.training_end,x.known_sessions,
              x.eligible_candidates if pd.notna(x.eligible_candidates) else '—',x.selected) for x in w.itertuples()])
        +table(('方案','历史裁决','净年化较A0（百分点）','原始配对区间','多重校正区间','失败项目'),
           [(k,v['status'],points(v['delta_to_baseline']),' 至 '.join(points(x) for x in v['reference_ci63']),
             ' 至 '.join(points(x) for x in v['adjusted_ci63']), '、'.join(n for n,value in v['robustness'].items() if not value) or '—')
            for k,v in z['candidates'].items() if k in PRIMARY+(WF,)]))
    add('next','后续独立研究预注册',
       table(('序号','阶段','机制','收益潜力初判','研究成本','理由'),[(n,k,h,a,b,t) for n,k,h,t,a,b in priorities])
       +'<p>本轮实际执行范围为 DR-0 与 DR-1。单机制必须先对强基准证明有增量，经独立评审后才具备融合前提。有限杠杆数据关口单列。</p>')
    add('history','既有研究与复算资料',
       table(('研究','机制','验收','沿用方法'),[(a,b,c,d) for a,b,c,d,_ in inventory])
       +f'<p><a href="evidence_index.md">固定证据索引</a> · <a href="{PLAN}">Planning</a></p>')
    navs=''.join(f'<a href="#{k}">{title}</a>' for k,title,_ in segments)
    (out/'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS AW-DR · 固定回撤约束下的收益</title><style>{CSS}</style><body><header>
<h1>在回撤线内，全天候能赚多少？</h1><p>QuantSaaS · {VERSION} · DR-0 / DR-1</p><p>{top}</p></header>
<main><nav>{navs}</nav>{''.join(i[2] for i in segments)}</main></body></html>''',encoding='utf-8',newline='\n')
    md(out/'failure_evidence.md','\n'.join(['# AW-DR DR-0/DR-1 固定裁决','',top,'',
       '达到历史数值的点必须另过费用、风险、独立事件和可执行性检验。全部样本均已见。','',
       *(f'- {k} · {v["status"]}，净年化 {percent(v["net_cagr"])}，回撤 {percent(v["max_drawdown"])}。' for k,v in z['candidates'].items())]))
    md(out/'objective.md',f'# AW-DR DR-0/DR-1\n\n固定基线 `{BASELINE}`。{top}\n\n主成本10bp，比较收益、回撤和样本内前沿。DR-2至DR-5仅写预注册。')
    index(out)
