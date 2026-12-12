"""Render the 2008 joint grid offline report from audited results."""
import json
from pathlib import Path
import pandas as pd
from tools.market.all_weather_awrr_mixgrid import OUT,sha,dr,js,COST,save

def make():
    df=pd.read_csv(OUT/'comparison.csv',dtype={'qqq':str})
    summary=pd.read_csv(OUT/'summary.csv',dtype={'qqq':str})
    periods=pd.read_csv(OUT/'periods.csv',dtype={'window':str})
    a=periods[periods.window.str.fullmatch(r'\d{4}')].pivot(index='route',columns='window',values='return_total')
    payload=dict(annual=a.to_dict('index'),rows={},checks=summary.set_index('route')[['delta','sim_lo','sim_hi']].to_dict('index'))
    cols='budget qqq cagr max_drawdown daily_es95 sharpe calmar beta volatility capital_stock capital_qqq equal_risk_delta_cagr breaches fallback admissible es_limit'.split()
    for k,v in df.groupby('route',sort=False):
        assert list(zip(v.bps,v['mode']))==COST
        payload['rows'][k]=v[cols].to_dict('records')
    html=(OUT/'viewer.html.in').read_text('utf8').replace('/*PAYLOAD*/',json.dumps(payload,separators=(',',':'),allow_nan=False))
    (OUT/'index.html').write_text(html,encoding='utf8')
    best=summary.query("policy=='safe' and admissible").nlargest(1,'cagr').iloc[0]
    assert best.route=='safe-R60-Q100' and best.fallback==158 and best.all5_ok
    assert not summary.terminal.any() and summary.loc[summary.admissible,"sim_lo"].max()<0 and (summary.sim_lo>0).sum()==4
    md="""# 股票风险预算与 SPY、QQQ 组内配比联合回测

**AW-RR-MIXGRID@1.0.0**　2008-06-02 至 2026-11-30，共 4,654 个交易日和 222 次可执行月末决策。10 万美元独立复利，首个信号来自 2008-05-30。历史已见，所有新增结果仅供研究。

[下载交互热力图](index.html) · [160 条路径汇总](summary.csv) · [800 组回测](comparison.csv) · [逐年及压力窗口](periods.csv) · [复现核对](anchors.csv)

## 结论

- 原母本 S95-RB40 的净年化 8.3525%，最大回撤 15.2133%。11 个原比例请求在所有月末都符合股票风险贡献上限，母本在其中年化最高。保留母本，生产基线仍为 ERC100-M4375@1.2.0。
- 直接执行 60% 股票风险预算、股票全配 QQQ，净年化 9.9238%，最大回撤 18.5883%，日 ES95 为 1.4106%，两项均超限。只筛回撤与 ES95 时，40% 预算、股票中 QQQ 75% 净年化 8.7088%，但有 78 个月的事前股票风险超限。
- 超限回退后，受限组历史最高净年化 8.7532%，最大回撤 15.2443%，日 ES95 为 1.2337%，Sharpe 0.884，Calmar 0.574。与同期 SPY 相差 2.6161 个百分点。222 个月中仅 64 个月实际执行 60% 预算和全 QQQ，另外 158 个月沿用母本。平均配置为 SPY 12.49%、QQQ 19.31%，合计 31.80%，股票 Beta 从 0.226 升至 0.241。月末股票风险贡献平均 48.34%。持有期有 8 天因成交和漂移股票市值超过 65%，该上限用于月末目标。
- 10bp 年化增量 +0.401 个百分点，按 BIL 事后降至相同波动后 +0.332 个百分点。年化对数差分解为预算 +0.176、组内配比 +0.330、交互 −0.137 个百分点。两种动作触发回退的月份不同，交互包含这部分影响。等波动对照无法消除成长股风格和 Beta 变化。
- 三段相对收益均正。扣除最大正贡献年份 2026 或剔除近期股票强势窗口，剩余累计对数差仍为正。20bp 年化 8.42%，两种延迟为 8.71% 和 8.78%。但邻近 55% 预算全 QQQ、60% 预算配 75% QQQ 回撤分别为 16.78% 和 16.57%，均超过门槛。无需假定最高点可持续。
- 63 日配对循环区块抽样 10,000 次，最高受限组相对母本年化增量的名义 95% 区间为 [−0.023, +0.890] 个百分点。按全表最大绝对中心化偏差校正后为 [−0.712, +1.514]。4 组原比例诊断（R50-Q100、R55-Q100、R60-Q75、R60-Q100）的校正下界为正，全部超出回撤、日尾损与股票风险上限。满足约束的组合均未通过统计门槛。无终局候选。仅凭历史排名不能证明独立择时能力。
- 50% 预算搭配组内动量并保留回退，年化 8.6405%，最大回撤 15.0086%，作为观察对照。在 2008 年 6 月起、2020 年、2022 年的收益分别为 +2.51%、+12.75%、−9.01%。

## 执行定义

继承 [2008 年母本](../history-2008/README.md)。股、债、金、商品的资金上限分别为 65%、65%、30%、30%。股票战略风险预算从 25% 至 60% 每档 5 个百分点。TLT、IEF、GLD、DBC 按 3∶2∶5∶5 分配剩余预算。股票组外层始终使用按月等权的 SPY、QQQ 影子组合，210 日协方差、25% 对角收缩、43.75% 动量、金债转移、RV10 保持不变。组内配比在外层求解后分配，未用新配比重估外层协方差信号。继承 S95 的逐月仓位系数，188 个月 95%，34 个月 100%。商品保护按原时钟单独执行。

- 固定配比用 QQQ 占股票资金 0%、25%、50%、60%、70%、75%、100%。ERC 用过去 210 日组内等风险。MOM 将第 210 至第 21 日之间表现较强者配至 71.875%，相等时各半。MA200 仅在两者分居各自均线两侧时每月向强者移动 5 个百分点，最大偏移 10 个百分点，回到同侧或更换方向时逐月移动。SPY、QQQ 独自在均线上方只有 6、10 段，属于稀疏探索。
- raw 原比例只用于诊断。safe 在 DBC 保护后计算股票的 Euler 风险贡献占非现金风险贡献的比例。若超过 55% 与当月未缩放 RB40 股票风险份额的较大值，整组回到该月 S95-RB40。沿用股票上限计算，回退到完整母本是本次实验设定。两种模式各 80 组，部分路径完全重合。
- 每月收盘生成目标和股数，下一常规开盘成交。资金不足按原撮合引擎限制买入，保留 BIL 利息和双向净转移成本。单边 5、10、20bp，加 10bp 下一开盘延迟两种口径，分别冻结份额和按延迟前收盘重算。回撤峰值计入起始资金。日 ES95 取最差 233 天平均损失。admissible 只代表通过股票风险、15.7748% 回撤和同场景 A0 的 105% 日 ES95 门槛。终局另需年化达到同期 SPY 且 Calmar 至少 0.7207。
- 下表的 Q 后缀是申请的 QQQ 资金比例或规则，R 是股票风险预算。超限列记录申请次数。策略启用期间均不另加杠杆或做空。各段不重置账户。逐年与事件剔除仅扣除原路径的配对对数差。

## 全部策略版本与 10bp 结果

|策略版本|净年化|最大回撤|日 ES95|Sharpe|申请超限月|回退月|等波动年化差（百分点）|三项风险限制|
|---|---:|---:|---:|---:|---:|---:|---:|---|
"""
    for r in summary.sort_values(['policy','budget','cagr'],ascending=[False,True,False]).itertuples():
        md+=f"|{r.version}|{r.cagr:.4%}|{r.max_drawdown:.4%}|{r.daily_es95:.4%}|{r.sharpe:.3f}|{r.breaches}|{r.fallback}|{100*r.equal_risk_delta_cagr:+.3f}|{'满足' if r.admissible else '未满足'}|\n"
    md+="""
## 证据与复现

[协议](protocol.json) · [版本](versions.csv) · [逐日日期与基准](days.csv) · [目标、订单、净值及持仓](book/) · [逐场景原始输出](replays.csv) · [SHA256](manifest.sha256.json)

[回测](../../../../../tools/market/all_weather_awrr_mixgrid.py) · [归因](../../../../../tools/market/all_weather_awrr_mixgrid_results.py) · [报告生成](../../../../../tools/market/all_weather_awrr_mixgrid_report.py) · [隔离复算](verify.py) · [上游冻结包](../../rr-2c/reproduce-rr2c.zip)

在该 GitHub 分支完整检出目录中使用 RR-2C 的 Python 3.11 环境及包内 requirements-rr2c.txt。执行 `python reports/research/all-weather-return-risk-allocation/codex-loops/equity-budget-grid/verify.py`，在临时目录重放并核对 38 份结果。报告使用 `python -m tools.market.all_weather_awrr_mixgrid_report` 生成。

book 按预算分文件。nav 的键为 route_bps_mode，各数组按 days.csv 排列。weights 的键为 route，按 SPY、TLT、IEF、GLD、DBC、QQQ、BIL 排列。持仓与订单保存 10bp 常规场景，五个场景均提供逐日净值。targets 保存月末风险与回退记录。各账户目标、实仓、成交按不同频率分列。
"""
    (OUT/'README.md').write_text(md,encoding='utf8')
    files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
    files.extend(Path(__file__).parent.glob('all_weather_awrr_mixgrid*.py'))
    js(OUT/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})
if __name__=='__main__':make()
