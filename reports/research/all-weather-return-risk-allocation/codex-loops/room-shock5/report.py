from pathlib import Path
import pandas as pd
p=Path(__file__).resolve().parent
e=p/'evidence'
read=lambda n:pd.read_csv(e/(n+'.csv'),float_precision='round_trip')
results=read('results')
r=results.query("window=='full' and mode=='regular'").set_index('key')
x=read('screen').set_index('key')
f=read('five').query("mode=='regular'").set_index('key')
cases=pd.read_csv(p/'loop_registry.csv')
def board(keys):
    rows=['| 方案 | 净年化 | 最大回撤 | 日 ES95 | 夏普 | 索提诺 | 卡玛 | 20bp 年化 | 两种延迟较深回撤 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in keys:
        a=x.loc[k]
        lag=results[(results.key==k)&(results.window=='full')&results['mode'].isin(['weight','shares'])].max_drawdown.max()
        rows.append(f'| {a["name"]} · {k} | {a.cagr:.4%} | {a.max_drawdown:.4%} | {a.daily_es95:.4%} | {a.sharpe:.3f} | {a.sortino:.3f} | {a.calmar:.3f} | {a.return20:.4%} | {lag:.4%} |')
    return '\n'.join(rows)
def five():
    rows=['| 版本 | 木 · 修复五日 | 火 · 上涨捕获 | 土 · 回撤均方根 | 金 · 超 10% 次数 | 水 · 平均短债 | 年换手 |','|---|---:|---:|---:|---:|---:|---:|']
    for k in ['P06',*cases.key,'S09a','P07c']:
        a=f.loc[k]
        rows.append(f'| {k} | {a.wood5:.3%} | {a.up:.2%} | {a.ulcer:.2%} | {int(a.over10)} | {a.BIL:.2%} | {a.turnover:.1%} |')
    return '\n'.join(rows)
def detail():
    return '\n\n'.join(f'### {v.loop}. {v.title} · {v.key}\n\n{v.mechanism}{v.result}{v.conclusion}{v.next_question}' for v in cases.itertuples())
def index():
    return ' · '.join(f'[{q.name}](evidence/{q.name})' for q in sorted(e.iterdir()))
v='\n'.join(f'| {j.key} | {j.name} | {j.version} | {j.role} |' for j in pd.read_csv(p/'versions.csv').itertuples())
text=f"""# 五日急跌保护｜一次大循环，十项检验

**结论 · 保留观察，未达标。** 55 条路径共 275 次回放，无一同时达到净年化 15% 和最大回撤 10% 两项目标。七资产，10 万美元，2008-06-02 至 2026-11-30，单边 10bp。历史已见，所有排名限定本轮，同日再平衡与现金匹配均为诊断。无实盘、课程模拟或生产变更。

- 追求五日保护内的效率，优先观察单档。净年化 9.9501%，较原方案高 0.1981 个百分点，最大回撤几乎一样，尾损略深。独立证据仍不足。
- 严守回撤，本轮仅三条主成本过线，分别是 20 日总波动、七成五底仓配五日急跌、原年度滚动七成仓。最高年化 7.6920%，仍差 7.3080 个百分点。前两条在成本较高时名次对调。
- 夏普与索提诺最高的是三倍五日波幅触发，1.034 和 1.465，但其回撤为 14.1321%。卡玛最高的是总波动对照 0.942。额外再平衡且不减仓得到全表年化峰值 10.1111%，回撤 13.6105%，不能替代守限方案。

[预先固定的研究单](https://github.com/chengquansen-comments/Quant/blob/1c46d487a46087467226ba39414c554697e73ae7/reports/research/all-weather-return-risk-allocation/codex-loops/room-shock5/plan.md) · [版本](versions.csv) · [55 账户总表](evidence/screen.csv) · [成本、时延和分窗](evidence/results.csv) · [历史非支配点](evidence/frontier.csv)

## 决策比较

{board('WALK L02c SHAM P06d P06 S01 S03b S07c S09 S09a S10 L01 P07c'.split())}

收益率均扣交易成本。夏普和索提诺以 BIL 日收益为基准。ES95 取最差 5% 交易日净收益均值的相反数。主窗和 2014 起副窗来自同一条连续净值。股票组为 SPY 与 QQQ，另有 TLT、IEF、GLD、DBC、BIL。无做空和融资。

### 五日保护究竟贡献了什么

用独立的延后卖出母本 L02c 主成本净值 V 做信号。V(t)/V(t−5) < 0.97 时，下一开盘先把六条风险腿缩至母本目标的 75%。连续三个收盘都满足时原规则再降至 50%。未触发急跌且 V(t)/V(t−10) > 1 连续两次，下一开盘回一档，重新计数。单档版本取消 50% 一档。各档比例作用在原风险腿，股票上限、当月目标、商品保护和短债储备仍有效。月中只发生商品状态变化时，只调整商品及短债。

1. **同钟拆解。** 未保护母本年化 10.0797%。原保护时钟仅再平衡升至 10.1111%，再实际减仓降至 9.7520%。原保护相对同钟回撤浅 1.073 个百分点，净年化少 0.359 个百分点。总计 56 次切档，其中两次与月末合并。相对事后同平均资金对照，原保护年化少 0.141 个百分点，回撤浅 0.902 个百分点。配对降到同实现波动后，原保护比该对照高 0.193 个百分点。这些口径识别不同的问题。
2. **开盘到开盘。** 原保护触发 22 段，21 段完整、12 个进入年份，5 段净胜母本，16 段净负。相对母本累计下跌段 +39.26、上涨段 −44.18、额外费用 −2.34，合计 −7.26 对数点。另按同钟分离，完整段仅调仓 −0.18、调仓后真实减仓 −7.07 对数点。2026-11-05 起一段尚未恢复，单列 +0.96，对应区间外 +0.78，全程 −5.52 对数点。不同拆解不能重复相加。
3. **去掉第二档。** 6 次完整深档中 5 次改善，累计多参与上涨 +13.14、额外承受下跌 −10.37、节费 +0.57，净 +3.35 对数点。2020-02-28 至 04-01 贡献 +1.52，约占 45%。唯一负例从 2022-04-26 开始。只减一档后年换手从 434.30% 降至 401.51%，保护天数由 309 降至 283。因恢复所需档数也改变，效果包含提前回满和少交易。
4. **慢跌盲区。** 2022-07-20 至 09-26 共 48 个收盘决策日，原规则无急跌信号。增设缓跌线仅保护 5 日。要求影子回撤小于 6% 才回满覆盖全部 48 日，全期回撤降至 11.435%，8% 邻域回到 12.861%。主保护最大回撤从 2022-03-08 至 09-26，至 2023-07-18 才收复。
5. **压仓检验。** 八成底仓仅做同钟再平衡的年化和回撤为 8.3571% 和 10.9333%，急跌减仓后为 8.0713% 和 10.0549%。七成五底仓加保护相对原保护同波动年化差约 −0.002 个百分点。其过线主要得益于降低常态仓位。20bp 时年化 7.3014%，高于总波动 6.8405%，但最大回撤 9.7446% 仍深于 8.4092%。主成本两者收益差仅 −0.042 个百分点，63 日未校正区间 [−1.046，+0.964] 个百分点。

[交易时点](evidence/transitions.csv) · [原保护同窗归因](evidence/event_decomposition.csv) · [全部事件与截断](evidence/episode_cases.csv) · [原保护日期逐一配对](evidence/episode_paired.csv) · [计算方法](episode_notes.md) · [七资产及成本](evidence/attribution.csv) · [逐日信号](evidence/signal_audit.csv)

## 风险收益与反证

- 三个固定分段里单档均胜原保护。20bp、冻结股数延迟及冻结权重重算延迟下，单档年化为 9.5122%、9.8341%、9.9068%，均胜同情景原规则。去掉 2020 年或疫情反弹窗口后，全期相对财富仍多 1.82% 或 1.94%。这是保留原持仓路径的贡献扣除。
- 单档相对原保护同实现波动年化只高 0.086 个百分点。63 日配对循环区块重采样一万次，原始年化增量 95% 区间 [+0.015，+0.447] 个百分点，按候选相对原保护及母本的最大中心化绝对偏差同时校正后为 [−1.398，+1.794]。21 日原始区间也跨零。不能据此认定已找到稳定优势。
- 疫情急跌期原保护和单档分别为 −9.25%、−9.15%，随后反弹 +21.18%、+22.90%。2022 股债双跌期两者都约 −5.01%。加入缓跌线后同期 −5.54%。五年选择在 2022 年仍持有波动自适应规则，2023 年才切到总波动。3/5/7 年窗口全部回撤超限。
- 在持仓最脆弱日施加假设流动性冲击，股票 −20%、长债 +5%、中债 +2.5%、黄金 −10%、商品 −15%、短债持平，七成五保护和总波动瞬时损失可达 12.09% 和 16.01%。这属于假设压力，不是历史回撤或未来损失上限。

[配对重采样](evidence/bootstrap.csv) · [分年及历史压力](evidence/windows.csv) · [贡献剔除](evidence/influence.csv) · [事后等波动](evidence/equal_vol.csv) · [组合交互](evidence/interaction.csv) · [冲击压力](evidence/stress.csv) · [滚动训练](evidence/training.csv) · [逐年选择](evidence/selection.csv)

## 十项主检验与五行复盘

{board(cases.key)}

{five()}

共同识别 46 次修复尝试，35 次在第 21 日成功。木看成功组前五日均值，火以原年度滚动的正收益日为基准，土按自然日计，金按独立回撤段计，水按实际短债、换手及费用计。[计算定义](five_notes.md) · [每轮检查点](evidence/checkpoints.csv) · [双成本五行](evidence/five.csv) · [十项结论](loop_registry.csv)

{detail()}

## 复现与限制

[预登记输入](freeze.json) · [完整文件校验](manifest.sha256.json) · [回放](protect.py) · [事件](episode.py) · [信号复查](diagnose.py) · [五行](five.py) · [统计](evaluate.py) · [独立审计](verify.py) · [对账回执](evidence/reconciliation.json) · [账本](evidence/ledger.csv.gz) · [净值](evidence/nav.csv) · [成交](evidence/orders.csv.gz)

在本目录使用 Python 3.12.14 和 [指定依赖](requirements.txt)。已安装依赖后完全离线。运行 `python -B reproduce.py --verify-only` 验证文件，运行 `python -B reproduce.py --out replay` 在新目录逐项复算并比较。不要使用关闭断言的优化模式。[运行入口](reproduce.py) · [原始行情](parent/engine/data/etf_prices.csv)

4 条母本和 6 条历史保护及对照的 50 条路径逐日收益全部复现。55 个账户、550 个窗口情景、15,262 个整组目标、89,188 条调仓、255,970 个主成本账户日。独立交收核验净值误差上限 1.3×10⁻⁹ 美元。独立目录从头回放，35 个证据文件逐字节相同。[生成本地交互图表](render.py) 可用 `python -B render.py 输出文件.html`。股票目标不超过 65%，持有漂移最高 65.73%。首次执行在漂移切档的商品恢复储备断言处停止，随后按预设硬约束限制其他资产总额，整批重跑，未改参数。观察期依赖已冻结的月末母本目标与复权价格、允许分数份额，未模拟税费及冲击成本曲线。

<details><summary>全部策略版本与角色</summary>

| 键 | 策略名 | 版本 | 角色 |
|---|---|---|---|
{v}

</details>

### 完整数据索引

{index()}
"""
(p/'README.md').write_bytes(text.encode())
