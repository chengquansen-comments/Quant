"""Offline reader of the momentum migration and capacity experiments."""
import json
from pathlib import Path
import pandas as pd
from tools.market.all_weather_awrr_budgetlab import O,V,B,dr,sha,js

f=pd.read_csv(O/'summary.csv').set_index('key')
labels={'W':'原资金动量','M':'基础动量移入预算','V':'RV10 移入预算','U':'两层均移入预算','N':'关闭两层动量','S':'基础动量平方换算','T':'平方换算并迁移 RV10'}
rules={'FIX':'固定 40%','MAX':'用满股票风险上限内的档位','EQ':'组合波动不增','UP':'只加不低于 40%','DOWN':'高波动降档','DUAL':'双向分档','AVG':'均值请求对照','STATIC':'固定资金对照','D09':'双向 9%','D11':'双向 11%','ROOM':'上轮 ROOM'}
md="""# 股票风险预算还能用多少？动量放在哪一层？

AW-RR-BUDGET@1.0.0 · 2008-06-02 至 2026-11-30 · 4,654 个交易日 · 222 个调仓月 · 10 万美元复利。首尾年份为部分年份，全部历史已见。

[下载离线交互报告](index.html) · [主成本汇总](summary.csv) · [全部回测](replay.csv) · [切换事件](events.csv) · [条件归因](states.csv)

## 结论

- **保留 S95-RB40。** 本批无方案在控制多重比较后证明可同时击败冠军和 ROOM。ROOM 的股票内部比例会变化。其他方案在月末保持 SPY、QQQ 等资金，两者的收益差不能全归因于股票预算。
- **动量可以进入预算，但没有带来稳定改进。** 固定战略预算下，完全关闭两层动量的年化为 6.88%，维持原位置为 8.35%。仅迁移基础动量为 7.98%，仅迁移 RV10 为 8.16%，两层均迁移为 7.85%。U-DUAL 主实验为 8.01%，最大回撤 16.90%。它比同架构均值请求对照 U-AVG 的 8.18% 更低。
- **约束组合风险的加档更值得保留。** W-EQ 年化 8.504%，回撤 15.213%，Sharpe 0.866。相对冠军年化 +0.152 个百分点，事后等波动 +0.167 个百分点，仍落后 ROOM 0.249 个百分点。原三段增量均正，剔除 2009 年或商品弱势窗口后累计对数差仍正。20bp 年化 8.214%，两类延迟为 8.438%、8.495%。63 日配对年化差名义区间约为 [−0.016, +0.328] 个百分点，校正区间更宽。历史观察，未晋级。
- 只检查股票上限 W-MAX 有 143 个月可提档，113 个月的预测波动高于冠军，最大回撤 16.028%，日 ES95 约 1.260%，两项均超标。W-EQ 只有 39 个月同时满足两道限制，183 个月留在 40%。共 17 个连续加档段，13 段相对收益为正，首段从样本起点开始。30 个月选 60%，3 个月 55%，5 个月 50%，1 个月 45%。不是所有风险余量都值得用。
- W-DOWN 低于 40% 的 36 个月只有 4 个连续区间，4 段均落后。首次在 2009 年 3 月开盘降档，连续 13 个月累计收益 14.72%，冠军 16.04%。不支持仅因预测波动较高就把预算压到 40% 以下。高波动风险触发器覆盖少，不能外推为任何降档都无效。
- 2022 年 W-EQ 与冠军同为 −9.30%，W-MAX −11.05%，U-DUAL −11.82%。2008 年 6 月起 W-EQ 为 +2.03%，低于冠军的 +2.45%。事前预测不增加并不能保证实际风险不升。

## 决策实例

2026-02-27 收盘，冠军股票风险贡献 15.91%，组合预测波动 7.243%。W-EQ 将战略预算提至 60%，风险贡献变为 27.69%，预测波动降至 7.178%，股票资金从 23.43% 升至 30.55%。2026-03-31 只接受 55%，因为 60% 会把预测波动从 7.761% 抬至 7.770%。2026-10-30 则保留 40%，即使 60% 档股票风险份额仅 50.58%，组合波动也会从 8.863% 升至 9.400%。均为当期历史目标，非当前交易指令。

## 计算方法

1. 硬约束和时钟沿用[上轮](../equity-switch/README.md)。月末复权收盘生成信号，下一常规开盘成交，包含跳空、BIL 利息及净转移成本；5、10、20bp 与 10bp 两类额外一开盘延迟。股票及国债各不超过 65% 资金，黄金和商品各不超过 30%，日频保护后按最终月度目标核对股票 Euler 份额不超过 55% 和原 RB40 同月值中较大者。无杠杆、卖空或新增资产，沿用 S95 原月度资金比例。资本上限用于目标，另记录实仓漂移。
2. 战略股票预算为 b，TLT、IEF、GLD、DBC 分配剩余预算，比例 3∶2∶5∶5。原基础动量在求解后按 210 日前至 21 日前的总回报符号，将资金乘 1.4375 或 0.5625，再做上限归一化。迁移时先把战略预算乘同样系数并归一化，然后用 210 日、25% 对角收缩协方差求解。原资金倾斜关闭。迁移 RV10 时使用原 126 日筛选和 DBC 排除，合格腿平分最多 10 个百分点风险预算，由其他腿按比例提供，原资金转移关闭。固定金债转移仍在资金层。目标预算、实际风险贡献和股票资金需分开看。
3. FIX 申请 40%，MAX 从 60% 开始按 5 个百分点下降至首个可行档，EQ 加上组合预测波动不高于冠军的条件。UP、DOWN、DUAL 使用 10% 冠军预测波动触发线。高于线时 DOWN、DUAL 每月减 5 个百分点向 30% 靠拢，UP 向 40% 回撤。低于线先从低位回到 40%，UP、DUAL 允许每月提高 5 个百分点至 60%，要求新档满足股票风险上限且波动不超过触发线，不满足时降一档至不低于 40%。安全约束优先，申请超限继续降档，最低 25%，无可行档回到冠军。10% 触发线不是硬波动上限。AVG 为同架构 DUAL 事后平均战略预算的固定申请，受约束后列实际均值；STATIC 为事后平均实仓拟合、无择时和商品保护，仅供资金暴露诊断，可能超出股票风险上限。
4. 首轮结果后补充 S、T 两组。对角协方差下资金权重与风险预算平方根成正比，因此把动量乘数平方后作用于预算。实际相关性和资本约束会破坏这一等价关系。T 的 9 个月共 29 个备选档发生 RV10 耗尽出资预算，按非正预算不可求解登记，逐档回退，未放松求解要求。S-FIX 年化 8.31%，仍未超过原配置。
5. 净对数收益按成交前开盘到下一次成交前开盘归因，首期从本金计，最后一个月截至期末收盘。含交易费用，不重复扣减。三段、逐年和八个压力窗均保留原账户路径。事件为连续高于或低于 40% 的持仓月，非独立样本。21/63/126 日配对循环区块各 10,000 次，校正取策略对冠军和 ROOM 所有对比的最大绝对中心偏差。增量剔除只代表留在原路径上的贡献。等波动通过 BIL 只降不升，属于事后诊断。

## 51 个账户版本

FIX 和 AVG 等是申请值。第一列为唯一版本。ROOM 是原有对照。下表为单边 10bp。门槛列只检查最大回撤 15.7748% 和日 ES95 不超过同期 A0 的 105%，不代表正式验收。

|版本|架构与规则|净年化|最大回撤|日 ES95|Sharpe|实际股票资金|两项门槛|
|---|---|---:|---:|---:|---:|---:|---|
"""
items={}
for k,r in f.iterrows():
    v=V.loc[k]
    label=labels[v.architecture]+' · '+rules[v.rule] if k!='ROOM' else 'ROOM · 上轮领先方案'
    md+=f"|{r.version}|{label}|{r.cagr:.4%}|{r.max_drawdown:.4%}|{r.daily_es95:.4%}|{r.sharpe:.3f}|{r.stock:.2%}|{'满足' if r.risk_ok else '未满足'}|\n"
    if v.rule=='STATIC':continue
    m=pd.read_csv(O/f'months/{k}.csv')
    nav=pd.read_csv(O/f'daily/{k}.csv.gz',usecols=['nav']).nav
    items[k]=dict(label=label,stats=r.dropna().to_dict(),nav=(nav/1e5).round(6).tolist()[::5]+[nav.iloc[-1]/1e5],
        m=m['signal execution chosen budget_EQ rc limit B_vol vol SPY QQQ'.split()].round(7).to_dict('records'))
md+="""
## 证据与复现

[注册协议](protocol.json) · [版本](versions.csv) · [换算补充](translation.json) · [补充版本](translation.csv) · [不可行预算](zero_budget.csv) · [收益交互](interactions.csv) · [年度及压力](periods.csv) · [逐月归因](monthly_edges.csv) · [区块抽样](bootstrap.csv)

[月度目标](months/) · [日度净值与主成本持仓](daily/) · [主成本成交](orders/) · [回放源码](../../../../../tools/market/all_weather_awrr_budgetlab.py) · [分析](../../../../../tools/market/all_weather_awrr_budgetdiag.py) · [报告](../../../../../tools/market/all_weather_awrr_budgetreport.py) · [SHA256](manifest.sha256.json) · [离线验证](verify.py)

完整分支按上游 [RR-2C 复现包](../../rr-2c/reproduce-rr2c.zip) 内的 Python 3.11 依赖安装，根目录运行 `python reports/research/all-weather-return-risk-allocation/codex-loops/momentum-budget/verify.py`，隔离复算 157 份结果。运行 `python -m tools.market.all_weather_awrr_budgetreport` 生成本页和交互报告。除 5 个静态匹配诊断仅用主成本之外，46 个版本覆盖五个场景，总计 235 个回放。
"""
(O/'README.md').write_text(md,encoding='utf8')
html=(O/'viewer.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(items,ensure_ascii=False,separators=(',',':'),allow_nan=False))
(O/'index.html').write_text(html,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files+=[Path(__file__).with_name('all_weather_awrr_budget'+s+'.py') for s in ('lab','diag','report')]
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})
