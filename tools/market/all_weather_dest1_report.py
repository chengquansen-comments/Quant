"""Build the DEST-1 evidence index and a self-contained Chinese report."""
from html import escape
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_dest1 import ASSETS,AUTH,DEST0,MODES,ROUTE_IDS,ROOT,VERSION
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


PLAN='https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658'
REPO='https://github.com/chengquansen-comments/Quant'
NAMES=dict(D0='D0 · 不转移',D1='D1 · 黄金 GLD',D2='D2 · 中期国债 IEF',D3='D3 · 短期国债 BIL')
COLORS=dict(D0='#727b89',D1='#087f68',D2='#315389',D3='#af631f')
FILES={
 'dest1_protocol.json':'方案、风险匹配、执行时钟与筛选门槛',
 'common_transfer_schedule.csv':'共同剂量及其原始约束逐月登记',
 'baseline_reproduction.json':'D0/D1 对冻结存档的复现',
 'four_route_comparison.csv':'全期、逐年、三分段和八个压力窗口的指标',
 'daily_nav_and_holdings.csv.gz':'三档成本、三套成交时钟以及原始与事前限额的逐日净值及六资产实际仓位',
 'transfer_execution_audit.csv':'逐单原始目标、增量份额、成交权重及收盘漂移',
 'node_quantities_audit.csv':'全部 223 个决策日的六腿转移前后及 RV10、DBC 后权重，包括右端无后续成交的账本边界',
 'exposure_matching.csv':'六资产实际权重、等波动指示权重和暴露残差',
 'risk_matching.csv':'统一实现波动、配平系数、实际敞口与残差',
 'ante8_risk_schedule.csv':'逐月此前可见训练长度、实现波动与缩放额度',
 'cost_and_delay_sensitivity.csv':'三档成本及两类一日延迟',
 'attribution.csv':'逐腿收益、额度、开盘成交、费用及复利分解',
 'daily_accounting_bridge_10bp.csv.gz':'主成本逐日逐组件归因',
 'regime_comparison.csv':'冻结压力窗、阶段和事后利率标签',
 'bootstrap_uncertainty.csv':'配对区块63/21/126交易日、固定种子、每项2,000次',
 'period_influence.csv':'逐年、逐冻结事件贡献剔除',
 'recession_diagnostic.csv':'两个预先冻结的衰退情景及区间证据强度',
 'prefix_checks.csv':'删去未来数据后的逐日净值及信号完整性',
 'ledger_checks.csv':'费用、资金守恒及订单日期复核',
 'independent_recheck.json':'使用不同的复算脚本从交付账本核对关键统计',
 'candidate_verdicts.md':'候选裁决、留存建议及限制',
 'verdicts.json':'机器可读裁决及门槛',
 'index.html':'独立HTML报告',
}
SOURCES=('all_weather_dest1.py','all_weather_dest1_analysis.py','all_weather_dest1_report.py',
         'all_weather_dest1_verify.py')


def pct(x):
    return '—' if not np.isfinite(x) else f'{x:.2%}'


def pp(x):
    return '—' if not np.isfinite(x) else f'{100*x:+.3f}'


def settings(df,tier='Raw',mode='regular',comparison='original',bps=10):
    return df.loc[df.bps.eq(bps)&df.tier.eq(tier)&df['mode'].eq(mode)&df.comparison.eq(comparison)]


def main_period(df,**k):
    data=settings(df,**k)
    return data[data.window.eq('全期')].set_index('route')


def curves(dates,bank):
    fig,axes=plt.subplots(3,1,figsize=(11,8.7),sharex=True,layout='constrained')
    for k,c in COLORS.items():
        if (k,10,'Raw','regular','original') not in bank:
            continue
        equity=np.cumprod(1.+bank[k,10,'Raw','regular','original'])
        matched=np.cumprod(1.+bank[k,10,'Raw','regular','BIL_equal'])
        peak=np.maximum.accumulate(np.r_[1.,equity])[1:]
        axes[0].plot(dates,equity,color=c,label=k,lw=1.22)
        axes[1].plot(dates,100.*(equity/peak-1.),color=c,lw=1.04)
        axes[2].plot(dates,matched,color=c,lw=1.15)
    for a,caption in zip(axes,['Executable NAV / initial NAV','Peak-to-trough drawdown (%)','Common realized-volatility NAV'],strict=True):
        a.set_ylabel(caption)
        a.grid(axis='y',alpha=.20)
        a.spines[['top','right']].set_visible(False)
    axes[0].legend(frameon=False,ncols=4)
    return chart(fig,'四条策略的原始净值、回撤、等波动净值',
       '单边 10bp。下图为全期统一风险的诊断，原始成交、费用和仓位由逐日账本提供。')


def verdict_text(verdict):
    results=['# DEST-1 候选裁决','',f'版本 {VERSION}。2008-06-02 至 2026-11-30 均为已见历史。','']
    for k,o in verdict.items():
        results.extend([f'## {NAMES[k]} · {o["status"]}','',f'策略版本 `{ROUTE_IDS[k]}`。',''])
        results.extend([f'- {r}。' for r in o['reasons']] or ['- 正式历史筛选门槛通过，提交 Planning 评审。'])
        if k=='D0':
            results.append('- D0 为事先冻结的强对照，单独报告取消转移的收益风险取舍。')
        results.append('')
    passed=[k for k in ('D2','D3') if verdict[k]['status']=='PASS']
    recommendation=('提交 '+ '、'.join(passed)+' 作为证据支持的替代方案，等待 Planning 裁决。') if passed else (
        '保留 D1。候选只有通过等风险及稳定性门槛才构成替换依据。')
    results.extend(['## 建议','',recommendation,'',
       '共同剂量实验能识别同一长债减配和不同接收路径的历史账面差异。实际六资产敞口以及经后续模块形成的差异以残差表为准。区块区间逐项计算，两个替代方案及多个诊断共同评估，统计量属于已见历史。'])
    return '\n'.join(results),recommendation


def render(out,m,df,parts,boots,influence,recession,verdict,runs,bank):
    text,recommendation=verdict_text(verdict)
    md(out/'candidate_verdicts.md',text)
    h=main_period(df)
    eq=main_period(df,comparison='BIL_equal')
    ex=main_period(df,tier='ExAnte8')
    basis=main_period(df,tier='ExAnte8',comparison='BIL_equal')
    valid=tuple(h.index)
    d=pd.to_datetime(m.dates[m.start:])
    w=settings(df)
    attrib=parts[(parts.bps==10)&(parts.window=='全期')]
    boot=boots[(boots.bps==10)&(boots.tier=='Raw')&(boots['mode']=='regular')&
               (boots.comparison=='BIL_equal')&(boots.window=='全期')&(boots.metric=='cagr_delta')]
    dose=pd.read_csv(out/'common_transfer_schedule.csv')
    fig,ax=plt.subplots(figsize=(10.8,2.25),layout='constrained')
    ax.plot(pd.to_datetime(dose.signal_date),dose.original_TLT_to_GLD*100,color=COLORS['D1'],lw=1.05)
    ax.set_ylabel('Common TLT sale (pp)')
    ax.set_ylim(-.3,5.5)
    ax.grid(axis='y',alpha=.20)
    dose_chart=chart(fig,'每个目标日三种去向相同的 TLT 转移量','原 GLD 可用额度和 TLT 权重决定共同剂量。')
    atr_columns=['linked_released_TLT_local_node_mark','linked_recipient_local_node_mark',
      'linked_RV10_local_interaction_mark','linked_protection_extra_and_cash_overlay_mark',
      'linked_held_drift_vs_final_reference_mark','linked_overnight_open_trade_and_reserve_bridge',
      'linked_fee_effect','compounding_bridge','linked_residual']
    sections=[]
    def section(key,title,body):
        sections.append((key,title,f'<section id="{key}"><h2>{title}</h2>{body}</section>'))
    section('dose','资金转移与实际持仓',
      '<p>4,654 个交易日，223 个正式目标日。原黄金路径平均卖出 4.5075 个百分点的 TLT 权重，188 次转满 5 个百分点，35 次受限，其中 11 次为零。D2 和 D3 逐期继承这一剂量。风险平价、基础动量、RV10 与 DBC 保护共用冻结逻辑。</p>'
      +table(('方案',*ASSETS,'久期代理（年）'),[(NAMES[k],*(pct(h.loc[k,'actual_ledger_'+a]) for a in ASSETS),
         f'{h.loc[k,"actual_ledger_duration_proxy"]:.2f}') for k in valid])
      +dose_chart
      +'<p>均值使用每天收盘实际持仓。久期代理沿用固定系数 TLT 15、IEF 7、BIL 0.14 年。Euler 使用事前可见的 210 日收缩协方差，以下为日度方差份额均值。</p>'
      +table(('方案',*ASSETS),[(k,*(pct(h.loc[k,'Euler_'+a]) for a in ASSETS)) for k in valid]))
    section('returns','原始与统一区间风险比较',
      table(('方案','CAGR','最大回撤','波动率','Sharpe','Calmar','日 ES95','涨捕获','跌捕获','年化换手','累计费用'),
         [(NAMES[k],pct(z.cagr),pct(z.max_drawdown),pct(z.volatility),f'{z.sharpe:.3f}',f'{z.calmar:.3f}',
           pct(z.daily_es95),pct(z.upside_capture),pct(z.downside_capture),
           pct(z.source_replayed_annual_turnover),f'USD {z.source_replayed_fees:,.0f}') for k,z in h.iterrows()])
      +f'<p>等波动共同水平 {pct(eq.volatility.iloc[0])}，用 BIL 余量化缩放。事前限额以各路径此前 252 日可见波动计算并重做成交和费用，8% 是目标上限，表中显示实际实现波动。</p>'
      +table(('方案','等波动 CAGR','较 D1（百分点）','等波动回撤','等波动日 ES95','事前8%实际波动','事前8% CAGR','事前8%再配平均衡 CAGR'),
        [(k,pct(z.cagr),pp(z.delta_to_D1_cagr),pct(z.max_drawdown),pct(z.daily_es95),
          pct(ex.loc[k,'volatility']),pct(ex.loc[k,'cagr']),pct(basis.loc[k,'cagr'])) for k,z in eq.iterrows()])
      +curves(d,bank))
    section('attribution','共同长债减配与接收资产',
      '<p>以原始 10bp 路径进行账面归因。下表为对窗口累计收益差的复利链接贡献，单位为百分点。复利差单列展示，已计入各链接贡献。D2、D3 相对 D1 在原转移节点有相同 TLT 剂量，任何后续 TLT 持仓差异记录在 RV10、执行和漂移中。</p>'
      +table(('对照','累计收益差','长债共同项','接收资产','RV10','DBC保护','持仓漂移','开盘成交及现金流','费用','复利差','残差'),
          [(f'{z.route} / {z.reference}',pp(z.raw_cumulative_difference),*(pp(z[c]) for c in atr_columns)) for _,z in attrib.iterrows()])
      +'<p>匹配波动仍保留实际组合的资产和久期差异。压力窗口和接收资产收益对照用于理解这种差异，方向与统计区间见下文。</p>')
    if set(valid)==set(NAMES):
        stress=w.pivot(index='window',columns='route',values='return_total')
        section('interpretation','黄金、中债和短债分别提供什么',
          f'<p><strong>黄金。</strong> D1 与 D3 的组合久期代理分别为 {h.loc["D1","actual_ledger_duration_proxy"]:.2f} 年和 {h.loc["D3","actual_ledger_duration_proxy"]:.2f} 年。等波动下 D1 最大回撤 {pct(eq.loc["D1","max_drawdown"])}，D3 为 {pct(eq.loc["D3","max_drawdown"])}。同久期量级下仍有防御差异，接收资产和后续 RV10 均有账面贡献。D1 的原始波动率与日度 ES95 高于另外三组。</p>'
          f'<p><strong>中债。</strong> D2 保留更多债券久期，疫情急跌累计收益 {pct(stress.loc["疫情急跌","D2"])}，D1 为 {pct(stress.loc["疫情急跌","D1"])}。2008 金融危机窗口 D2 为 {pct(stress.loc["金融危机","D2"])}，D1 为 {pct(stress.loc["金融危机","D1"])}。两个冻结窗口的防御结果方向不同。</p>'
          f'<p><strong>短债。</strong> D3 原始回撤和波动率四组最低，年化收益为 {pct(h.loc["D3","cagr"])}。统一波动率后，D3 的年化收益优势为 {pp(eq.loc["D3","delta_to_D1_cagr"])} 个百分点，回撤和 ES95 均略高于 D1。</p>'
          f'<p><strong>不转移。</strong> D0 原始年化收益领先 D1 {pp(h.loc["D0","delta_to_D1_cagr"])} 个百分点，等波动优势扩大到 {pp(eq.loc["D0","delta_to_D1_cagr"])} 个百分点。等波动最大回撤增加 {pp(-eq.loc["D0","mdd_improvement"])} 个百分点，区块区间跨零。</p>')
    section('regimes','冻结风格窗口与衰退防御',
      table(('阶段或压力事件',*valid),[
          (label,*(pct(w[w.window.eq(label)&w.route.eq(k)].return_total.iloc[0]) for k in valid)) for label in PERIODS+STRESS])
      + '<p>上表为原始 10bp 累计收益。三段历史与八个压力窗口均沿用既有边界，价格与利率环境仅用于事后归因。</p>'
      +table(('衰退情景','对照','配对区间下限','上限','完整21日区块数','证据'),
        [(b.window,b.route,pct(b.ci_low),pct(b.ci_high),b.effective_blocks,
          '较弱' if b.evidence_strength=='limited' else '可做方向检验') for _,b in recession.iterrows()]))
    conditions=[(5,MODES[0],'5bp'),(10,MODES[0],'10bp'),(20,MODES[0],'20bp'),
                (10,MODES[1],'10bp 冻结原指令份额'),(10,MODES[2],'10bp 冻结目标后重算')]
    section('robustness','成本、延迟与统计检验',
      table(('比较','原始 CAGR D0','D1','D2','D3'),
        [(name,*(pct(v.loc[k,'cagr']) if k in v.index else '—' for k in NAMES)) for bp,mode,name in conditions
           for v in [main_period(df,bps=bp,mode=mode)]])
      +table(('对照','区块日','增量下限（百分点）','上限（百分点）','正概率','完整区块数'),
        [(z.route,z.block,pp(z.ci_low),pp(z.ci_high),pct(z.positive_fraction),z.effective_blocks) for _,z in boot.iterrows()])
      +table(('方案','剔除最大贡献','窗口','剩余等波动 CAGR 增量（百分点）'),[
        (z.route,'年份' if z.kind=='year' else '事件',z.removed_window,pp(z.remaining_cagr_delta))
        for _,z in influence[influence.bps.eq(10)&influence.comparison.eq('BIL_equal')&influence.largest_positive_contribution].iterrows()])
      +'<p>每档区块检验包含 2,000 次配对抽样。冻结的最大贡献剔除只从原路径移除收益归因，保留原始持仓和费用历史。冻结原份额指原时钟下计算的委托份额，原成交和延迟成交均受现金约束。</p>')
    section('decision','最终裁决',
      f'<p><strong>{escape(recommendation)}</strong></p>'
      +table(('方案','裁决','原因'),[(NAMES[k],z['status'],'；'.join(z['reasons']) or '历史筛选达标') for k,z in verdict.items()])
      +f'<p>研究窗口全部为已见历史。完整证据包含资金约束、价格时间戳、前缀检查、逐单审计及逐日拆分。</p><p><a href="evidence_index.md">固定证据索引</a> · <a href="{PLAN}">Planning 对话</a></p>')
    nav=''.join(f'<a href="#{key}">{title}</a>' for key,title,_ in sections)
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DEST-1 长债减配资金去向</title>
<style>{CSS}</style><body><header><h1>长债减配后，资金去哪？</h1>
<p>QuantSaaS · {VERSION} DEST-1 · 2008-06-02 至 2026-11-30</p>
<p>{escape(recommendation)}</p></header><main><nav>{nav}</nav>{''.join(z for _,_,z in sections)}</main></body></html>'''
    (out/'index.html').write_text(html,encoding='utf-8',newline='\n')


def index(out):
    content=['# DEST-1 复现与证据','',f'研究版本 `{VERSION}`。独立复算通过后，以本提交的工件哈希核验。',
      '',f'[Planning 对话]({PLAN}) · [DEST-0 固定证据]({REPO}/commit/{DEST0}) · [Planning 授权]({REPO}/commit/{AUTH})',
      '','## 运行方法','','使用 Python 3.11、NumPy、pandas、matplotlib 和 exchange-calendars。仓库根目录执行以下命令。沿用随证据提交可提取的冻结市场面板与旧策略账本。',
      '','```sh','python -m tools.market.all_weather_dest1','python -m tools.market.all_weather_dest1_verify','```',
      '','## 固定工件','']
    content.extend(f'- [{name}]({name}) · {label}' for name,label in FILES.items())
    content.extend(['- [manifest.sha256.json](manifest.sha256.json) · 工件及源码 SHA256','','## 源码',''])
    content.extend(f'- [{name}](../../../../tools/market/{name})' for name in SOURCES)
    content.extend(['','历史交易和价格路径由代码读取既有档案。本次路径未追加行情。共享现金列代表 BIL 收益及相应的交易费用。'])
    md(out/'evidence_index.md','\n'.join(content))
    js(out/'manifest.sha256.json',dict(algorithm='SHA256',
          files={name:sha(out/name) for name in [*FILES,'evidence_index.md']},
          source={f'tools/market/{name}':sha(ROOT/'tools/market'/name) for name in SOURCES}))
