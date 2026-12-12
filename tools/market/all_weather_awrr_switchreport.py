"""Generate the standalone switch diagnostics reader and evidence index."""
import json
from pathlib import Path
import pandas as pd
from tools.market.all_weather_awrr_switchmix import O,V,KEYS,sha,js,dr
out=pd.read_csv(O/'summary.csv').set_index('key')
conditions=pd.read_csv(O/'conditions.csv',dtype={'segment':str}).query("field=='state'")
payload=dict(items={},states=conditions.to_dict('records'))
for k in KEYS:
    f=pd.read_csv(O/f'daily/{k}.csv.gz').query('key==@k')
    if k=='B':payload['days']=f.date.tolist()
    assert f.date.tolist()==payload['days']
    m=pd.read_csv(O/f'months/{k}.csv')
    m['i']=m.open.map({d:i for i,d in enumerate(payload['days'])})
    m['state']=m.ma200.map(lambda x:'up' if x>0 else 'down')+'-'+m.rs63.map(lambda x:'lead' if x>0 else 'lag')
    payload['items'][k]=dict(label=V.at[k,'label'],stats=out.loc[k].to_dict(),nav=(f.nav/1e5).round(7).tolist(),
        months=m['date open i state budget split SPY QQQ blocked room'.split()].to_dict('records'))
(O/'index.html').write_text((O/'viewer.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':'))),encoding='utf8')
md="""# 股票风险预算与 QQQ 配比何时切换？

AW-RR-SWITCH@1.0.0 · 2008-06-02 至 2026-11-30 · 4,654 个交易日 · 每户初始 10 万美元。首尾为部分年份，全部是已见历史。原冠军为 S95-RB40，生产策略保持 ERC100-M4375@1.2.0。

[下载离线交互报告](index.html) · [汇总](summary.csv) · [各成本和延迟](replay.csv) · [市场状态](conditions.csv) · [月度归因](monthly_attribution.csv)

## 判断

1. 主方案 J 年化 8.491%，回撤 15.077%。原冠军 8.353% 和 15.213%。同波动年化增加约 0.097 个百分点。20bp 年化 8.18%，两种延迟分别 8.42%、8.48%。J 只有两段相对收益为正。将相对强弱观察窗从 63 日改到 42 或 84 日，净年化降至 8.37%、8.38%。与同股票总仓位的守限对照相比，两个邻域的配比增量都转负。
2. 原冠军与上轮 ROOM、M50 的五种场景均逐日核对。ROOM 的年化 8.753%，仍最高。64 个月允许股票预算 60% 且股票全部配 QQQ，其余 158 个月持有原冠军。申请预算提高时，全天候外层会同步调整其他资产。允许的月份分为 20 段，无法把 64 个月视为独立事件。ROOM 单独调整预算 GR 年化 8.588%，单独调整股票配比 GQ 年化 8.487%。以年化净对数差计，预算、配比、交互分别贡献约 +0.217、+0.124、+0.027 个百分点。这里包含平均敞口改变。
3. 维持 ROOM 的股票总目标和其他资产路径，拟合一个尽可能固定的组内占比并遵守相同上限，年化已达 8.737%，回撤 15.54%。主动配比剩余年化差只有 +0.016 个百分点，63 日区块区间约 [−0.222, +0.263]。STEP 分档只比自己的守限对照提高 0.051 个百分点。不能确认风格择时有独立优势。
4. ROOM 再加趋势与相对强弱双过滤后只剩 25 个高配月，年化降至 8.425%。直接依据相对强弱改变 QQQ 的 Q 方案年化为 8.334%。本次没有任何新方案超越 ROOM，所有相对原冠军的本批校正区间都覆盖零。保留原冠军。没有足够证据把单一均线跌破或短期跑输当成减仓依据。

## 状态诊断

按月末可见信息分组。标签从下一常规开盘到再下一次月初开盘，最后不足一个完整月的持有期只进入账户成绩。共 221 个完整月份。下表为 ETF 总回报的月均算术差，不含切换费用。

|SPY 对 200 日均线|QQQ 过去 63 日对 SPY|月数|连续段数|下一期平均差（百分点）|中位差（百分点）|跑赢率|
|---|---|---:|---:|---:|---:|---:|
"""
for r in conditions.query('segment=="all"').itertuples():
    md+=f"|{'线上' if r.state.startswith('up') else '线下'}|{'领先' if r.state.endswith('lead') else '落后'}|{r.months}|{r.runs}|{r.avg_spread*100:+.3f}|{r.median*100:+.3f}|{r.win:.1%}|\n"
md+="""
线上且领先时胜率较高，但 2021 年以来该状态的平均月差仅约 +0.004 个百分点。线下且落后时，三段月差约 +1.06、−0.49、+1.39 个百分点，不能把小样本反弹当成反转保证。风险允许时 QQQ 相对 SPY 平均月差 +0.465 个百分点，不允许时 +0.361 个百分点。前两段允许组反而更低。风险约束本身不构成稳定收益预测。

## 规则与结果

继承[上轮配置引擎](../equity-budget-grid/README.md)，210 日协方差、25% 对角收缩、原动量及 RV10、S95 月度系数和 DBC 日频保护不变。股债金商品目标资本上限分别 65%、65%、30%、30%。月末只使用完整收盘信息，下一常规开盘按冻结订单交易。商品保护后，若股票 Euler 贡献占非现金风险贡献的份额超过 55% 和当月 RB40 原份额中的较大者，回退至原冠军。当月是否回退不重置信号状态。无杠杆、无卖空。日 ES95 上限为同场景 A0 的 105%，最大回撤上限 15.7748%。

- R 根据 SPY 高于或低于 200 日均线，每月向 50% 或 30% 股票风险预算移动 5 个百分点，起点 40%。Q 根据 63 日复权 QQQ/SPY 比值涨跌，每月向 75% 或 25% 组内 QQQ 移动 12.5 个百分点，起点 50%。J 联合，REV 和 JR 反向调配。相等时向中性恢复。J42、J84 只改相对强弱窗口，J180、J220 只改大盘均线。
- ROOM 使用上轮高预算方案的风险资格。STEP 资格成立时沿 40%/50% → 50%/75% → 60%/100% 每月升一档，失去资格时降一档，若仍超限则直接回退。斜线前为股票战略风险预算，后为 QQQ 在股票内占比。FILTER 要求风险可行且双趋势支持。M50 沿用上轮 50% 风险预算与 210 至 21 日相对动量。
- 月份状态仅用于归因，开盘计价以调仓成交前资产为准，费用计入当期，月度对数差与连续净值相核。历史分段、压力窗口及逐年留一均保留原账户。2008 年从 6 月 2 日起，2026 年截至 11 月底。每组常规成本 5、10、20bp，另测 10bp 冻结原份额和冻结权重重算股数的额外一开盘延迟。
- 10bp 的 FIX 事后对照每月恢复全样本平均六资产实仓，不做 DBC 保护。SPLIT 沿用每月股票总目标和其他资产，只拟合恒定组内比例。这两类可能突破股票风险上限，详情见 replay.csv。发现此限制后补充 CAP，先固定一个申请比例，若超限则向当月已通过的分配收回，保留相同总仓位和风险上限。CAP 对照平均配比最大差约 0.012 个百分点。三类都仅按仓位拟合，不能事前交易。CAP 也有被动切换，衡量的是额外主动选择价值。
- 63 日同步循环区块 10,000 次，另列 21、126 日。相对 B 采用本批最大绝对中心偏差校正；相对各对照的区间为名义区间。历史探索不覆盖先前所有选模偏差。单独去掉最佳年份和压力事件只做对数贡献分解。

|研究版本|机制|年化|回撤|Sharpe|日 ES95|组内高于/低于一半（月）|对冠军年化差（百分点）|对 CAP 年化差（百分点）|
|---|---|---:|---:|---:|---:|---:|---:|---:|
"""
for k,v in out.iterrows():
    md+=f"|{v.version}|{V.at[k,'label']}|{v.cagr:.4%}|{v.max_drawdown:.4%}|{v.sharpe:.3f}|{v.daily_es95:.4%}|{v.higher}/{v.lower}|{v.delta*100:+.3f}|{v.active_minus_control*100:+.3f}|\n"
md+="""
## 证据与复现

[协议](protocol.json) · [版本表](versions.csv) · [补充对照登记](control.json) · [守限对照](cap_controls.csv) · [守限净值](cap_daily.csv.gz) · [区块抽样](bootstrap.csv) · [分段及逐年](periods.csv) · [交互归因](interaction.csv)

[逐日净值和主成本持仓](daily/) · [月度目标](months/) · [主成本成交](orders/) · [校验清单](manifest.sha256.json)

[回放](../../../../../tools/market/all_weather_awrr_switchmix.py) · [约束匹配](../../../../../tools/market/all_weather_awrr_switchcontrol.py) · [分析](../../../../../tools/market/all_weather_awrr_switchdiag.py) · [生成报告](../../../../../tools/market/all_weather_awrr_switchreport.py) · [独立复现](verify.py)

完整分支根目录使用 [RR-2C 包](../../rr-2c/reproduce-rr2c.zip) 内 Python 3.11 依赖。运行 `python reports/research/all-weather-return-risk-allocation/codex-loops/equity-switch/verify.py` 复核 57 份文件。用 `python -m tools.market.all_weather_awrr_switchreport` 生成本页与交互报告。
"""
(O/'README.md').write_text(md,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files+=[Path(__file__).with_name('all_weather_awrr_switch'+n+'.py') for n in ('mix','control','diag','report')]
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})
